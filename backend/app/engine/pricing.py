"""Triple-Barrier pricing engine: recommended buy price, dynamic holding period, target sell & stop-loss."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd

from app.config import DEFAULT_CONFIG, AssetClass, EngineConfig
from app.engine.model import AssetScoreResult
from app.engine.patterns import CombinedTimingAnalysis
from app.engine.regime import get_regime_profile
from app.schemas import MarketRegime


@dataclass(frozen=True)
class TradePlan:
    current_price: float
    buy_price: float
    buy_zone_low: float
    buy_zone_high: float
    buy_discount_pct: float
    holding_days_min: int
    holding_days_max: int
    holding_period_label: str
    target_sell_price: float
    expected_return_pct: float
    stop_loss_price: float
    stop_loss_pct: float
    risk_reward_ratio: float
    target_sell_date: date
    trailing_stop_pct: float
    sell_timing_summary: str
    exit_strategy_detail: str


def _round_price(price: float, currency: str) -> float:
    """Round price to market-appropriate tick precision."""
    if currency == "KRW":
        if price >= 500_000:
            step = 1000.0
        elif price >= 100_000:
            step = 500.0
        elif price >= 50_000:
            step = 100.0
        elif price >= 10_000:
            step = 50.0
        else:
            step = 10.0
        return float(round(price / step) * step)

    # USD stocks & crypto
    if price >= 1000:
        return round(price, 1)
    if price >= 10:
        return round(price, 2)
    if price >= 1:
        return round(price, 3)
    return round(price, 4)


def _add_holding_days(as_of: date, bars: int, asset_class: AssetClass) -> date:
    """Convert trading bars to calendar target sell date."""
    if asset_class == AssetClass.CRYPTO:
        return as_of + timedelta(days=bars)
    # Approximate trading days -> calendar days (skip weekends)
    cal_days = int(round(bars * 7.0 / 5.0))
    target = as_of + timedelta(days=max(cal_days, bars))
    while target.weekday() >= 5:
        target += timedelta(days=1)
    return target


def build_trade_plan(
    score: AssetScoreResult,
    latest_features: pd.Series,
    current_price: float,
    currency: str,
    regime: MarketRegime,
    as_of: date,
    config: EngineConfig = DEFAULT_CONFIG,
    timing: Optional[CombinedTimingAnalysis] = None,
) -> Optional[TradePlan]:
    """Compute Triple-Barrier buy price, holding period, target sell, and stop-loss.

    Returns None if the candidate fails the minimum Risk-Reward Ratio constraint.
    """
    atr = float(latest_features.get("_atr_14", current_price * 0.02))
    atr = max(atr, current_price * 0.005)
    vwap_20 = float(latest_features.get("_vwap_20", current_price))
    support_20 = float(latest_features.get("_support_20", current_price * 0.96))
    resistance_20 = float(latest_features.get("_resistance_20", current_price * 1.05))
    rsi = float(latest_features.get("rsi_14", 0.5))

    profile = get_regime_profile(regime)
    horizon = score.best_horizon.horizon

    # --- 1. Recommended Buy Price (avoid chasing spikes; realistic pullback limit entry) ---
    anchor = min(current_price, max(vwap_20, support_20))
    # If asset is slightly overheated (RSI > 0.62), ask for a deeper pullback; otherwise enter near spot
    pullback_atr_mult = 0.40 if rsi > 0.62 else 0.22
    if timing is not None and timing.wyckoff.event in {"SPRING", "LPS"}:
        # High-conviction Wyckoff reversal/retest: slightly tighter pullback so limit fills cleanly
        pullback_atr_mult = min(pullback_atr_mult, 0.18)

    raw_buy = min(current_price * 0.996, max(anchor, current_price - pullback_atr_mult * atr))

    # Align entry price toward Bullish Harmonic PRZ when PRZ sits just below current price
    if (
        timing is not None
        and timing.harmonic.direction == "BULLISH"
        and timing.harmonic.prz_low is not None
        and timing.harmonic.prz_high is not None
    ):
        prz_mid = 0.5 * (timing.harmonic.prz_low + timing.harmonic.prz_high)
        if current_price * 0.965 <= prz_mid <= current_price:
            raw_buy = 0.55 * raw_buy + 0.45 * prz_mid

    # Cap max discount so limit order remains realistically fillable within 1–2 sessions
    max_discount = 0.032 if score.asset_class == AssetClass.CRYPTO else 0.022
    raw_buy = max(raw_buy, current_price * (1.0 - max_discount))

    buy_price = _round_price(raw_buy, currency)
    buy_zone_low = _round_price(max(buy_price - 0.35 * atr, buy_price * 0.975), currency)
    buy_zone_high = _round_price(min(current_price, buy_price + 0.25 * atr), currency)
    if buy_zone_high < buy_price:
        buy_zone_high = buy_price
    if buy_zone_low > buy_price:
        buy_zone_low = buy_price

    buy_discount_pct = round(((buy_price - current_price) / current_price) * 100.0, 2)

    # --- 2. Dynamic Holding Period Range ---
    if horizon <= 5:
        h_min, h_max = 4, 8
    elif horizon <= 15:
        h_min, h_max = 10, 18
    else:
        h_min, h_max = 25, 45
    holding_label = f"{h_min}~{h_max}일"
    target_sell_date = _add_holding_days(as_of, horizon, score.asset_class)

    # --- 3. Triple-Barrier Target Sell (Upper) & Stop-Loss (Lower) ---
    horizon_scale = float(np.sqrt(horizon))
    model_up_move = max(score.best_horizon.expected_return, 0.025)
    atr_up_move = (profile.tp_atr_mult * atr * horizon_scale) / buy_price

    # Blend ML expected return and volatility-scaled ATR target, anchored slightly above near resistance
    raw_tp_pct = 0.55 * atr_up_move + 0.45 * model_up_move
    max_tp_pct = 0.35 if score.asset_class == AssetClass.CRYPTO else 0.24
    min_tp_pct = 0.045 if score.asset_class == AssetClass.CRYPTO else 0.035
    tp_pct = float(np.clip(raw_tp_pct, min_tp_pct, max_tp_pct))

    # Give mild boost if resistance sits slightly higher than raw target (natural magnet)
    if resistance_20 > buy_price * (1.0 + tp_pct * 0.85):
        tp_pct = float(min(max_tp_pct, tp_pct * 1.08))

    # Stop-loss based on ATR & regime risk budget
    raw_sl_pct = (profile.sl_atr_mult * atr * np.sqrt(min(horizon, 20))) / buy_price
    max_sl_pct = 0.11 if score.asset_class == AssetClass.CRYPTO else 0.075
    min_sl_pct = 0.020 if score.asset_class == AssetClass.CRYPTO else 0.015
    sl_pct = float(np.clip(raw_sl_pct, min_sl_pct, max_sl_pct))

    # Enforce strict minimum Risk-Reward Ratio
    if tp_pct / sl_pct < config.min_risk_reward_ratio:
        # Try tightening stop-loss slightly within realistic noise floor
        tightened_sl = tp_pct / config.min_risk_reward_ratio
        if tightened_sl < min_sl_pct:
            return None
        sl_pct = tightened_sl

    target_sell_price = _round_price(buy_price * (1.0 + tp_pct), currency)
    stop_loss_price = _round_price(buy_price * (1.0 - sl_pct), currency)

    actual_tp_pct = ((target_sell_price - buy_price) / buy_price) * 100.0
    actual_sl_pct = ((buy_price - stop_loss_price) / buy_price) * 100.0
    if actual_sl_pct <= 0.1:
        return None

    rr_ratio = round(actual_tp_pct / actual_sl_pct, 2)
    if rr_ratio < config.min_risk_reward_ratio - 0.05:
        return None

    trailing_stop_pct = round(float(np.clip((1.5 * atr / buy_price) * 100.0, 2.0, 9.0)), 1)

    date_str = target_sell_date.strftime("%m/%d")
    sell_summary = f"목표가 도달 또는 {date_str} 청산 · 손익비 {rr_ratio:.1f}:1"
    exit_detail = (
        f"1) 목표 매도가 도달 시 전량 또는 50% 분할 익절\n"
        f"2) 목표가 미도달 시 {target_sell_date.isoformat()}({holding_label}) 종가 기준 시간 청산\n"
        f"3) 수익 구간(+{actual_tp_pct * 0.5:.1f}% 이상) 진입 후 고점 대비 -{trailing_stop_pct:.1f}% 이탈 시 트레일링 익절\n"
        f"4) 종가 기준 손절가(-{actual_sl_pct:.1f}%) 하향 이탈 시 기계적 손절"
    )

    return TradePlan(
        current_price=_round_price(current_price, currency),
        buy_price=buy_price,
        buy_zone_low=buy_zone_low,
        buy_zone_high=buy_zone_high,
        buy_discount_pct=buy_discount_pct,
        holding_days_min=h_min,
        holding_days_max=h_max,
        holding_period_label=holding_label,
        target_sell_price=target_sell_price,
        expected_return_pct=round(actual_tp_pct, 2),
        stop_loss_price=stop_loss_price,
        stop_loss_pct=round(-actual_sl_pct, 2),
        risk_reward_ratio=rr_ratio,
        target_sell_date=target_sell_date,
        trailing_stop_pct=trailing_stop_pct,
        sell_timing_summary=sell_summary,
        exit_strategy_detail=exit_detail,
    )
