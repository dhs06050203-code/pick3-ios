"""Strictly causal Wyckoff Events/Phases and Harmonic Patterns (XABCD) timing analyzer.

All computations at the latest bar `t` use strictly historical bars `<= t` (zero look-ahead).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class WyckoffSignal:
    phase: str  # ACCUMULATION_A/B/C/D, MARKUP_E, DISTRIBUTION_C/D, MARKDOWN, NEUTRAL
    event: str  # SPRING, SOS, LPS, SC_AR, MARKUP_PULLBACK, UTAD, SOW, MARKDOWN, NONE
    label_kr: str
    bias: str  # BULLISH | BEARISH | NEUTRAL
    timing_score: float  # [-1.0, +1.0]
    summary_kr: str


@dataclass(frozen=True)
class HarmonicSignal:
    pattern: str  # GARTLEY | BAT | BUTTERFLY | CRAB | NONE
    direction: str  # BULLISH | BEARISH | NEUTRAL
    label_kr: str
    match_quality: float  # 0..100
    prz_low: Optional[float]
    prz_high: Optional[float]
    timing_score: float  # [-1.0, +1.0]
    summary_kr: str


@dataclass(frozen=True)
class CombinedTimingAnalysis:
    wyckoff: WyckoffSignal
    harmonic: HarmonicSignal
    combined_timing_score: float  # [-1.0, +1.0]
    blocks_buy: bool
    summary_kr: str


def analyze_wyckoff(df: pd.DataFrame) -> WyckoffSignal:
    """Detect Wyckoff phase and key events (Spring, SOS/LPS, SC/AR, UTAD, SOW) causally."""
    if df is None or len(df) < 70:
        return WyckoffSignal(
            phase="NEUTRAL",
            event="NONE",
            label_kr="중립 · 횡보 구간",
            bias="NEUTRAL",
            timing_score=0.0,
            summary_kr="충분한 매집/분산 구조 이력이 없어 중립으로 평가합니다.",
        )

    close = df["Close"].astype(float)
    high = df["High"].astype(float)
    low = df["Low"].astype(float)
    volume = df["Volume"].astype(float)

    curr_close = float(close.iloc[-1])
    curr_high = float(high.iloc[-1])
    curr_low = float(low.iloc[-1])
    curr_spread = max(curr_high - curr_low, 1e-8)
    close_pos = (curr_close - curr_low) / curr_spread  # 0 = closed at low, 1 = closed at high

    ema_20 = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
    ema_50 = float(close.ewm(span=50, adjust=False).mean().iloc[-1])
    ema_200 = float(close.ewm(span=200, adjust=False, min_periods=60).mean().iloc[-1])
    ema_50_prev = float(close.ewm(span=50, adjust=False).mean().iloc[-15])

    # Prior trading range strictly BEFORE the latest 5 bars so breakouts/springs are detectable
    prior_slice = df.iloc[-65:-5]
    if len(prior_slice) < 25:
        prior_slice = df.iloc[:-5]
    prior_support = float(prior_slice["Low"].quantile(0.08))
    prior_resistance = float(prior_slice["High"].quantile(0.92))
    range_height = max(prior_resistance - prior_support, curr_close * 0.02)

    recent_5 = df.iloc[-5:]
    recent_low_5 = float(recent_5["Low"].min())
    recent_high_5 = float(recent_5["High"].max())

    vol_mean_20 = float(volume.iloc[-25:-5].mean()) if len(volume) >= 25 else float(volume.mean())
    vol_std_20 = float(volume.iloc[-25:-5].std()) if len(volume) >= 25 else float(volume.std())
    vol_mean_20 = max(vol_mean_20, 1e-6)
    vol_ratio_now = float(volume.iloc[-1]) / vol_mean_20
    vol_ratio_5 = float(recent_5["Volume"].mean()) / vol_mean_20
    vol_z_5max = (float(recent_5["Volume"].max()) - vol_mean_20) / max(vol_std_20, 1e-6)

    prior_trend_60 = float((close.iloc[-6] - close.iloc[-65]) / max(close.iloc[-65], 1e-6))

    # --- 1. Bearish Distribution Events (Highest Priority Safety Checks) ---
    # UTAD (Upthrust After Distribution - Phase C): poked above resistance in last 5 bars, closed back below
    if (
        recent_high_5 > prior_resistance * 1.002
        and curr_close < prior_resistance * 0.996
        and close_pos < 0.50
        and prior_trend_60 > 0.05
    ):
        return WyckoffSignal(
            phase="DISTRIBUTION_C",
            event="UTAD",
            label_kr="분산 Phase C · 업스러스트(UTAD)",
            bias="BEARISH",
            timing_score=-0.95,
            summary_kr="저항선 돌파 실패 후 음봉 반락(UTAD)이 포착되어 추격 매수를 차단합니다.",
        )

    # SOW / LPSY (Sign of Weakness - Phase D): broke below prior support with volume expansion
    if curr_close < prior_support * 0.992 and vol_ratio_5 >= 1.05:
        return WyckoffSignal(
            phase="DISTRIBUTION_D",
            event="SOW",
            label_kr="분산 Phase D · 약세 이탈(SOW)",
            bias="BEARISH",
            timing_score=-0.90,
            summary_kr="거래량 증가와 함께 박스권 지지선을 하향 이탈(SOW)해 현금 관망이 유리합니다.",
        )

    # --- 2. Bullish Accumulation & Markup Events ---
    # SPRING (Phase C Accumulation): shook out below prior support in last 5 bars, reclaimed above support
    if (
        recent_low_5 < prior_support * 0.998
        and curr_close > prior_support * 1.003
        and close_pos >= 0.52
        and curr_close < prior_resistance
    ):
        return WyckoffSignal(
            phase="ACCUMULATION_C",
            event="SPRING",
            label_kr="매집 Phase C · 스프링(Spring)",
            bias="BULLISH",
            timing_score=0.95,
            summary_kr="지지선 하향 이탈 후 빠른 회복(Spring)이 확인되어 와이코프 기준 최적 매집 타점입니다.",
        )

    # SOS (Sign of Strength - Phase D): clean breakout above prior resistance with volume confirmation
    if (
        curr_close > prior_resistance * 1.004
        and vol_ratio_5 >= 1.10
        and close_pos >= 0.55
        and (curr_close - prior_resistance) / range_height <= 0.65
    ):
        return WyckoffSignal(
            phase="ACCUMULATION_D",
            event="SOS",
            label_kr="매집 Phase D · 강세 돌파(SOS)",
            bias="BULLISH",
            timing_score=0.82,
            summary_kr="거래량을 동반한 박스권 상단 돌파(SOS)로 상승 추세 전환이 확인되었습니다.",
        )

    # LPS (Last Point of Support - Phase D): pullback onto recently broken resistance on lighter volume
    recent_20_high = float(high.iloc[-20:-2].max())
    if (
        recent_20_high > prior_resistance * 1.015
        and prior_resistance * 0.985 <= curr_close <= prior_resistance * 1.035
        and vol_ratio_now <= 1.05
        and ema_20 >= ema_50 * 0.99
    ):
        return WyckoffSignal(
            phase="ACCUMULATION_D",
            event="LPS",
            label_kr="매집 Phase D · 최종지지(LPS)",
            bias="BULLISH",
            timing_score=0.88,
            summary_kr="돌파 이후 거래량 감소 속 지지선 안착(LPS) 구간으로 눌림목 진입 효율이 높습니다.",
        )

    # MARKUP Phase E healthy pullback
    if ema_20 > ema_50 > ema_200 and ema_50 > ema_50_prev:
        dist_ema20 = (curr_close - ema_20) / max(ema_20, 1e-6)
        if -0.025 <= dist_ema20 <= 0.035:
            return WyckoffSignal(
                phase="MARKUP_E",
                event="MARKUP_PULLBACK",
                label_kr="상승 Phase E · 추세 눌림목",
                bias="BULLISH",
                timing_score=0.60,
                summary_kr="정배열 상승 추세(Phase E) 내 20일선 부근 건전한 재매집 눌림목 구간입니다.",
            )
        if dist_ema20 > 0.07:
            return WyckoffSignal(
                phase="MARKUP_E",
                event="NONE",
                label_kr="상승 Phase E · 단기 과열",
                bias="NEUTRAL",
                timing_score=-0.15,
                summary_kr="상승 추세이나 20일선 대비 이격이 커 지정가 눌림목 대기가 필요합니다.",
            )
        return WyckoffSignal(
            phase="MARKUP_E",
            event="NONE",
            label_kr="상승 Phase E · 추세 진행",
            bias="BULLISH",
            timing_score=0.35,
            summary_kr="완만한 상승 추세(Phase E)가 유지되고 있습니다.",
        )

    # SC / AR (Phase A Stopping Action after downtrend)
    if prior_trend_60 < -0.10 and vol_z_5max >= 1.6 and close_pos >= 0.55:
        return WyckoffSignal(
            phase="ACCUMULATION_A",
            event="SC_AR",
            label_kr="매집 Phase A · 투매 진정(SC/AR)",
            bias="NEUTRAL",
            timing_score=0.25,
            summary_kr="대량 거래량 동반 하락 진정(SC/AR) 초입으로 2차 테스트 확인 후 분할 진입이 적절합니다.",
        )

    # MARKDOWN Phase
    if ema_20 < ema_50 < ema_200 and curr_close < ema_50:
        return WyckoffSignal(
            phase="MARKDOWN",
            event="MARKDOWN",
            label_kr="하락 국면(Markdown)",
            bias="BEARISH",
            timing_score=-0.65,
            summary_kr="역배열 하락 추세(Markdown)에 머물러 있어 바닥 매집 확인 전까지 보수적 대응이 필요합니다.",
        )

    # Accumulation Phase B (sideways cause building)
    pos_in_range = (curr_close - prior_support) / range_height
    if 0.05 <= pos_in_range <= 0.40:
        return WyckoffSignal(
            phase="ACCUMULATION_B",
            event="NONE",
            label_kr="매집 Phase B · 하단 박스권",
            bias="BULLISH",
            timing_score=0.28,
            summary_kr="박스권 하단(Phase B)에서 변동성을 축소하며 에너지를 축적 중입니다.",
        )

    return WyckoffSignal(
        phase="NEUTRAL",
        event="NONE",
        label_kr="중립 · 박스권 횡보",
        bias="NEUTRAL",
        timing_score=0.0,
        summary_kr="뚜렷한 매집/분산 이벤트 없이 박스권 중립 흐름을 보이고 있습니다.",
    )


def _extract_causal_zigzag(
    highs: np.ndarray,
    lows: np.ndarray,
    reversal_pct: float,
) -> List[Tuple[int, float, int]]:
    """Extract alternating swing pivots (idx, price, kind: +1 high / -1 low) strictly causally."""
    n = len(highs)
    if n < 10:
        return []

    pivots: List[Tuple[int, float, int]] = []
    direction = 0  # +1 seeking high, -1 seeking low
    extreme_idx = 0
    extreme_high = float(highs[0])
    extreme_low = float(lows[0])

    for i in range(1, n):
        h = float(highs[i])
        l = float(lows[i])

        if direction == 0:
            if h >= extreme_low * (1.0 + reversal_pct):
                pivots.append((extreme_idx, extreme_low, -1))
                direction = 1
                extreme_idx = i
                extreme_high = h
            elif l <= extreme_high * (1.0 - reversal_pct):
                pivots.append((extreme_idx, extreme_high, 1))
                direction = -1
                extreme_idx = i
                extreme_low = l
            else:
                if h > extreme_high:
                    extreme_high = h
                    extreme_idx = i
                if l < extreme_low:
                    extreme_low = l
                    extreme_idx = i
        elif direction == 1:
            if h >= extreme_high:
                extreme_high = h
                extreme_idx = i
            elif l <= extreme_high * (1.0 - reversal_pct):
                pivots.append((extreme_idx, extreme_high, 1))
                direction = -1
                extreme_idx = i
                extreme_low = l
        else:  # direction == -1
            if l <= extreme_low:
                extreme_low = l
                extreme_idx = i
            elif h >= extreme_low * (1.0 + reversal_pct):
                pivots.append((extreme_idx, extreme_low, -1))
                direction = 1
                extreme_idx = i
                extreme_high = h

    return pivots


# Classic Harmonic Pattern definitions:
# (code, kr_name, ab_range, ab_ideal, bc_range, xd_range, xd_ideal)
_HARMONIC_SPECS = [
    ("GARTLEY", "가틀리(Gartley)", (0.55, 0.69), 0.618, (0.382, 0.886), (0.73, 0.84), 0.786),
    ("BAT", "배트(Bat)", (0.35, 0.55), 0.44, (0.382, 0.886), (0.83, 0.94), 0.886),
    ("BUTTERFLY", "버터플라이(Butterfly)", (0.72, 0.85), 0.786, (0.382, 0.886), (1.20, 1.68), 1.272),
    ("CRAB", "크랩(Crab)", (0.35, 0.67), 0.50, (0.382, 0.886), (1.52, 1.72), 1.618),
]


def analyze_harmonic(df: pd.DataFrame) -> HarmonicSignal:
    """Detect Bullish/Bearish Harmonic XABCD patterns and PRZ near current price causally."""
    neutral = HarmonicSignal(
        pattern="NONE",
        direction="NEUTRAL",
        label_kr="하모닉 패턴 없음",
        match_quality=0.0,
        prz_low=None,
        prz_high=None,
        timing_score=0.0,
        summary_kr="현재 가격대 인근에 완성된 XABCD 하모닉 반전 구간(PRZ)이 없습니다.",
    )
    if df is None or len(df) < 60:
        return neutral

    window = df.iloc[-130:]
    highs = window["High"].astype(float).to_numpy()
    lows = window["Low"].astype(float).to_numpy()
    closes = window["Close"].astype(float).to_numpy()
    curr_close = float(closes[-1])

    # Volatility-adaptive ZigZag thresholds so both low-vol stocks and volatile crypto work cleanly
    log_ret = np.diff(np.log(np.clip(closes, 1e-8, None)))
    daily_vol = float(np.std(log_ret[-30:])) if len(log_ret) >= 15 else 0.02
    base_rev = float(np.clip(daily_vol * 2.4, 0.032, 0.11))

    best_match: Optional[HarmonicSignal] = None
    best_quality = 0.0

    for scale in (0.85, 1.15):
        pivots = _extract_causal_zigzag(highs, lows, reversal_pct=base_rev * scale)
        if len(pivots) < 4:
            continue

        # Evaluate last 4 confirmed pivots as X, A, B, C, with current price (or recent extreme) as D
        x_idx, x_p, x_kind = pivots[-4]
        a_idx, a_p, a_kind = pivots[-3]
        b_idx, b_p, b_kind = pivots[-2]
        c_idx, c_p, c_kind = pivots[-1]

        # Must alternate strictly and C should not be too stale
        if not (x_kind == -a_kind and a_kind == -b_kind and b_kind == -c_kind):
            continue
        if (len(closes) - 1 - c_idx) > 35:
            continue

        xa = abs(a_p - x_p)
        ab = abs(b_p - a_p)
        bc = abs(c_p - b_p)
        if xa <= 1e-6 or ab <= 1e-6 or bc <= 1e-6:
            continue

        ab_xa = ab / xa
        bc_ab = bc / ab

        # Bullish pattern: X(low) -> A(high) -> B(low) -> C(high) -> D(current low/close)
        if x_kind == -1 and a_kind == 1 and c_p > curr_close:
            d_p = min(curr_close, float(lows[-3:].min()))
            ad_xa = (a_p - d_p) / xa
            direction = "BULLISH"
        # Bearish pattern: X(high) -> A(low) -> B(high) -> C(low) -> D(current high/close)
        elif x_kind == 1 and a_kind == -1 and c_p < curr_close:
            d_p = max(curr_close, float(highs[-3:].max()))
            ad_xa = (d_p - a_p) / xa
            direction = "BEARISH"
        else:
            continue

        for code, kr_name, ab_rng, ab_ideal, bc_rng, xd_rng, xd_ideal in _HARMONIC_SPECS:
            if not (ab_rng[0] <= ab_xa <= ab_rng[1]):
                continue
            if not (bc_rng[0] <= bc_ab <= bc_rng[1]):
                continue
            if not (xd_rng[0] <= ad_xa <= xd_rng[1]):
                continue

            # Compute ideal D price and Potential Reversal Zone (PRZ)
            if direction == "BULLISH":
                ideal_d = a_p - xd_ideal * xa
            else:
                ideal_d = a_p + xd_ideal * xa

            prz_band = max(ideal_d * 0.015, xa * 0.03)
            prz_low = round(max(ideal_d - prz_band, 1e-4), 4)
            prz_high = round(ideal_d + prz_band, 4)

            # Check proximity of current close to PRZ (within 5%)
            dist_prz = abs(curr_close - ideal_d) / max(curr_close, 1e-6)
            if dist_prz > 0.055:
                continue

            ab_err = abs(ab_xa - ab_ideal) / max(ab_ideal, 0.1)
            xd_err = abs(ad_xa - xd_ideal) / max(xd_ideal, 0.1)
            quality = float(np.clip(100.0 - (ab_err * 95.0 + xd_err * 140.0 + dist_prz * 300.0), 45.0, 96.0))

            if quality > best_quality:
                best_quality = quality
                strength = float(np.clip(0.45 + 0.50 * ((quality - 45.0) / 51.0), 0.45, 0.95))
                signed_score = strength if direction == "BULLISH" else -strength
                dir_kr = "상승 반전" if direction == "BULLISH" else "하락 반전 경계"
                summary = (
                    f"{dir_kr} {kr_name} PRZ 구간(일치도 {quality:.0f}%)에 근접해 "
                    + (
                        "피보나치 되돌림 기반 눌림목 매수 타점으로 유효합니다."
                        if direction == "BULLISH"
                        else "단기 고점 반전 리스크가 높아 추격 매수를 경계해야 합니다."
                    )
                )
                best_match = HarmonicSignal(
                    pattern=code,
                    direction=direction,
                    label_kr=f"{dir_kr} {kr_name}",
                    match_quality=round(quality, 1),
                    prz_low=prz_low,
                    prz_high=prz_high,
                    timing_score=round(signed_score, 3),
                    summary_kr=summary,
                )

    return best_match or neutral


def analyze_timing_patterns(df: pd.DataFrame) -> CombinedTimingAnalysis:
    """Combine Wyckoff and Harmonic timing signals into an actionable timing assessment."""
    wyckoff = analyze_wyckoff(df)
    harmonic = analyze_harmonic(df)

    # Weighted blend: Wyckoff captures volume+structure (60%), Harmonic captures Fibonacci PRZ geometry (40%)
    if harmonic.pattern != "NONE":
        combined = float(np.clip(0.60 * wyckoff.timing_score + 0.40 * harmonic.timing_score, -1.0, 1.0))
    else:
        combined = float(np.clip(wyckoff.timing_score, -1.0, 1.0))

    # Hard block on BUY when clear Wyckoff distribution or strong Bearish Harmonic PRZ appears
    blocks_buy = (
        wyckoff.event in {"UTAD", "SOW"}
        or (harmonic.direction == "BEARISH" and harmonic.match_quality >= 70.0)
    )

    parts = [f"와이코프: {wyckoff.label_kr}"]
    if harmonic.pattern != "NONE":
        parts.append(f"하모닉: {harmonic.label_kr}({harmonic.match_quality:.0f}%)")
    summary_kr = " · ".join(parts)

    return CombinedTimingAnalysis(
        wyckoff=wyckoff,
        harmonic=harmonic,
        combined_timing_score=round(combined, 3),
        blocks_buy=blocks_buy,
        summary_kr=summary_kr,
    )
