"""Per-asset-class Top-3 recommendation orchestrator with cash-hold timing gate and correlation diversification."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.config import (
    ALL_UNIVERSE,
    BENCHMARK_TICKERS,
    DEFAULT_CONFIG,
    UNIVERSE_BY_TICKER,
    AssetClass,
    EngineConfig,
)
from app.data.provider import MarketDataProvider, ResilientMarketDataProvider, get_all_required_tickers
from app.engine.features import compute_features
from app.engine.model import AssetScoreResult, MultiHorizonEnsembleModel
from app.engine.patterns import CombinedTimingAnalysis, analyze_timing_patterns
from app.engine.pricing import TradePlan, build_trade_plan
from app.engine.regime import detect_regime
from app.schemas import (
    AssetClassPicks,
    FactorBreakdown,
    MarketRegime,
    MarketRegimeInfo,
    PickAction,
    PickRecommendation,
    TimingSignals,
    Top3Response,
)

ASSET_CLASS_LABEL_KR: Dict[AssetClass, str] = {
    AssetClass.KR_STOCK: "국내주식",
    AssetClass.US_STOCK: "미국주식",
    AssetClass.CRYPTO: "코인",
}


def _pairwise_correlation(df_a: pd.DataFrame, df_b: pd.DataFrame, lookback: int = 60) -> float:
    """Compute recent daily return correlation between two assets."""
    ret_a = df_a["Close"].pct_change().dropna().iloc[-lookback:]
    ret_b = df_b["Close"].pct_change().dropna().iloc[-lookback:]
    joined = pd.concat([ret_a.rename("a"), ret_b.rename("b")], axis=1).dropna()
    if len(joined) < 15:
        return 0.0
    corr = float(joined["a"].corr(joined["b"]))
    return 0.0 if np.isnan(corr) else corr


def _to_timing_schema(timing: CombinedTimingAnalysis) -> TimingSignals:
    return TimingSignals(
        wyckoff_phase=timing.wyckoff.phase,
        wyckoff_event=timing.wyckoff.event,
        wyckoff_label_kr=timing.wyckoff.label_kr,
        wyckoff_bias=timing.wyckoff.bias,
        harmonic_pattern=timing.harmonic.pattern,
        harmonic_direction=timing.harmonic.direction,
        harmonic_label_kr=timing.harmonic.label_kr,
        harmonic_match_quality=timing.harmonic.match_quality,
        harmonic_prz_low=timing.harmonic.prz_low,
        harmonic_prz_high=timing.harmonic.prz_high,
        timing_score=timing.combined_timing_score,
        summary_kr=timing.summary_kr,
    )


def _build_rationale_points(
    score: AssetScoreResult,
    plan: TradePlan,
    regime_info: MarketRegimeInfo,
    timing: CombinedTimingAnalysis,
) -> List[str]:
    """Generate 3 concise, plain-Korean explanation bullets grounded in ML, factors, and Wyckoff/Harmonic timing."""
    fb = score.factor_breakdown
    bullets: List[str] = []

    bullets.append(
        f"다중 시계열 ML 모델이 {plan.holding_period_label} 보유 구간에서 "
        f"기대 샤프지수 {score.best_horizon.expected_sharpe:.2f} · 보정 승률 {score.best_horizon.win_probability * 100:.0f}%로 최상위 우위를 포착했습니다."
    )

    # Bullet 2: Wyckoff & Harmonic timing insight when active, otherwise top quantitative factor drivers
    if timing.harmonic.pattern != "NONE":
        bullets.append(
            f"[타이밍] {timing.wyckoff.label_kr} · {timing.harmonic.label_kr}(일치도 {timing.harmonic.match_quality:.0f}%) — "
            f"{timing.harmonic.summary_kr}"
        )
    elif timing.wyckoff.event != "NONE":
        bullets.append(
            f"[와이코프] {timing.wyckoff.label_kr} — {timing.wyckoff.summary_kr}"
        )
    else:
        factor_labels = {
            "위험조정 모멘텀": fb.momentum,
            "눌림목 진입 타이밍": fb.entry_timing,
            "거래량·자금 유입": fb.money_flow,
            "변동성 안정성": fb.volatility_quality,
            "시장 대비 상대강도": fb.relative_strength,
        }
        top_two = sorted(factor_labels.items(), key=lambda kv: kv[1], reverse=True)[:2]
        bullets.append(
            f"{regime_info.label_kr}({timing.wyckoff.label_kr}) 환경에서 '{top_two[0][0]}({top_two[0][1]:.0f}점)'과 "
            f"'{top_two[1][0]}({top_two[1][1]:.0f}점)' 지표가 동반 강세를 보입니다."
        )

    bullets.append(
        f"현재가 대비 {plan.buy_discount_pct:+.1f}% 지정가 눌림목 매수 시 "
        f"기대수익 +{plan.expected_return_pct:.1f}% / 손절 {plan.stop_loss_pct:.1f}%로 손익비 {plan.risk_reward_ratio:.1f}:1을 확보합니다."
    )
    return bullets


def _max_buys_for_regime(regime_info: MarketRegimeInfo, config: EngineConfig) -> int:
    """Cap maximum active buys during high-volatility bear regimes to preserve cash."""
    if regime_info.regime == MarketRegime.HIGH_VOL_BEAR:
        if (
            regime_info.trend_score <= config.extreme_bear_trend_threshold
            and regime_info.volatility_percentile >= config.extreme_bear_vol_pct_threshold
        ):
            return 0
        if (
            regime_info.trend_score <= config.severe_bear_trend_threshold
            and regime_info.volatility_percentile >= config.severe_bear_vol_pct_threshold
        ):
            return 1
        return min(config.bear_max_buys, config.picks_per_asset_class)
    return config.picks_per_asset_class


def _passes_buy_gate(
    score: AssetScoreResult,
    regime_info: MarketRegimeInfo,
    timing: CombinedTimingAnalysis,
    config: EngineConfig,
) -> bool:
    """Return True only if the candidate clears absolute ML/factor AND Wyckoff/Harmonic timing gates."""
    if timing.blocks_buy:
        return False

    is_bear = regime_info.regime == MarketRegime.HIGH_VOL_BEAR
    min_sharpe = config.bear_min_buy_expected_sharpe if is_bear else config.min_buy_expected_sharpe
    min_win = config.bear_min_buy_win_probability if is_bear else config.min_buy_win_probability
    min_conv = config.bear_min_buy_conviction if is_bear else config.min_buy_conviction

    # Strong bullish Wyckoff (Spring/SOS/LPS) or Bullish Harmonic PRZ slightly lowers entry friction
    timing_conv_adj = 4.5 * timing.combined_timing_score
    effective_conv = float(np.clip(score.conviction_score + timing_conv_adj, 10.0, 96.5))

    return (
        score.best_horizon.expected_return >= config.min_buy_expected_return
        and score.best_horizon.expected_sharpe >= min_sharpe
        and score.best_horizon.win_probability >= min_win
        and effective_conv >= min_conv
    )


def _select_diversified(
    candidates: List[Tuple[AssetScoreResult, TradePlan, CombinedTimingAnalysis]],
    price_map: Dict[str, pd.DataFrame],
    limit: int,
    config: EngineConfig,
) -> List[Tuple[AssetScoreResult, TradePlan, CombinedTimingAnalysis]]:
    """Correlation-aware greedy selection up to `limit` items."""
    if limit <= 0 or not candidates:
        return []

    selected: List[Tuple[AssetScoreResult, TradePlan, CombinedTimingAnalysis]] = []
    deferred: List[Tuple[AssetScoreResult, TradePlan, CombinedTimingAnalysis]] = []

    for cand in candidates:
        sc, _, _ = cand
        if not selected:
            selected.append(cand)
            if len(selected) == limit:
                break
            continue

        max_corr = max(
            _pairwise_correlation(
                price_map[sc.ticker],
                price_map[sel_sc.ticker],
                lookback=config.correlation_lookback,
            )
            for sel_sc, _, _ in selected
        )
        if max_corr <= config.max_pairwise_correlation:
            selected.append(cand)
        else:
            deferred.append(cand)

        if len(selected) == limit:
            break

    while len(selected) < limit and deferred:
        selected.append(deferred.pop(0))

    return selected[:limit]


def _build_buy_pick(
    rank: int,
    sc: AssetScoreResult,
    plan: TradePlan,
    r_info: MarketRegimeInfo,
    timing: CombinedTimingAnalysis,
    allocation_pct: float,
) -> PickRecommendation:
    meta = UNIVERSE_BY_TICKER[sc.ticker]
    adjusted_conviction = round(float(np.clip(sc.conviction_score + 4.5 * timing.combined_timing_score, 10.0, 96.5)), 1)
    return PickRecommendation(
        rank=rank,
        action=PickAction.BUY,
        allocation_pct=allocation_pct,
        ticker=meta.ticker,
        display_symbol=meta.display_symbol,
        name=meta.name,
        asset_class=meta.asset_class,
        currency=meta.currency,
        sector=meta.sector,
        current_price=plan.current_price,
        buy_price=plan.buy_price,
        buy_zone_low=plan.buy_zone_low,
        buy_zone_high=plan.buy_zone_high,
        buy_discount_pct=plan.buy_discount_pct,
        holding_days_min=plan.holding_days_min,
        holding_days_max=plan.holding_days_max,
        holding_period_label=plan.holding_period_label,
        target_sell_price=plan.target_sell_price,
        expected_return_pct=plan.expected_return_pct,
        stop_loss_price=plan.stop_loss_price,
        stop_loss_pct=plan.stop_loss_pct,
        risk_reward_ratio=plan.risk_reward_ratio,
        target_sell_date=plan.target_sell_date,
        trailing_stop_pct=plan.trailing_stop_pct,
        sell_timing_summary=plan.sell_timing_summary,
        exit_strategy_detail=plan.exit_strategy_detail,
        conviction_score=adjusted_conviction,
        win_probability_pct=round(sc.best_horizon.win_probability * 100.0, 1),
        expected_sharpe=round(sc.best_horizon.expected_sharpe, 2),
        regime=r_info.regime,
        rationale_points=_build_rationale_points(sc, plan, r_info, timing),
        factor_breakdown=sc.factor_breakdown,
        timing_signals=_to_timing_schema(timing),
    )


def _build_cash_hold_pick(
    rank: int,
    asset_class: AssetClass,
    cash_slots: int,
    total_slots: int,
    regime_info: MarketRegimeInfo,
    benchmark_timing: CombinedTimingAnalysis,
    as_of: date,
    buy_count: int,
) -> PickRecommendation:
    """Create a defensive HOLD_CASH recommendation when buy-timing gates are not met."""
    cash_pct = round((cash_slots / total_slots) * 100.0, 1)
    cash_pct_int = int(round(cash_pct))
    currency = "KRW" if asset_class == AssetClass.KR_STOCK else "USD"
    market_kr = ASSET_CLASS_LABEL_KR[asset_class]

    if cash_slots >= total_slots:
        name = "현금 보유 (전액 관망)"
        sell_summary = f"{market_kr} 매수 적기 아님 · 전액 현금 보유 후 추세 전환 대기"
    else:
        name = f"현금 보유 ({cash_pct_int}% 비중)"
        sell_summary = f"{market_kr} 잔여 {cash_pct_int}% 현금 대기 · 추세·변동성 안정 시 분할 진입"

    # Defensive confidence increases when trend is negative or volatility is elevated
    cash_conviction = round(
        float(
            np.clip(
                74.0 - regime_info.trend_score * 24.0 + (regime_info.volatility_percentile - 50.0) * 0.22,
                65.0,
                95.0,
            )
        ),
        1,
    )

    recheck_date = as_of + timedelta(days=7)
    exit_detail = (
        f"1) 현재 {market_kr}({regime_info.label_kr} · {benchmark_timing.wyckoff.label_kr})은 무리한 신규 매수보다 원금 방어가 유리한 구간입니다.\n"
        f"2) 해당 자산군 투자금의 {cash_pct_int}%는 현금(또는 CMA·MMF·단기채)으로 보유하며 변동성 진정을 대기하세요.\n"
        f"3) 와이코프 매집(Spring/LPS/SOS) 또는 상승 하모닉 PRZ + 손익비 1.8:1 이상 종목 출현 시 자동 재진입 신호가 발생합니다.\n"
        f"4) 다음 정기 점검일({recheck_date.isoformat()}) 전이라도 급락 후 지지선 확인 시 분할 매수를 검토합니다."
    )

    rationale = [
        (
            f"{market_kr} 벤치마크({regime_info.benchmark_symbol})가 '{regime_info.label_kr}' · "
            f"와이코프 '{benchmark_timing.wyckoff.label_kr}' 국면에 있어 방어적 현금 비중({cash_pct_int}%) 확보가 유리합니다."
        ),
        (
            f"{market_kr} 유니버스 중 기대수익률·샤프지수·손익비(1.8:1 이상) 및 와이코프/하모닉 타이밍 검증을 통과한 종목이 "
            f"{buy_count}개에 그쳐, 억지 매수 대신 현금 보유를 선택했습니다."
        ),
        (
            "분산(UTAD/SOW)·하락 국면에서 현금을 보유하면 최대낙폭(MDD)을 줄이고, "
            "와이코프 Spring 또는 상승 하모닉 PRZ 출현 시 더 유리한 가격대에서 진입할 수 있습니다."
        ),
    ]

    return PickRecommendation(
        rank=rank,
        action=PickAction.HOLD_CASH,
        allocation_pct=cash_pct,
        ticker=f"CASH-{asset_class.value}",
        display_symbol="CASH",
        name=name,
        asset_class=asset_class,
        currency=currency,
        sector="현금성 자산 · 관망",
        current_price=1.0,
        buy_price=1.0,
        buy_zone_low=1.0,
        buy_zone_high=1.0,
        buy_discount_pct=0.0,
        holding_days_min=5,
        holding_days_max=15,
        holding_period_label="추세 회복 시까지",
        target_sell_price=1.0,
        expected_return_pct=0.0,
        stop_loss_price=1.0,
        stop_loss_pct=0.0,
        risk_reward_ratio=0.0,
        target_sell_date=recheck_date,
        trailing_stop_pct=0.0,
        sell_timing_summary=sell_summary,
        exit_strategy_detail=exit_detail,
        conviction_score=cash_conviction,
        win_probability_pct=100.0,
        expected_sharpe=0.0,
        regime=regime_info.regime,
        rationale_points=rationale,
        factor_breakdown=FactorBreakdown(
            momentum=max(10.0, round(50.0 + regime_info.trend_score * 35.0, 1)),
            entry_timing=25.0,
            money_flow=35.0,
            volatility_quality=95.0,
            relative_strength=50.0,
            ml_prediction=30.0,
        ),
        timing_signals=_to_timing_schema(benchmark_timing),
    )


class Top3Selector:
    """End-to-end orchestrator selecting up to 3 picks per asset class (KR/US/Crypto) with cash-hold fallback."""

    def __init__(
        self,
        provider: Optional[MarketDataProvider] = None,
        config: EngineConfig = DEFAULT_CONFIG,
    ) -> None:
        self.provider = provider or ResilientMarketDataProvider()
        self.config = config
        self.ensemble = MultiHorizonEnsembleModel(config=config)

    def _build_asset_class_section(
        self,
        asset_class: AssetClass,
        ac_candidates: List[Tuple[AssetScoreResult, TradePlan, CombinedTimingAnalysis]],
        price_map: Dict[str, pd.DataFrame],
        regime_info: MarketRegimeInfo,
        benchmark_timing: CombinedTimingAnalysis,
        as_of: date,
    ) -> AssetClassPicks:
        total_slots = self.config.picks_per_asset_class
        max_buys = _max_buys_for_regime(regime_info, self.config)

        # If the market benchmark itself is flashing a Wyckoff UTAD/SOW distribution signal, reserve at least 1 cash slot
        if benchmark_timing.wyckoff.event in {"UTAD", "SOW"}:
            max_buys = min(max_buys, max(0, total_slots - 1))

        # Filter candidates through absolute ML/factor + Wyckoff/Harmonic timing gate
        qualified = [
            (sc, plan, timing)
            for sc, plan, timing in ac_candidates
            if _passes_buy_gate(sc, regime_info, timing, self.config)
        ]

        # Re-rank qualified candidates combining ML/factor unified_score + Wyckoff/Harmonic timing score
        qualified.sort(
            key=lambda item: item[0].unified_score + 0.35 * item[2].combined_timing_score,
            reverse=True,
        )

        selected_buys = _select_diversified(
            candidates=qualified,
            price_map=price_map,
            limit=max_buys,
            config=self.config,
        )

        slot_weight = round(100.0 / total_slots, 1)
        picks: List[PickRecommendation] = [
            _build_buy_pick(
                rank=idx,
                sc=sc,
                plan=plan,
                r_info=regime_info,
                timing=timing,
                allocation_pct=slot_weight,
            )
            for idx, (sc, plan, timing) in enumerate(selected_buys, start=1)
        ]

        buy_count = len(picks)
        cash_slots = total_slots - buy_count
        cash_pct = round((cash_slots / total_slots) * 100.0, 1)

        if cash_slots > 0:
            picks.append(
                _build_cash_hold_pick(
                    rank=buy_count + 1,
                    asset_class=asset_class,
                    cash_slots=cash_slots,
                    total_slots=total_slots,
                    regime_info=regime_info,
                    benchmark_timing=benchmark_timing,
                    as_of=as_of,
                    buy_count=buy_count,
                )
            )

        if buy_count == total_slots:
            stance_label = f"적극 매수 ({buy_count}종목)"
            stance_summary = "유망 종목 3개가 ML·손익비 및 와이코프/하모닉 타이밍 기준을 모두 충족했습니다."
        elif buy_count == 2:
            stance_label = "선별 매수 · 현금 33%"
            stance_summary = "2개 종목만 매수 타이밍 기준을 충족해 잔여 33%는 현금 보유를 권장합니다."
        elif buy_count == 1:
            stance_label = "방어적 선별 · 현금 67%"
            stance_summary = "매수 적기 종목이 1개뿐이어서 67% 현금 보유로 리스크를 방어합니다."
        else:
            stance_label = "전액 현금보유 (관망)"
            stance_summary = "현재 매수 타이밍이 아닙니다. 100% 현금 보유하며 진입 기회를 대기하세요."

        return AssetClassPicks(
            asset_class=asset_class,
            regime=regime_info,
            buy_count=buy_count,
            cash_allocation_pct=cash_pct,
            stance_label_kr=stance_label,
            stance_summary=stance_summary,
            picks=picks,
        )

    def generate_top3_from_data(
        self,
        ohlcv_map: Dict[str, pd.DataFrame],
        data_source: str,
        as_of: Optional[date] = None,
    ) -> Top3Response:
        """Run the full 5-stage pipeline across KR, US, and Crypto universes."""
        # Stage 1: Market Regime & Benchmark Wyckoff/Harmonic Detection per Asset Class
        regime_infos: Dict[AssetClass, MarketRegimeInfo] = {}
        regimes: Dict[AssetClass, MarketRegime] = {}
        benchmark_timings: Dict[AssetClass, CombinedTimingAnalysis] = {}
        for ac, bench_ticker in BENCHMARK_TICKERS.items():
            bench_df = ohlcv_map.get(bench_ticker)
            info = detect_regime(ac, bench_df)
            regime_infos[ac] = info
            regimes[ac] = info.regime
            benchmark_timings[ac] = analyze_timing_patterns(bench_df)

        # Stage 2: Feature Engineering across eligible universe
        feature_map: Dict[str, pd.DataFrame] = {}
        price_map: Dict[str, pd.DataFrame] = {}
        asset_classes: Dict[str, AssetClass] = {}
        latest_dates: List[date] = []

        for meta in ALL_UNIVERSE:
            df = ohlcv_map.get(meta.ticker)
            if df is None or len(df) < 120:
                continue
            if float(df["Volume"].iloc[-20:].mean()) <= 0.0:
                continue
            bench_df = ohlcv_map.get(BENCHMARK_TICKERS[meta.asset_class])
            feat_df = compute_features(df, benchmark_df=bench_df)
            feature_map[meta.ticker] = feat_df
            price_map[meta.ticker] = df
            asset_classes[meta.ticker] = meta.asset_class
            latest_dates.append(df.index[-1].date())

        if not feature_map:
            raise RuntimeError("No eligible assets with sufficient market history to score.")

        effective_as_of = as_of or max(latest_dates)

        # Stage 3: Multi-Horizon ML + Cross-Sectional Factor Ensemble
        ranked_scores = self.ensemble.score_universe(
            feature_map=feature_map,
            price_map=price_map,
            asset_classes=asset_classes,
            regimes=regimes,
        )

        # Stage 4: Wyckoff/Harmonic Timing + Triple-Barrier Trade Plan & Risk-Reward Filter
        candidates_by_ac: Dict[AssetClass, List[Tuple[AssetScoreResult, TradePlan, CombinedTimingAnalysis]]] = {
            AssetClass.KR_STOCK: [],
            AssetClass.US_STOCK: [],
            AssetClass.CRYPTO: [],
        }
        all_qualified_candidates: List[Tuple[AssetScoreResult, TradePlan, CombinedTimingAnalysis]] = []

        for sc in ranked_scores:
            meta = UNIVERSE_BY_TICKER[sc.ticker]
            df = price_map[sc.ticker]
            latest_feat = feature_map[sc.ticker].iloc[-1]
            timing = analyze_timing_patterns(df)
            plan = build_trade_plan(
                score=sc,
                latest_features=latest_feat,
                current_price=float(df["Close"].iloc[-1]),
                currency=meta.currency,
                regime=regimes[meta.asset_class],
                as_of=effective_as_of,
                config=self.config,
                timing=timing,
            )
            if plan is not None:
                candidates_by_ac[meta.asset_class].append((sc, plan, timing))
                if _passes_buy_gate(sc, regime_infos[meta.asset_class], timing, self.config):
                    all_qualified_candidates.append((sc, plan, timing))

        # Stage 5: Per-Asset-Class 3-Slot Selection (KR 3, US 3, Crypto 3 + Cash Hold)
        ordered_classes = [AssetClass.KR_STOCK, AssetClass.US_STOCK, AssetClass.CRYPTO]
        asset_class_sections: List[AssetClassPicks] = [
            self._build_asset_class_section(
                asset_class=ac,
                ac_candidates=candidates_by_ac[ac],
                price_map=price_map,
                regime_info=regime_infos[ac],
                benchmark_timing=benchmark_timings[ac],
                as_of=effective_as_of,
            )
            for ac in ordered_classes
        ]

        # Backward-compatible unified Top 3 across all qualified buys (with cash fallback if < 3)
        all_qualified_candidates.sort(
            key=lambda item: item[0].unified_score + 0.35 * item[2].combined_timing_score,
            reverse=True,
        )
        unified_selected = _select_diversified(
            candidates=all_qualified_candidates,
            price_map=price_map,
            limit=3,
            config=self.config,
        )
        unified_picks: List[PickRecommendation] = [
            _build_buy_pick(
                rank=idx,
                sc=sc,
                plan=plan,
                r_info=regime_infos[UNIVERSE_BY_TICKER[sc.ticker].asset_class],
                timing=timing,
                allocation_pct=33.3,
            )
            for idx, (sc, plan, timing) in enumerate(unified_selected, start=1)
        ]
        if len(unified_picks) < 3:
            cash_slots = 3 - len(unified_picks)
            worst_regime = min(regime_infos.values(), key=lambda r: r.trend_score)
            unified_picks.append(
                _build_cash_hold_pick(
                    rank=len(unified_picks) + 1,
                    asset_class=worst_regime.asset_class,
                    cash_slots=cash_slots,
                    total_slots=3,
                    regime_info=worst_regime,
                    benchmark_timing=benchmark_timings[worst_regime.asset_class],
                    as_of=effective_as_of,
                    buy_count=len(unified_picks),
                )
            )

        return Top3Response(
            generated_at=datetime.now(timezone.utc),
            as_of_date=effective_as_of,
            data_source=data_source,
            market_regimes=[
                regime_infos[AssetClass.KR_STOCK],
                regime_infos[AssetClass.US_STOCK],
                regime_infos[AssetClass.CRYPTO],
            ],
            picks=unified_picks,
            asset_class_picks=asset_class_sections,
        )

    def generate_top3(self, period_days: int = 550) -> Top3Response:
        """Fetch market data via configured provider and return per-asset-class & unified recommendations."""
        tickers = get_all_required_tickers()
        ohlcv_map = self.provider.fetch_ohlcv_batch(tickers, period_days=period_days)
        return self.generate_top3_from_data(ohlcv_map, data_source=self.provider.source_name)
