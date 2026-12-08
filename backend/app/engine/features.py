"""Vectorized multi-factor quantitative feature engineering (strictly causal / no look-ahead)."""

from __future__ import annotations

from typing import List, Optional

import numpy as np
import pandas as pd

FEATURE_COLUMNS: List[str] = [
    # 1. Trend & Risk-Adjusted Momentum
    "ret_5d",
    "ret_10d",
    "ret_20d",
    "ret_60d",
    "ret_120d",
    "risk_adj_mom_20",
    "risk_adj_mom_60",
    "ema_align_20_50",
    "ema_align_50_200",
    "macd_hist_norm",
    "macd_accel",
    "adx_14",
    # 2. Entry Timing & Overextension Avoidance
    "rsi_14",
    "stoch_k_14",
    "bb_pct_b",
    "dist_vwap_20",
    "dist_ema_20",
    # 3. Volume & Money Flow
    "vol_zscore_20",
    "obv_slope_20",
    "cmf_20",
    # 4. Volatility & Tail Risk
    "atr_14_pct",
    "gk_vol_20",
    "bb_squeeze",
    "downside_vol_20",
    "mdd_60",
    # 5. Cross-Asset Relative Strength (Alpha vs Benchmark)
    "rel_alpha_20",
    "rel_alpha_60",
]


