"""Comprehensive unit & integration tests for Pick3 Quant/ML engine and FastAPI server."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.config import BENCHMARK_TICKERS, DEFAULT_CONFIG, AssetClass
from app.data.provider import SyntheticMarketDataProvider, get_all_required_tickers
from app.engine.backtest import run_walk_forward_backtest
from app.engine.features import FEATURE_COLUMNS, compute_features
from app.engine.patterns import analyze_harmonic, analyze_timing_patterns, analyze_wyckoff
from app.engine.regime import detect_regime
from app.engine.selector import Top3Selector
from app.main import _cache, app
from app.schemas import MarketRegime, PickAction


@pytest.fixture(scope="module")
def synthetic_provider() -> SyntheticMarketDataProvider:
    return SyntheticMarketDataProvider(seed=101)


@pytest.fixture(scope="module")
def synthetic_data(synthetic_provider: SyntheticMarketDataProvider) -> dict[str, pd.DataFrame]:
    return synthetic_provider.fetch_ohlcv_batch(get_all_required_tickers(), period_days=550)


def test_features_strictly_causal_no_lookahead(synthetic_data: dict[str, pd.DataFrame]) -> None:
    """Mutating future prices after day `t` must NEVER alter features at day `t`."""
    df = synthetic_data["NVDA"].copy()
    bench = synthetic_data["SPY"].copy()

    t_idx = len(df) - 30
    feat_original = compute_features(df, benchmark_df=bench)

    # Corrupt all bars strictly after t_idx with extreme shocks
    df_mutated = df.copy()
    df_mutated.iloc[t_idx + 1 :, df_mutated.columns.get_loc("Close")] *= 2.5
    df_mutated.iloc[t_idx + 1 :, df_mutated.columns.get_loc("High")] *= 2.7
    df_mutated.iloc[t_idx + 1 :, df_mutated.columns.get_loc("Low")] *= 0.4
    df_mutated.iloc[t_idx + 1 :, df_mutated.columns.get_loc("Volume")] *= 10.0

    bench_mutated = bench.copy()
    bench_mutated.iloc[t_idx + 1 :, bench_mutated.columns.get_loc("Close")] *= 0.5

    feat_mutated = compute_features(df_mutated, benchmark_df=bench_mutated)

    for col in FEATURE_COLUMNS:
        orig_val = feat_original.iloc[t_idx][col]
        mut_val = feat_mutated.iloc[t_idx][col]
        assert np.isclose(orig_val, mut_val, rtol=1e-9, atol=1e-9), f"Look-ahead leak detected in feature '{col}'"


def test_regime_detection_distinguishes_bull_and_bear() -> None:
    dates = pd.bdate_range(end="2026-12-08", periods=260)

    # Strong steady uptrend
    bull_close = 100.0 * np.exp(np.linspace(0.0, 0.45, len(dates)))
    bull_df = pd.DataFrame(
        {"Open": bull_close, "High": bull_close * 1.008, "Low": bull_close * 0.992, "Close": bull_close, "Volume": 1e6},
        index=dates,
    )
    bull_info = detect_regime(AssetClass.US_STOCK, bull_df)
    assert bull_info.regime == MarketRegime.BULL_TREND
    assert bull_info.trend_score > 0.18

    # High-vol downtrend
    rng = np.random.default_rng(7)
    bear_rets = np.linspace(-0.0005, -0.004, len(dates)) + rng.normal(0.0, 0.025, len(dates))
    bear_close = 100.0 * np.exp(np.cumsum(bear_rets))
    bear_df = pd.DataFrame(
        {"Open": bear_close, "High": bear_close * 1.02, "Low": bear_close * 0.98, "Close": bear_close, "Volume": 1e6},
        index=dates,
    )
    bear_info = detect_regime(AssetClass.CRYPTO, bear_df)
    assert bear_info.regime == MarketRegime.HIGH_VOL_BEAR
    assert bear_info.trend_score < 0.0


def test_top3_selector_produces_per_asset_class_picks_and_valid_plans(
    synthetic_provider: SyntheticMarketDataProvider,
    synthetic_data: dict[str, pd.DataFrame],
) -> None:
    selector = Top3Selector(provider=synthetic_provider)
    resp = selector.generate_top3_from_data(synthetic_data, data_source=synthetic_provider.source_name)

    assert 1 <= len(resp.picks) <= 3
    assert len(resp.market_regimes) == 3
    assert len(resp.asset_class_picks) == 3
    assert [s.asset_class for s in resp.asset_class_picks] == [
        AssetClass.KR_STOCK,
        AssetClass.US_STOCK,
        AssetClass.CRYPTO,
    ]

    for section in resp.asset_class_picks:
        assert 1 <= len(section.picks) <= 3
        total_alloc = sum(p.allocation_pct for p in section.picks)
        assert 99.0 <= total_alloc <= 101.0

        buy_picks = [p for p in section.picks if p.action == PickAction.BUY]
        cash_picks = [p for p in section.picks if p.action == PickAction.HOLD_CASH]
        assert len(buy_picks) == section.buy_count
        assert len(cash_picks) == (0 if section.buy_count == 3 else 1)
        assert len({p.ticker for p in buy_picks}) == len(buy_picks)

        for expected_rank, pick in enumerate(section.picks, start=1):
            assert pick.rank == expected_rank
            assert pick.asset_class == section.asset_class
            assert 0.0 <= pick.conviction_score <= 100.0
            assert len(pick.rationale_points) == 3
            assert pick.timing_signals is not None
            assert pick.timing_signals.wyckoff_label_kr
            if pick.action == PickAction.BUY:
                assert pick.stop_loss_price < pick.buy_price <= pick.current_price
                assert pick.buy_price < pick.target_sell_price
                assert pick.buy_zone_low <= pick.buy_price <= pick.buy_zone_high
                assert pick.risk_reward_ratio >= DEFAULT_CONFIG.min_risk_reward_ratio - 0.05
                assert pick.expected_return_pct > 0
                assert pick.stop_loss_pct < 0
                assert pick.holding_days_min < pick.holding_days_max
                assert pick.target_sell_date > resp.as_of_date
            else:
                assert pick.display_symbol == "CASH"
                assert section.cash_allocation_pct > 0.0


def test_bear_market_triggers_cash_hold_option(
    synthetic_provider: SyntheticMarketDataProvider,
    synthetic_data: dict[str, pd.DataFrame],
) -> None:
    """When an asset class benchmark is in a severe high-vol downtrend, cash-hold must be recommended."""
    stressed_data = {k: v.copy() for k, v in synthetic_data.items()}

    # Crash the CRYPTO benchmark (BTC-USD) with high volatility to trigger HIGH_VOL_BEAR
    btc = stressed_data["BTC-USD"].copy()
    rng = np.random.default_rng(99)
    n = len(btc)
    crash_rets = np.linspace(-0.001, -0.012, n) + rng.normal(0.0, 0.04, n)
    crash_close = 100000.0 * np.exp(np.cumsum(crash_rets))
    btc["Close"] = crash_close
    btc["Open"] = crash_close * 1.005
    btc["High"] = crash_close * 1.03
    btc["Low"] = crash_close * 0.97
    stressed_data["BTC-USD"] = btc

    selector = Top3Selector(provider=synthetic_provider)
    resp = selector.generate_top3_from_data(stressed_data, data_source=synthetic_provider.source_name)

    crypto_section = next(s for s in resp.asset_class_picks if s.asset_class == AssetClass.CRYPTO)
    assert crypto_section.regime.regime == MarketRegime.HIGH_VOL_BEAR
    assert crypto_section.cash_allocation_pct >= 33.0
    assert any(p.action == PickAction.HOLD_CASH for p in crypto_section.picks)


def test_wyckoff_detects_spring_and_utad() -> None:
    dates = pd.bdate_range(end="2026-12-16", periods=80)

    # 1. Wyckoff Spring: range 100..112, dip below 100 on bar -2, strong reclaim to 103.5 on bar -1
    base_close = np.full(80, 105.0)
    base_high = np.full(80, 110.0)
    base_low = np.full(80, 100.5)
    base_vol = np.full(80, 1_000_000.0)
    base_low[-3] = 97.5
    base_close[-3] = 99.0
    base_high[-1] = 104.5
    base_low[-1] = 100.0
    base_close[-1] = 104.0
    base_vol[-1] = 1_800_000.0

    spring_df = pd.DataFrame(
        {"Open": base_close, "High": base_high, "Low": base_low, "Close": base_close, "Volume": base_vol},
        index=dates,
    )
    sig_spring = analyze_wyckoff(spring_df)
    assert sig_spring.event == "SPRING"
    assert sig_spring.bias == "BULLISH"
    assert sig_spring.timing_score > 0.8

    # 2. Wyckoff UTAD: prior uptrend into range 100..112, poke above 112 on bar -2, fail back below 110 on bar -1
    utad_close = np.linspace(85.0, 108.0, 80)
    utad_high = utad_close + 2.5
    utad_low = utad_close - 2.5
    utad_high[-2] = float(np.quantile(utad_high[-65:-5], 0.92)) * 1.03
    utad_close[-1] = float(np.quantile(utad_high[-65:-5], 0.92)) * 0.985
    utad_high[-1] = utad_close[-1] + 3.0
    utad_low[-1] = utad_close[-1] - 0.5
    utad_df = pd.DataFrame(
        {"Open": utad_close, "High": utad_high, "Low": utad_low, "Close": utad_close, "Volume": base_vol},
        index=dates,
    )
    combined_utad = analyze_timing_patterns(utad_df)
    assert combined_utad.wyckoff.event == "UTAD"
    assert combined_utad.blocks_buy is True


def test_harmonic_detects_bullish_gartley_prz() -> None:
    """Construct a textbook Bullish Gartley X(100)->A(140)->B(115.3)->C(130)->D(108.6) and verify detection."""
    dates = pd.bdate_range(end="2026-12-16", periods=95)
    # Piecewise linear XABCD segments
    segs = [
        np.linspace(110.0, 100.0, 15, endpoint=False),   # lead-in to X=100
        np.linspace(100.0, 140.0, 20, endpoint=False),   # X -> A=140 (XA=40)
        np.linspace(140.0, 115.3, 20, endpoint=False),   # A -> B=115.3 (AB/XA=0.618)
        np.linspace(115.3, 130.0, 20, endpoint=False),   # B -> C=130.0 (BC/AB=0.595)
        np.linspace(130.0, 108.6, 20),                   # C -> D=108.6 (AD/XA=0.785)
    ]
    close = np.concatenate(segs)
    df = pd.DataFrame(
        {
            "Open": close,
            "High": close * 1.006,
            "Low": close * 0.994,
            "Close": close,
            "Volume": np.full(len(close), 1_000_000.0),
        },
        index=dates,
    )
    harm = analyze_harmonic(df)
    assert harm.pattern == "GARTLEY"
    assert harm.direction == "BULLISH"
    assert harm.prz_low is not None and harm.prz_high is not None
    assert harm.timing_score > 0.4


def test_correlation_diversification_blocks_identical_clones(
    synthetic_provider: SyntheticMarketDataProvider,
    synthetic_data: dict[str, pd.DataFrame],
) -> None:
    """If #1 pick is cloned onto another ticker with ~1.0 correlation, both must not be selected together."""
    selector = Top3Selector(provider=synthetic_provider)
    first_run = selector.generate_top3_from_data(synthetic_data, data_source=synthetic_provider.source_name)
    top1_ticker = first_run.picks[0].ticker

    # Clone top1's exact price series into another ticker of the same asset class
    other_ticker = next(t for t in synthetic_data if t != top1_ticker and t not in BENCHMARK_TICKERS.values())
    cloned_data = dict(synthetic_data)
    cloned_data[other_ticker] = synthetic_data[top1_ticker].copy()

    second_run = selector.generate_top3_from_data(cloned_data, data_source=synthetic_provider.source_name)
    selected_tickers = {p.ticker for p in second_run.picks}
    assert not ({top1_ticker, other_ticker}.issubset(selected_tickers)), (
        "Correlation filter failed to separate 1.0-correlated duplicate assets"
    )


