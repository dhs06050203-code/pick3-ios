"""Market regime detection per asset class (KR Stocks, US Stocks, Crypto)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

import numpy as np
import pandas as pd

from app.config import BENCHMARK_TICKERS, AssetClass
from app.schemas import MarketRegime, MarketRegimeInfo


@dataclass(frozen=True)
class RegimeProfile:
    regime: MarketRegime
    momentum_weight: float
    entry_timing_weight: float
    money_flow_weight: float
    volatility_quality_weight: float
    relative_strength_weight: float
    tp_atr_mult: float
    sl_atr_mult: float


REGIME_PROFILES: Dict[MarketRegime, RegimeProfile] = {
    MarketRegime.BULL_TREND: RegimeProfile(
        regime=MarketRegime.BULL_TREND,
        momentum_weight=0.32,
        entry_timing_weight=0.16,
        money_flow_weight=0.22,
        volatility_quality_weight=0.10,
        relative_strength_weight=0.20,
        tp_atr_mult=1.20,
        sl_atr_mult=0.52,
    ),
    MarketRegime.SIDEWAYS: RegimeProfile(
        regime=MarketRegime.SIDEWAYS,
        momentum_weight=0.20,
        entry_timing_weight=0.28,
        money_flow_weight=0.22,
        volatility_quality_weight=0.15,
        relative_strength_weight=0.15,
        tp_atr_mult=1.05,
        sl_atr_mult=0.48,
    ),
    MarketRegime.HIGH_VOL_BEAR: RegimeProfile(
        regime=MarketRegime.HIGH_VOL_BEAR,
        momentum_weight=0.14,
        entry_timing_weight=0.26,
        money_flow_weight=0.18,
        volatility_quality_weight=0.24,
        relative_strength_weight=0.18,
        tp_atr_mult=0.95,
        sl_atr_mult=0.45,
    ),
}

REGIME_LABELS_KR: Dict[MarketRegime, str] = {
    MarketRegime.BULL_TREND: "상승 추세장",
    MarketRegime.SIDEWAYS: "박스권 횡보장",
    MarketRegime.HIGH_VOL_BEAR: "고변동성 약세장",
}


def detect_regime(
    asset_class: AssetClass,
    benchmark_df: pd.DataFrame | None,
) -> MarketRegimeInfo:
    """Detect current market regime from benchmark index OHLCV."""
    bench_symbol = BENCHMARK_TICKERS[asset_class]
    if benchmark_df is None or len(benchmark_df) < 60:
        return MarketRegimeInfo(
            asset_class=asset_class,
            regime=MarketRegime.SIDEWAYS,
            label_kr=REGIME_LABELS_KR[MarketRegime.SIDEWAYS],
            benchmark_symbol=bench_symbol,
            trend_score=0.0,
            volatility_percentile=50.0,
        )

    close = benchmark_df["Close"].astype(float)
    ema_50 = close.ewm(span=50, adjust=False).mean()
    ema_200 = close.ewm(span=200, adjust=False, min_periods=60).mean()

    price_vs_200 = float((close.iloc[-1] - ema_200.iloc[-1]) / max(ema_200.iloc[-1], 1e-6))
    slope_50 = float((ema_50.iloc[-1] - ema_50.iloc[-20]) / max(ema_50.iloc[-20], 1e-6)) if len(ema_50) >= 21 else 0.0
    ret_20 = float(close.pct_change(20).iloc[-1]) if len(close) >= 21 else 0.0

    raw_trend = 0.45 * np.tanh(price_vs_200 * 8.0) + 0.35 * np.tanh(slope_50 * 18.0) + 0.20 * np.tanh(ret_20 * 10.0)
    trend_score = float(np.clip(raw_trend, -1.0, 1.0))

    log_ret = np.log(close / close.shift(1)).dropna()
    rv_20 = log_ret.rolling(20, min_periods=10).std().dropna()
    if len(rv_20) >= 20:
        latest_rv = float(rv_20.iloc[-1])
        vol_pct = float((rv_20.iloc[-252:] <= latest_rv).mean() * 100.0)
    else:
        vol_pct = 50.0

    if trend_score >= 0.18 and vol_pct < 82.0:
        regime = MarketRegime.BULL_TREND
    elif trend_score <= -0.18 or (trend_score < 0.0 and vol_pct >= 75.0):
        regime = MarketRegime.HIGH_VOL_BEAR
    else:
        regime = MarketRegime.SIDEWAYS

    return MarketRegimeInfo(
        asset_class=asset_class,
        regime=regime,
        label_kr=REGIME_LABELS_KR[regime],
        benchmark_symbol=bench_symbol,
        trend_score=round(trend_score, 3),
        volatility_percentile=round(vol_pct, 1),
    )


def get_regime_profile(regime: MarketRegime) -> RegimeProfile:
    return REGIME_PROFILES[regime]