def _safe_div(num: pd.Series, den: pd.Series, fill: float = 0.0) -> pd.Series:
    res = num / den.replace(0.0, np.nan)
    return res.replace([np.inf, -np.inf], np.nan).fillna(fill)


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    prev_close = df["Close"].shift(1)
    tr = pd.concat(
        [
            (high - low).abs(),
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()


def compute_adx(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    up_move = high.diff()
    down_move = -low.diff()

    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    atr = compute_atr(df, period=period)
    plus_di = 100.0 * _safe_div(
        pd.Series(plus_dm, index=df.index).ewm(alpha=1.0 / period, adjust=False).mean(),
        atr,
    )
    minus_di = 100.0 * _safe_div(
        pd.Series(minus_dm, index=df.index).ewm(alpha=1.0 / period, adjust=False).mean(),
        atr,
    )
    dx = 100.0 * _safe_div((plus_di - minus_di).abs(), plus_di + minus_di)
    return dx.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()


def compute_features(
    df: pd.DataFrame,
    benchmark_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """Compute 27 causal quantitative features for a single asset OHLCV DataFrame.

    Every feature at index `t` depends strictly on data at or before `t`.
    """
    close = df["Close"].astype(float)
    high = df["High"].astype(float)
    low = df["Low"].astype(float)
    open_p = df["Open"].astype(float)
    volume = df["Volume"].astype(float)

    log_ret = np.log(close / close.shift(1))
    vol_20 = log_ret.rolling(20, min_periods=10).std().clip(lower=1e-4)
    vol_60 = log_ret.rolling(60, min_periods=20).std().clip(lower=1e-4)

    feat = pd.DataFrame(index=df.index)

    # --- 1. Trend & Risk-Adjusted Momentum ---
    feat["ret_5d"] = close.pct_change(5)
    feat["ret_10d"] = close.pct_change(10)
    feat["ret_20d"] = close.pct_change(20)
    feat["ret_60d"] = close.pct_change(60)
    feat["ret_120d"] = close.pct_change(120)

    feat["risk_adj_mom_20"] = feat["ret_20d"] / (vol_20 * np.sqrt(20))
    feat["risk_adj_mom_60"] = feat["ret_60d"] / (vol_60 * np.sqrt(60))

    ema_12 = close.ewm(span=12, adjust=False).mean()
    ema_20 = close.ewm(span=20, adjust=False).mean()
    ema_26 = close.ewm(span=26, adjust=False).mean()
    ema_50 = close.ewm(span=50, adjust=False).mean()
    ema_200 = close.ewm(span=200, adjust=False, min_periods=60).mean()

    feat["ema_align_20_50"] = _safe_div(ema_20 - ema_50, ema_50)
    feat["ema_align_50_200"] = _safe_div(ema_50 - ema_200, ema_200)

    macd = ema_12 - ema_26
    macd_signal = macd.ewm(span=9, adjust=False).mean()
    macd_hist = macd - macd_signal
    feat["macd_hist_norm"] = _safe_div(macd_hist, close)
    feat["macd_accel"] = feat["macd_hist_norm"].diff(3)
    feat["adx_14"] = compute_adx(df, period=14) / 100.0

    # --- 2. Entry Timing & Overextension Avoidance ---
    delta = close.diff()
    gain = delta.clip(lower=0.0).ewm(alpha=1.0 / 14.0, adjust=False).mean()
    loss = (-delta.clip(upper=0.0)).ewm(alpha=1.0 / 14.0, adjust=False).mean()
    rs = _safe_div(gain, loss, fill=1.0)
    feat["rsi_14"] = (100.0 - (100.0 / (1.0 + rs))) / 100.0

    low_14 = low.rolling(14, min_periods=5).min()
    high_14 = high.rolling(14, min_periods=5).max()
    feat["stoch_k_14"] = _safe_div(close - low_14, high_14 - low_14, fill=0.5)

    sma_20 = close.rolling(20, min_periods=10).mean()
    std_20 = close.rolling(20, min_periods=10).std().clip(lower=1e-6)
    bb_upper = sma_20 + 2.0 * std_20
    bb_lower = sma_20 - 2.0 * std_20
    feat["bb_pct_b"] = _safe_div(close - bb_lower, bb_upper - bb_lower, fill=0.5)

    typical_price = (high + low + close) / 3.0
    tp_vol = typical_price * volume
    vwap_20 = _safe_div(
        tp_vol.rolling(20, min_periods=5).sum(),
        volume.rolling(20, min_periods=5).sum(),
        fill=np.nan,
    ).fillna(sma_20)
    feat["dist_vwap_20"] = _safe_div(close - vwap_20, vwap_20)
    feat["dist_ema_20"] = _safe_div(close - ema_20, ema_20)

    # --- 3. Volume & Money Flow ---
    log_vol = np.log1p(volume)
    vol_mean = log_vol.rolling(20, min_periods=10).mean()
    vol_std = log_vol.rolling(20, min_periods=10).std().clip(lower=1e-4)
    feat["vol_zscore_20"] = ((log_vol - vol_mean) / vol_std).clip(-4.0, 4.0)

    obv_dir = np.sign(close.diff()).fillna(0.0)
    obv = (obv_dir * volume).cumsum()
    obv_std = obv.rolling(20, min_periods=10).std().clip(lower=1e-4)
    feat["obv_slope_20"] = ((obv - obv.shift(20)) / (obv_std + 1e-6)).clip(-5.0, 5.0)

    mf_mult = _safe_div((close - low) - (high - close), high - low, fill=0.0)
    mf_vol = mf_mult * volume
    feat["cmf_20"] = _safe_div(
        mf_vol.rolling(20, min_periods=10).sum(),
        volume.rolling(20, min_periods=10).sum(),
        fill=0.0,
    ).clip(-1.0, 1.0)

    # --- 4. Volatility & Tail Risk ---
    atr_14 = compute_atr(df, period=14)
    feat["atr_14_pct"] = _safe_div(atr_14, close).clip(0.001, 0.25)

    hl_ratio = np.log((high / low.clip(lower=1e-6)).clip(lower=1.0))
    co_ratio = np.log((close / open_p.clip(lower=1e-6)).clip(lower=1e-4))
    gk_var = 0.5 * (hl_ratio ** 2) - (2.0 * np.log(2.0) - 1.0) * (co_ratio ** 2)
    feat["gk_vol_20"] = np.sqrt(gk_var.rolling(20, min_periods=10).mean().clip(lower=1e-8))

    bb_width = _safe_div(bb_upper - bb_lower, sma_20)
    keltner_width = _safe_div(3.0 * atr_14, ema_20)
    feat["bb_squeeze"] = _safe_div(bb_width, keltner_width, fill=1.0).clip(0.2, 3.0)

    neg_ret = log_ret.clip(upper=0.0)
    feat["downside_vol_20"] = np.sqrt((neg_ret ** 2).rolling(20, min_periods=10).mean().clip(lower=1e-8))

    roll_max_60 = close.rolling(60, min_periods=15).max()
    feat["mdd_60"] = _safe_div(close - roll_max_60, roll_max_60)

    # --- 5. Relative Strength (Alpha vs Benchmark) ---
    if benchmark_df is not None and not benchmark_df.empty:
        bench_close = benchmark_df["Close"].astype(float).reindex(df.index).ffill()
        bench_ret_20 = bench_close.pct_change(20).fillna(0.0)
        bench_ret_60 = bench_close.pct_change(60).fillna(0.0)
        feat["rel_alpha_20"] = feat["ret_20d"] - bench_ret_20
        feat["rel_alpha_60"] = feat["ret_60d"] - bench_ret_60
    else:
        feat["rel_alpha_20"] = 0.0
        feat["rel_alpha_60"] = 0.0

    # Auxiliary price-level columns used by pricing/triple-barrier (not ML features)
    feat["_atr_14"] = atr_14
    feat["_vwap_20"] = vwap_20
    feat["_ema_20"] = ema_20
    feat["_vol_20"] = vol_20
    feat["_support_20"] = low.rolling(20, min_periods=10).quantile(0.20)
    feat["_resistance_20"] = high.rolling(20, min_periods=10).quantile(0.85)

    return feat
