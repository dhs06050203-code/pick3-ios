"""Pydantic API schemas aligned 1:1 with iOS PickModels.swift."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from app.config import AssetClass


class MarketRegime(str, Enum):
    BULL_TREND = "BULL_TREND"
    SIDEWAYS = "SIDEWAYS"
    HIGH_VOL_BEAR = "HIGH_VOL_BEAR"


class PickAction(str, Enum):
    BUY = "BUY"
    HOLD_CASH = "HOLD_CASH"


class MarketRegimeInfo(BaseModel):
    asset_class: AssetClass
    regime: MarketRegime
    label_kr: str
    benchmark_symbol: str
    trend_score: float = Field(..., description="Normalized trend score in [-1, 1]")
    volatility_percentile: float = Field(..., ge=0.0, le=100.0)


class FactorBreakdown(BaseModel):
    momentum: float = Field(..., ge=0.0, le=100.0)
    entry_timing: float = Field(..., ge=0.0, le=100.0)
    money_flow: float = Field(..., ge=0.0, le=100.0)
    volatility_quality: float = Field(..., ge=0.0, le=100.0)
    relative_strength: float = Field(..., ge=0.0, le=100.0)
    ml_prediction: float = Field(..., ge=0.0, le=100.0)


class TimingSignals(BaseModel):
    wyckoff_phase: str
    wyckoff_event: str
    wyckoff_label_kr: str
    wyckoff_bias: str  # BULLISH | BEARISH | NEUTRAL
    harmonic_pattern: str
    harmonic_direction: str  # BULLISH | BEARISH | NEUTRAL
    harmonic_label_kr: str
    harmonic_match_quality: float = Field(default=0.0, ge=0.0, le=100.0)
    harmonic_prz_low: Optional[float] = None
    harmonic_prz_high: Optional[float] = None
    timing_score: float = Field(default=0.0, ge=-1.0, le=1.0)
    summary_kr: str


class PickRecommendation(BaseModel):
    rank: int = Field(..., ge=1, le=3)
    action: PickAction = Field(default=PickAction.BUY)
    allocation_pct: float = Field(default=33.3, ge=0.0, le=100.0)
    ticker: str
    display_symbol: str
    name: str
    asset_class: AssetClass
    currency: str
    sector: str

    # Current & Recommended Buy Pricing
    current_price: float
    buy_price: float
    buy_zone_low: float
    buy_zone_high: float
    buy_discount_pct: float = Field(
        ..., description="Percentage difference of buy_price vs current_price (negative means pullback entry)"
    )

    # Dynamic Holding Period
    holding_days_min: int
    holding_days_max: int
    holding_period_label: str  # e.g., "10~15일"

    # Triple-Barrier Sell Timing & Risk Management
    target_sell_price: float
    expected_return_pct: float
    stop_loss_price: float
    stop_loss_pct: float
    risk_reward_ratio: float
    target_sell_date: date
    trailing_stop_pct: float
    sell_timing_summary: str
    exit_strategy_detail: str

    # Model Conviction & Explainability
    conviction_score: float = Field(..., ge=0.0, le=100.0)
    win_probability_pct: float = Field(..., ge=0.0, le=100.0)
    expected_sharpe: float
    regime: MarketRegime
    rationale_points: List[str]
    factor_breakdown: FactorBreakdown
    timing_signals: Optional[TimingSignals] = None


class AssetClassPicks(BaseModel):
    asset_class: AssetClass
    regime: MarketRegimeInfo
    buy_count: int = Field(..., ge=0, le=3)
    cash_allocation_pct: float = Field(..., ge=0.0, le=100.0)
    stance_label_kr: str
    stance_summary: str
    picks: List[PickRecommendation] = Field(..., min_length=1, max_length=3)


class Top3Response(BaseModel):
    generated_at: datetime
    as_of_date: date
    data_source: str
    market_regimes: List[MarketRegimeInfo]
    picks: List[PickRecommendation] = Field(..., min_length=1, max_length=3)
    asset_class_picks: List[AssetClassPicks] = Field(default_factory=list)
    disclaimer: str = (
        "본 추천은 과거 시장 데이터와 정량적 ML/팩터 모델을 기반으로 산출된 참고 정보이며, "
        "투자 수익을 보장하지 않습니다. 모든 투자 판단과 책임은 투자자 본인에게 있습니다."
    )


class AssetClassPerformance(BaseModel):
    asset_class: AssetClass
    trades: int
    win_rate_pct: float
    avg_return_pct: float


class BacktestReport(BaseModel):
    generated_at: datetime
    period_start: date
    period_end: date
    data_source: str
    total_trades: int
    win_rate_pct: float
    avg_return_per_trade_pct: float
    cumulative_return_pct: float
    annualized_sharpe: float
    max_drawdown_pct: float
    avg_holding_days: float
    profit_factor: float
    exit_breakdown: Dict[str, int]
    by_asset_class: List[AssetClassPerformance]
