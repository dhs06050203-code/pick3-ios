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
from app.engine.regime import detect_regime
from app.engine.selector import Top3Selector
from app.main import _cache, app
from app.schemas import MarketRegime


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


def test_top3_selector_produces_exact_three_valid_picks(
    synthetic_provider: SyntheticMarketDataProvider,
    synthetic_data: dict[str, pd.DataFrame],
) -> None:
    selector = Top3Selector(provider=synthetic_provider)
    resp = selector.generate_top3_from_data(synthetic_data, data_source=synthetic_provider.source_name)

    assert len(resp.picks) == 3
    assert len(resp.market_regimes) == 3
    assert len({p.ticker for p in resp.picks}) == 3

    for expected_rank, pick in enumerate(resp.picks, start=1):
        assert pick.rank == expected_rank
        assert pick.stop_loss_price < pick.buy_price <= pick.current_price
        assert pick.buy_price < pick.target_sell_price
        assert pick.buy_zone_low <= pick.buy_price <= pick.buy_zone_high
        assert pick.risk_reward_ratio >= DEFAULT_CONFIG.min_risk_reward_ratio - 0.05
        assert pick.expected_return_pct > 0
        assert pick.stop_loss_pct < 0
        assert 0.0 <= pick.conviction_score <= 100.0
        assert pick.holding_days_min < pick.holding_days_max
        assert pick.target_sell_date > resp.as_of_date
        assert len(pick.rationale_points) == 3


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
    assert len(body["picks"]) == 3
    assert body["picks"][0]["rank"] == 1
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
    assert len(top3_json["picks"]) == 3
    assert perf_json["total_trades"] > 0
