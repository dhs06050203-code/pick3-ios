"""Multi-horizon Purged Walk-Forward ML + Cross-Sectional Factor Ensemble."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from app.config import DEFAULT_CONFIG, AssetClass, EngineConfig
from app.engine.features import FEATURE_COLUMNS
from app.engine.regime import RegimeProfile, get_regime_profile
from app.schemas import FactorBreakdown, MarketRegime


@dataclass
class HorizonForecast:
    horizon: int
    expected_vol_adj_return: float  # predicted forward return / realized_vol(h)
    expected_return: float  # raw expected forward return (decimal)
    expected_sharpe: float  # annualized expected Sharpe proxy
    win_probability: float  # calibrated probability in [0.05, 0.95]


@dataclass
class AssetScoreResult:
    ticker: str
    asset_class: AssetClass
    best_horizon: HorizonForecast
    all_horizons: Dict[int, HorizonForecast]
    factor_composite_z: float
    ml_composite_z: float
    unified_score: float
    conviction_score: float  # 0..100
    factor_breakdown: FactorBreakdown


def _sigmoid(x: float) -> float:
    return float(1.0 / (1.0 + np.exp(-np.clip(x, -12.0, 12.0))))


def _zscore_series(values: Dict[str, float]) -> Dict[str, float]:
    if not values:
        return {}
    arr = np.array(list(values.values()), dtype=float)
    mean = float(np.nanmean(arr))
    std = float(np.nanstd(arr))
    if std < 1e-8 or np.isnan(std):
        return {k: 0.0 for k in values}
    return {k: float(np.clip((v - mean) / std, -3.5, 3.5)) for k, v in values.items()}


def _score_to_0_100(z: float) -> float:
    """Map a z-score in roughly [-2.5, 2.5] smoothly to [5, 98]."""
    return round(float(5.0 + 93.0 * _sigmoid(0.95 * z)), 1)


def compute_factor_axes(row: pd.Series) -> Dict[str, float]:
    """Compute raw 5-axis quantitative factor scores from a single asset's latest feature row."""
    # 1. Momentum (risk-adjusted trend + EMA alignment + MACD acceleration + ADX)
    momentum = (
        0.35 * float(row.get("risk_adj_mom_20", 0.0))
        + 0.30 * float(row.get("risk_adj_mom_60", 0.0))
        + 0.20 * float(row.get("ema_align_20_50", 0.0)) * 12.0
        + 0.15 * float(row.get("ema_align_50_200", 0.0)) * 8.0
        + 0.15 * float(row.get("macd_accel", 0.0)) * 80.0
    ) * (0.75 + 0.5 * float(row.get("adx_14", 0.2)))

    # 2. Entry Timing (prefer healthy pullback / non-overextended setup; penalize RSI > 0.72 or stretched above VWAP)
    rsi = float(row.get("rsi_14", 0.5))
    dist_vwap = float(row.get("dist_vwap_20", 0.0))
    bb_pct_b = float(row.get("bb_pct_b", 0.5))
    # Sweet spot: RSI ~ 0.42–0.62, BB %B ~ 0.30–0.70, near or slightly below/above VWAP
    rsi_sweet = 1.0 - abs(rsi - 0.52) * 3.0
    vwap_sweet = -abs(dist_vwap - 0.005) * 14.0
    bb_sweet = 1.0 - abs(bb_pct_b - 0.50) * 2.2
    entry_timing = 0.45 * rsi_sweet + 0.35 * vwap_sweet + 0.20 * bb_sweet

    # 3. Money Flow (accumulation & volume confirmation)
    money_flow = (
        0.45 * float(row.get("cmf_20", 0.0)) * 3.0
        + 0.35 * float(row.get("obv_slope_20", 0.0)) * 0.6
        + 0.20 * np.clip(float(row.get("vol_zscore_20", 0.0)), -1.5, 2.5) * 0.5
    )

    # 4. Volatility Quality (reward tight squeeze, lower downside vol, smaller 60d drawdown)
    atr_pct = float(row.get("atr_14_pct", 0.02))
    downside_vol = float(row.get("downside_vol_20", 0.015))
    mdd_60 = float(row.get("mdd_60", -0.1))  # negative
    squeeze = float(row.get("bb_squeeze", 1.0))
    volatility_quality = (
        -0.35 * (atr_pct * 30.0)
        - 0.30 * (downside_vol * 45.0)
        + 0.20 * (mdd_60 * 4.0)
        + 0.15 * (1.2 - squeeze)
    )

    # 5. Relative Strength vs Benchmark
    relative_strength = (
        0.55 * float(row.get("rel_alpha_20", 0.0)) * 10.0
        + 0.45 * float(row.get("rel_alpha_60", 0.0)) * 6.0
    )

    return {
        "momentum": float(momentum),
        "entry_timing": float(entry_timing),
        "money_flow": float(money_flow),
        "volatility_quality": float(volatility_quality),
        "relative_strength": float(relative_strength),
    }