def test_walk_forward_backtest_runs_cleanly(synthetic_provider: SyntheticMarketDataProvider) -> None:
    report = run_walk_forward_backtest(
        provider=synthetic_provider,
        rebalance_step_bars=15,
        n_rebalances=5,
    )
    assert report.total_trades > 0
    assert 0.0 <= report.win_rate_pct <= 100.0
    assert report.max_drawdown_pct <= 0.0
    assert report.avg_holding_days > 0.0
    assert sum(report.exit_breakdown.values()) == report.total_trades


def test_fastapi_endpoints_contract(synthetic_provider: SyntheticMarketDataProvider) -> None:
    _cache.selector = Top3Selector(provider=synthetic_provider)
    _cache.top3 = None
    _cache.performance = None

    client = TestClient(app)

    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_top3 = client.get("/api/v1/picks/top3.json")
    assert r_top3.status_code == 200
    body = r_top3.json()
    assert 1 <= len(body["picks"]) <= 3
    assert len(body["asset_class_picks"]) == 3
    assert body["picks"][0]["rank"] == 1
    assert "action" in body["picks"][0]
    assert "allocation_pct" in body["picks"][0]
    assert "buy_price" in body["picks"][0]
    assert "holding_period_label" in body["picks"][0]
    assert "target_sell_price" in body["picks"][0]
    assert "sell_timing_summary" in body["picks"][0]


def test_static_publisher_generates_pages_bundle(
    tmp_path,
    synthetic_provider: SyntheticMarketDataProvider,
) -> None:
    import json
    from app.engine.publish import publish_static_site

    paths = publish_static_site(tmp_path, provider=synthetic_provider)
    assert paths["top3"].exists()
    assert paths["performance"].exists()
    assert paths["index"].exists()

    top3_json = json.loads(paths["top3"].read_text(encoding="utf-8"))
    perf_json = json.loads(paths["performance"].read_text(encoding="utf-8"))
    assert 1 <= len(top3_json["picks"]) <= 3
    assert len(top3_json["asset_class_picks"]) == 3
    assert perf_json["total_trades"] > 0
