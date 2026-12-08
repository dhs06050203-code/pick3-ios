"""Top-3 unified cross-asset recommendation orchestrator with correlation-aware diversification."""

from __future__ import annotations

from datetime import date, datetime, timezone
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
from app.engine.pricing import TradePlan, build_trade_plan
from app.engine.regime import detect_regime
from app.schemas import MarketRegime, MarketRegimeInfo, PickRecommendation, Top3Response


def _pairwise_correlation(df_a: pd.DataFrame, df_b: pd.DataFrame, lookback: int = 60) -> float:
    """Compute recent daily return correlation between two assets."""
    ret_a = df_a["Close"].pct_change().dropna().iloc[-lookback:]
    ret_b = df_b["Close"].pct_change().dropna().iloc[-lookback:]
    joined = pd.concat([ret_a.rename("a"), ret_b.rename("b")], axis=1).dropna()
    if len(joined) < 15:
        return 0.0
    corr = float(joined["a"].corr(joined["b"]))
    return 0.0 if np.isnan(corr) else corr


def _build_rationale_points(
    score: AssetScoreResult,
    plan: TradePlan,
    regime_info: MarketRegimeInfo,
) -> List[str]:
    """Generate 3 concise, plain-Korean explanation bullets grounded in actual model metrics."""
    fb = score.factor_breakdown
    bullets: List[str] = []

    # Bullet 1: ML & expected Sharpe strength
    bullets.append(
        f"다중 시계열 ML 모델이 {plan.holding_period_label} 보유 구간에서 "
        f"기대 샤프지수 {score.best_horizon.expected_sharpe:.2f} · 보정 승률 {score.best_horizon.win_probability * 100:.0f}%로 최상위 우위를 포착했습니다."
    )

    # Bullet 2: Top quantitative factor drivers
    factor_labels = {
        "위험조정 모멘텀": fb.momentum,
        "눌림목 진입 타이밍": fb.entry_timing,
        "거래량·자금 유입": fb.money_flow,
        "변동성 안정성": fb.volatility_quality,
        "시장 대비 상대강도": fb.relative_strength,
    }
    top_two = sorted(factor_labels.items(), key=lambda kv: kv[1], reverse=True)[:2]
    bullets.append(
        f"{regime_info.label_kr} 환경에서 '{top_two[0][0]}({top_two[0][1]:.0f}점)'과 "
        f"'{top_two[1][0]}({top_two[1][1]:.0f}점)' 지표가 동반 강세를 보입니다."
    )

    # Bullet 3: Risk-reward discipline
    bullets.append(
        f"현재가 대비 {plan.buy_discount_pct:+.1f}% 지정가 눌림목 매수 시 "
        f"기대수익 +{plan.expected_return_pct:.1f}% / 손절 {plan.stop_loss_pct:.1f}%로 손익비 {plan.risk_reward_ratio:.1f}:1을 확보합니다."
    )
    return bullets


class Top3Selector:
    """End-to-end orchestrator selecting exactly 3 diversified highest-conviction picks."""

    def __init__(
        self,
        provider: Optional[MarketDataProvider] = None,
        config: EngineConfig = DEFAULT_CONFIG,
    ) -> None:
        self.provider = provider or ResilientMarketDataProvider()
        self.config = config
        self.ensemble = MultiHorizonEnsembleModel(config=config)

    def generate_top3_from_data(
        self,
        ohlcv_map: Dict[str, pd.DataFrame],
        data_source: str,
        as_of: Optional[date] = None,
    ) -> Top3Response:
        """Run the full 5-stage pipeline on a pre-fetched OHLCV dictionary."""
        # Stage 1: Market Regime Detection per Asset Class
        regime_infos: Dict[AssetClass, MarketRegimeInfo] = {}
        regimes: Dict[AssetClass, MarketRegime] = {}
        for ac, bench_ticker in BENCHMARK_TICKERS.items():
            info = detect_regime(ac, ohlcv_map.get(bench_ticker))
            regime_infos[ac] = info
            regimes[ac] = info.regime

        # Stage 2: Feature Engineering across eligible universe
        feature_map: Dict[str, pd.DataFrame] = {}
        price_map: Dict[str, pd.DataFrame] = {}
        asset_classes: Dict[str, AssetClass] = {}
        latest_dates: List[date] = []

        for meta in ALL_UNIVERSE:
            df = ohlcv_map.get(meta.ticker)
            if df is None or len(df) < 120:
                continue
            # Basic liquidity hygiene: non-zero recent volume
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

        # Stage 4: Triple-Barrier Trade Plan & Risk-Reward Filter
        candidates: List[Tuple[AssetScoreResult, TradePlan]] = []
        for sc in ranked_scores:
            meta = UNIVERSE_BY_TICKER[sc.ticker]
            df = price_map[sc.ticker]
            latest_feat = feature_map[sc.ticker].iloc[-1]
            plan = build_trade_plan(
                score=sc,
                latest_features=latest_feat,
                current_price=float(df["Close"].iloc[-1]),
                currency=meta.currency,
                regime=regimes[meta.asset_class],
                as_of=effective_as_of,
                config=self.config,
            )
            if plan is not None:
                candidates.append((sc, plan))

        if len(candidates) < 3:
            raise RuntimeError(f"Only {len(candidates)} candidates passed Risk-Reward filters; need 3.")

        # Stage 5: Correlation-Aware Greedy Top-3 Selection
        selected: List[Tuple[AssetScoreResult, TradePlan]] = []
        deferred: List[Tuple[AssetScoreResult, TradePlan]] = []

        for cand in candidates:
            sc, _ = cand
            if not selected:
                selected.append(cand)
                continue

            max_corr = max(
                _pairwise_correlation(
                    price_map[sc.ticker],
                    price_map[sel_sc.ticker],
                    lookback=self.config.correlation_lookback,
                )
                for sel_sc, _ in selected
            )
            if max_corr <= self.config.max_pairwise_correlation:
                selected.append(cand)
            else:
                deferred.append(cand)

            if len(selected) == 3:
                break

        # If strict correlation filter left < 3 (extreme market-wide sync), fill from deferred
        while len(selected) < 3 and deferred:
            selected.append(deferred.pop(0))

        picks: List[PickRecommendation] = []
        for idx, (sc, plan) in enumerate(selected[:3], start=1):
            meta = UNIVERSE_BY_TICKER[sc.ticker]
            r_info = regime_infos[meta.asset_class]
            picks.append(
                PickRecommendation(
                    rank=idx,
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
                    conviction_score=sc.conviction_score,
                    win_probability_pct=round(sc.best_horizon.win_probability * 100.0, 1),
                    expected_sharpe=round(sc.best_horizon.expected_sharpe, 2),
                    regime=r_info.regime,
                    rationale_points=_build_rationale_points(sc, plan, r_info),
                    factor_breakdown=sc.factor_breakdown,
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
            picks=picks,
        )

    def generate_top3(self, period_days: int = 550) -> Top3Response:
        """Fetch market data via configured provider and return Top 3 recommendations."""
        tickers = get_all_required_tickers()
        ohlcv_map = self.provider.fetch_ohlcv_batch(tickers, period_days=period_days)
        return self.generate_top3_from_data(ohlcv_map, data_source=self.provider.source_name)