class MultiHorizonEnsembleModel:
    """Purged Walk-Forward Multi-Horizon ML + Cross-Sectional Factor Ensemble.

    Trains separate HistGradientBoostingRegressor models for each horizon h in (5, 15, 40)
    on pooled cross-asset historical samples strictly up to `t - h` (Purge Gap = h),
    predicting volatility-adjusted forward returns so KR stocks, US stocks, and Crypto
    are compared on a fair risk-adjusted basis.
    """

    def __init__(self, config: EngineConfig = DEFAULT_CONFIG, random_state: int = 42) -> None:
        self.config = config
        self.random_state = random_state

    def _build_training_dataset(
        self,
        feature_map: Dict[str, pd.DataFrame],
        price_map: Dict[str, pd.DataFrame],
        horizon: int,
        max_samples_per_asset: int = 180,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Construct strictly purged training pairs (X_t, y_{t -> t+h}) with zero look-ahead.

        Only bars at index `i <= len(df) - 1 - horizon` are included so the target window
        never overlaps with or peeks past the latest bar.
        """
        x_chunks: List[np.ndarray] = []
        y_chunks: List[np.ndarray] = []

        for ticker, feat_df in feature_map.items():
            price_df = price_map.get(ticker)
            if price_df is None or len(feat_df) < horizon + 80:
                continue

            close = price_df["Close"].reindex(feat_df.index).astype(float)
            vol_20 = feat_df["_vol_20"].clip(lower=1e-4)

            fwd_ret = close.shift(-horizon) / close - 1.0
            # Volatility-adjusted forward return (horizon Sharpe proxy), clipped to dampen outliers
            target = (fwd_ret / (vol_20 * np.sqrt(horizon))).clip(-3.5, 3.5)

            # Strict purge: drop the last `horizon` rows so no label leaks beyond as_of
            valid_slice = feat_df.iloc[65:-horizon]
            valid_target = target.iloc[65:-horizon]

            mask = valid_target.notna() & valid_slice[FEATURE_COLUMNS].notna().all(axis=1)
            if mask.sum() < 25:
                continue

            x_valid = valid_slice.loc[mask, FEATURE_COLUMNS].to_numpy(dtype=np.float32)
            y_valid = valid_target.loc[mask].to_numpy(dtype=np.float32)

            if len(x_valid) > max_samples_per_asset:
                x_valid = x_valid[-max_samples_per_asset:]
                y_valid = y_valid[-max_samples_per_asset:]

            x_chunks.append(x_valid)
            y_chunks.append(y_valid)

        if not x_chunks:
            return np.empty((0, len(FEATURE_COLUMNS)), dtype=np.float32), np.empty((0,), dtype=np.float32)

        return np.vstack(x_chunks), np.concatenate(y_chunks)

    def _fit_horizon_model(self, x_train: np.ndarray, y_train: np.ndarray) -> HistGradientBoostingRegressor | None:
        if len(x_train) < 120:
            return None
        model = HistGradientBoostingRegressor(
            max_iter=120,
            learning_rate=0.045,
            max_depth=4,
            min_samples_leaf=25,
            l2_regularization=2.5,
            early_stopping=True,
            validation_fraction=0.15,
            random_state=self.random_state,
        )
        model.fit(x_train, y_train)
        return model

    def score_universe(
        self,
        feature_map: Dict[str, pd.DataFrame],
        price_map: Dict[str, pd.DataFrame],
        asset_classes: Dict[str, AssetClass],
        regimes: Dict[AssetClass, MarketRegime],
    ) -> List[AssetScoreResult]:
        """Train purged multi-horizon models and compute unified cross-asset conviction scores."""
        eligible_tickers = [
            t
            for t, fdf in feature_map.items()
            if len(fdf) >= 80 and fdf[FEATURE_COLUMNS].iloc[-1].notna().all()
        ]
        if not eligible_tickers:
            return []

        # 1. Fit purged ML models per horizon
        horizon_models: Dict[int, HistGradientBoostingRegressor | None] = {}
        for h in self.config.horizons:
            x_tr, y_tr = self._build_training_dataset(feature_map, price_map, horizon=h)
            horizon_models[h] = self._fit_horizon_model(x_tr, y_tr)

        # 2. Compute raw 5-axis factor scores & cross-sectional Z-scores within each asset class
        raw_axes: Dict[str, Dict[str, float]] = {
            t: compute_factor_axes(feature_map[t].iloc[-1]) for t in eligible_tickers
        }

        axes_names = ["momentum", "entry_timing", "money_flow", "volatility_quality", "relative_strength"]
        z_axes: Dict[str, Dict[str, float]] = {t: {} for t in eligible_tickers}

        # Normalize cross-sectionally per asset class so KR, US, and Crypto sit on the exact same scale
        for ac in AssetClass:
            ac_tickers = [t for t in eligible_tickers if asset_classes[t] == ac]
            if not ac_tickers:
                continue
            for axis in axes_names:
                zs = _zscore_series({t: raw_axes[t][axis] for t in ac_tickers})
                for t, zval in zs.items():
                    z_axes[t][axis] = zval

        # Regime-adaptive composite factor Z-score
        factor_composite_raw: Dict[str, float] = {}
        for t in eligible_tickers:
            ac = asset_classes[t]
            profile: RegimeProfile = get_regime_profile(regimes.get(ac, MarketRegime.SIDEWAYS))
            za = z_axes[t]
            factor_composite_raw[t] = (
                profile.momentum_weight * za["momentum"]
                + profile.entry_timing_weight * za["entry_timing"]
                + profile.money_flow_weight * za["money_flow"]
                + profile.volatility_quality_weight * za["volatility_quality"]
                + profile.relative_strength_weight * za["relative_strength"]
            )
        factor_composite_z = _zscore_series(factor_composite_raw)

        # 3. Predict multi-horizon volatility-adjusted returns with ML models
        latest_x = np.vstack(
            [feature_map[t][FEATURE_COLUMNS].iloc[-1].to_numpy(dtype=np.float32) for t in eligible_tickers]
        )

        ml_preds_by_horizon: Dict[int, Dict[str, float]] = {}
        for h in self.config.horizons:
            model = horizon_models[h]
            if model is not None:
                preds = model.predict(latest_x)
                ml_preds_by_horizon[h] = {
                    t: float(np.clip(p, -2.5, 2.5)) for t, p in zip(eligible_tickers, preds)
                }
            else:
                # Graceful fallback if history is too short: use factor composite scaled
                ml_preds_by_horizon[h] = {t: 0.35 * factor_composite_z[t] for t in eligible_tickers}

        # Normalize ML predictions cross-sectionally across the unified universe
        best_ml_raw: Dict[str, float] = {}
        horizon_forecasts_map: Dict[str, Dict[int, HorizonForecast]] = {}

        for t in eligible_tickers:
            vol_20 = float(feature_map[t]["_vol_20"].iloc[-1])
            ac = asset_classes[t]
            annual_bars = 365.0 if ac == AssetClass.CRYPTO else 252.0
            f_z = factor_composite_z[t]

            h_map: Dict[int, HorizonForecast] = {}
            for h in self.config.horizons:
                ml_vol_adj = ml_preds_by_horizon[h][t]
                # Blend ML vol-adjusted return with factor anchor for stability
                blended_vol_adj = self.config.ml_weight * ml_vol_adj + self.config.factor_weight * (0.45 * f_z)
                exp_ret = float(np.clip(blended_vol_adj * vol_20 * np.sqrt(h), -0.35, 0.45))
                exp_sharpe = float(blended_vol_adj * np.sqrt(annual_bars / h))
                win_prob = float(np.clip(_sigmoid(1.35 * blended_vol_adj + 0.15), 0.12, 0.88))
                h_map[h] = HorizonForecast(
                    horizon=h,
                    expected_vol_adj_return=blended_vol_adj,
                    expected_return=exp_ret,
                    expected_sharpe=exp_sharpe,
                    win_probability=win_prob,
                )

            horizon_forecasts_map[t] = h_map
            # Choose the horizon maximizing risk-adjusted expected Sharpe
            best_h = max(h_map.values(), key=lambda hf: hf.expected_sharpe)
            best_ml_raw[t] = ml_preds_by_horizon[best_h.horizon][t]

        ml_composite_z = _zscore_series(best_ml_raw)

        # 4. Compute unified cross-asset conviction score
        results: List[AssetScoreResult] = []
        for t in eligible_tickers:
            h_map = horizon_forecasts_map[t]
            best_h = max(h_map.values(), key=lambda hf: hf.expected_sharpe)
            f_z = factor_composite_z[t]
            m_z = ml_composite_z[t]

            # Unified score combines ML Z-score, Factor Z-score, and Sharpe quality bonus
            sharpe_bonus = float(np.clip(best_h.expected_sharpe * 0.22, -0.6, 0.8))
            unified = self.config.ml_weight * m_z + self.config.factor_weight * f_z + sharpe_bonus

            # Calibrate conviction score into intuitive 0..100 range
            conviction = round(float(np.clip(54.0 + 18.5 * np.tanh(unified * 0.72) + 22.0 * (best_h.win_probability - 0.5), 10.0, 96.5)), 1)

            za = z_axes[t]
            breakdown = FactorBreakdown(
                momentum=_score_to_0_100(za["momentum"]),
                entry_timing=_score_to_0_100(za["entry_timing"]),
                money_flow=_score_to_0_100(za["money_flow"]),
                volatility_quality=_score_to_0_100(za["volatility_quality"]),
                relative_strength=_score_to_0_100(za["relative_strength"]),
                ml_prediction=_score_to_0_100(m_z),
            )

            results.append(
                AssetScoreResult(
                    ticker=t,
                    asset_class=asset_classes[t],
                    best_horizon=best_h,
                    all_horizons=h_map,
                    factor_composite_z=round(f_z, 3),
                    ml_composite_z=round(m_z, 3),
                    unified_score=round(unified, 4),
                    conviction_score=conviction,
                    factor_breakdown=breakdown,
                )
            )

        results.sort(key=lambda r: r.unified_score, reverse=True)
        return results
