"""Configuration, asset universes, benchmarks, and model hyperparameters for Pick3."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Dict, List


class AssetClass(str, Enum):
    KR_STOCK = "KR_STOCK"
    US_STOCK = "US_STOCK"
    CRYPTO = "CRYPTO"


@dataclass(frozen=True)
class AssetMeta:
    ticker: str
    display_symbol: str
    name: str
    asset_class: AssetClass
    currency: str
    sector: str


# Curated high-liquidity universe across KR Stocks (KOSPI/KOSDAQ), US Stocks, and Crypto.
KR_UNIVERSE: List[AssetMeta] = [
    AssetMeta("005930.KS", "005930", "삼성전자", AssetClass.KR_STOCK, "KRW", "반도체"),
    AssetMeta("000660.KS", "000660", "SK하이닉스", AssetClass.KR_STOCK, "KRW", "반도체"),
    AssetMeta("373220.KS", "373220", "LG에너지솔루션", AssetClass.KR_STOCK, "KRW", "2차전지"),
    AssetMeta("207940.KS", "207940", "삼성바이오로직스", AssetClass.KR_STOCK, "KRW", "바이오"),
    AssetMeta("005380.KS", "005380", "현대차", AssetClass.KR_STOCK, "KRW", "자동차"),
    AssetMeta("000270.KS", "000270", "기아", AssetClass.KR_STOCK, "KRW", "자동차"),
    AssetMeta("068270.KS", "068270", "셀트리온", AssetClass.KR_STOCK, "KRW", "바이오"),
    AssetMeta("105560.KS", "105560", "KB금융", AssetClass.KR_STOCK, "KRW", "금융"),
    AssetMeta("055550.KS", "055550", "신한지주", AssetClass.KR_STOCK, "KRW", "금융"),
    AssetMeta("035420.KS", "035420", "NAVER", AssetClass.KR_STOCK, "KRW", "인터넷"),
    AssetMeta("035720.KS", "035720", "카카오", AssetClass.KR_STOCK, "KRW", "인터넷"),
    AssetMeta("005490.KS", "005490", "POSCO홀딩스", AssetClass.KR_STOCK, "KRW", "소재"),
    AssetMeta("028260.KS", "028260", "삼성물산", AssetClass.KR_STOCK, "KRW", "지주"),
    AssetMeta("012330.KS", "012330", "현대모비스", AssetClass.KR_STOCK, "KRW", "자동차부품"),
    AssetMeta("006400.KS", "006400", "삼성SDI", AssetClass.KR_STOCK, "KRW", "2차전지"),
    AssetMeta("051910.KS", "051910", "LG화학", AssetClass.KR_STOCK, "KRW", "화학"),
    AssetMeta("032830.KS", "032830", "삼성생명", AssetClass.KR_STOCK, "KRW", "보험"),
    AssetMeta("086790.KS", "086790", "하나금융지주", AssetClass.KR_STOCK, "KRW", "금융"),
    AssetMeta("012450.KS", "012450", "한화에어로스페이스", AssetClass.KR_STOCK, "KRW", "방산"),
    AssetMeta("329180.KS", "329180", "HD현대중공업", AssetClass.KR_STOCK, "KRW", "조선"),
    AssetMeta("009540.KS", "009540", "HD한국조선해양", AssetClass.KR_STOCK, "KRW", "조선"),
    AssetMeta("034020.KS", "034020", "두산에너빌리티", AssetClass.KR_STOCK, "KRW", "원전/에너지"),
    AssetMeta("010130.KS", "010130", "고려아연", AssetClass.KR_STOCK, "KRW", "비철금속"),
    AssetMeta("259960.KS", "259960", "크래프톤", AssetClass.KR_STOCK, "KRW", "게임"),
    AssetMeta("196170.KQ", "196170", "알테오젠", AssetClass.KR_STOCK, "KRW", "바이오"),
    AssetMeta("247540.KQ", "247540", "에코프로비엠", AssetClass.KR_STOCK, "KRW", "2차전지"),
    AssetMeta("058470.KQ", "058470", "리노공업", AssetClass.KR_STOCK, "KRW", "반도체"),
    AssetMeta("003550.KS", "003550", "LG", AssetClass.KR_STOCK, "KRW", "지주"),
    AssetMeta("017670.KS", "017670", "SK텔레콤", AssetClass.KR_STOCK, "KRW", "통신"),
    AssetMeta("030200.KS", "030200", "KT", AssetClass.KR_STOCK, "KRW", "통신"),
]

US_UNIVERSE: List[AssetMeta] = [
    AssetMeta("NVDA", "NVDA", "NVIDIA", AssetClass.US_STOCK, "USD", "Semiconductors"),
    AssetMeta("AAPL", "AAPL", "Apple", AssetClass.US_STOCK, "USD", "Technology"),
    AssetMeta("MSFT", "MSFT", "Microsoft", AssetClass.US_STOCK, "USD", "Software"),
    AssetMeta("AMZN", "AMZN", "Amazon", AssetClass.US_STOCK, "USD", "E-Commerce/Cloud"),
    AssetMeta("GOOGL", "GOOGL", "Alphabet", AssetClass.US_STOCK, "USD", "Internet/AI"),
    AssetMeta("META", "META", "Meta Platforms", AssetClass.US_STOCK, "USD", "Social/AI"),
    AssetMeta("TSLA", "TSLA", "Tesla", AssetClass.US_STOCK, "USD", "EV/Autonomy"),
    AssetMeta("AVGO", "AVGO", "Broadcom", AssetClass.US_STOCK, "USD", "Semiconductors"),
    AssetMeta("TSM", "TSM", "TSMC", AssetClass.US_STOCK, "USD", "Semiconductors"),
    AssetMeta("AMD", "AMD", "AMD", AssetClass.US_STOCK, "USD", "Semiconductors"),
    AssetMeta("NFLX", "NFLX", "Netflix", AssetClass.US_STOCK, "USD", "Streaming"),
    AssetMeta("PLTR", "PLTR", "Palantir", AssetClass.US_STOCK, "USD", "AI/Data"),
    AssetMeta("CRM", "CRM", "Salesforce", AssetClass.US_STOCK, "USD", "Enterprise SaaS"),
    AssetMeta("ORCL", "ORCL", "Oracle", AssetClass.US_STOCK, "USD", "Cloud/Database"),
    AssetMeta("LLY", "LLY", "Eli Lilly", AssetClass.US_STOCK, "USD", "Healthcare"),
    AssetMeta("UNH", "UNH", "UnitedHealth", AssetClass.US_STOCK, "USD", "Healthcare"),
    AssetMeta("JPM", "JPM", "JPMorgan Chase", AssetClass.US_STOCK, "USD", "Financials"),
    AssetMeta("V", "V", "Visa", AssetClass.US_STOCK, "USD", "Payments"),
    AssetMeta("MA", "MA", "Mastercard", AssetClass.US_STOCK, "USD", "Payments"),
    AssetMeta("COST", "COST", "Costco", AssetClass.US_STOCK, "USD", "Retail"),
    AssetMeta("WMT", "WMT", "Walmart", AssetClass.US_STOCK, "USD", "Retail"),
    AssetMeta("XOM", "XOM", "Exxon Mobil", AssetClass.US_STOCK, "USD", "Energy"),
    AssetMeta("CAT", "CAT", "Caterpillar", AssetClass.US_STOCK, "USD", "Industrials"),
    AssetMeta("GE", "GE", "GE Aerospace", AssetClass.US_STOCK, "USD", "Aerospace"),
    AssetMeta("PANW", "PANW", "Palo Alto Networks", AssetClass.US_STOCK, "USD", "Cybersecurity"),
    AssetMeta("CRWD", "CRWD", "CrowdStrike", AssetClass.US_STOCK, "USD", "Cybersecurity"),
    AssetMeta("NOW", "NOW", "ServiceNow", AssetClass.US_STOCK, "USD", "Enterprise SaaS"),
    AssetMeta("ANET", "ANET", "Arista Networks", AssetClass.US_STOCK, "USD", "Networking"),
    AssetMeta("COIN", "COIN", "Coinbase", AssetClass.US_STOCK, "USD", "Crypto Exchange"),
    AssetMeta("UBER", "UBER", "Uber", AssetClass.US_STOCK, "USD", "Mobility"),
]

CRYPTO_UNIVERSE: List[AssetMeta] = [
    AssetMeta("BTC-USD", "BTC", "비트코인", AssetClass.CRYPTO, "USD", "Layer 1"),
    AssetMeta("ETH-USD", "ETH", "이더리움", AssetClass.CRYPTO, "USD", "Layer 1"),
    AssetMeta("SOL-USD", "SOL", "솔라나", AssetClass.CRYPTO, "USD", "Layer 1"),
    AssetMeta("XRP-USD", "XRP", "리플", AssetClass.CRYPTO, "USD", "Payments"),
    AssetMeta("BNB-USD", "BNB", "바이낸스코인", AssetClass.CRYPTO, "USD", "Exchange/L1"),
    AssetMeta("ADA-USD", "ADA", "에이다", AssetClass.CRYPTO, "USD", "Layer 1"),
    AssetMeta("DOGE-USD", "DOGE", "도지코인", AssetClass.CRYPTO, "USD", "Meme"),
    AssetMeta("AVAX-USD", "AVAX", "아발란체", AssetClass.CRYPTO, "USD", "Layer 1"),
    AssetMeta("LINK-USD", "LINK", "체인링크", AssetClass.CRYPTO, "USD", "Oracle/DeFi"),
    AssetMeta("SUI-USD", "SUI", "수이", AssetClass.CRYPTO, "USD", "Layer 1"),
    AssetMeta("DOT-USD", "DOT", "폴카닷", AssetClass.CRYPTO, "USD", "Interop"),
    AssetMeta("TRX-USD", "TRX", "트론", AssetClass.CRYPTO, "USD", "Layer 1"),
    AssetMeta("BCH-USD", "BCH", "비트코인캐시", AssetClass.CRYPTO, "USD", "Payments"),
    AssetMeta("LTC-USD", "LTC", "라이트코인", AssetClass.CRYPTO, "USD", "Payments"),
    AssetMeta("UNI-USD", "UNI", "유니스왑", AssetClass.CRYPTO, "USD", "DeFi"),
    AssetMeta("NEAR-USD", "NEAR", "니어프로토콜", AssetClass.CRYPTO, "USD", "AI/Layer 1"),
    AssetMeta("APT-USD", "APT", "앱토스", AssetClass.CRYPTO, "USD", "Layer 1"),
    AssetMeta("AAVE-USD", "AAVE", "에이브", AssetClass.CRYPTO, "USD", "DeFi"),
    AssetMeta("ATOM-USD", "ATOM", "코스모스", AssetClass.CRYPTO, "USD", "Interop"),
    AssetMeta("RENDER-USD", "RENDER", "렌더", AssetClass.CRYPTO, "USD", "AI/DePIN"),
]

ALL_UNIVERSE: List[AssetMeta] = KR_UNIVERSE + US_UNIVERSE + CRYPTO_UNIVERSE
UNIVERSE_BY_TICKER: Dict[str, AssetMeta] = {a.ticker: a for a in ALL_UNIVERSE}

BENCHMARK_TICKERS: Dict[AssetClass, str] = {
    AssetClass.KR_STOCK: "^KS11",
    AssetClass.US_STOCK: "SPY",
    AssetClass.CRYPTO: "BTC-USD",
}


@dataclass(frozen=True)
class EngineConfig:
    # Multi-horizon targets in trading/calendar bars
    horizons: tuple[int, ...] = (5, 15, 40)
    # Ensemble weights: ML vs Cross-sectional factor composite
    ml_weight: float = 0.60
    factor_weight: float = 0.40
    # Risk-Reward & diversification constraints
    picks_per_asset_class: int = 3
    min_risk_reward_ratio: float = 1.80
    max_pairwise_correlation: float = 0.80
    correlation_lookback: int = 60
    # Entry timing / Cash-hold gate thresholds
    min_buy_expected_return: float = 0.015
    min_buy_expected_sharpe: float = 0.35
    min_buy_win_probability: float = 0.52
    min_buy_conviction: float = 58.0
    # Stricter thresholds & cash reservation during HIGH_VOL_BEAR regimes
    bear_min_buy_expected_sharpe: float = 0.75
    bear_min_buy_win_probability: float = 0.56
    bear_min_buy_conviction: float = 65.0
    bear_max_buys: int = 2
    severe_bear_trend_threshold: float = -0.30
    severe_bear_vol_pct_threshold: float = 70.0
    extreme_bear_trend_threshold: float = -0.50
    extreme_bear_vol_pct_threshold: float = 80.0
    # Minimum history bars required for feature + walk-forward training
    min_history_bars: int = 260
    # Transaction cost (round-trip fee + slippage) for backtesting
    stock_round_trip_cost: float = 0.0015  # 0.15%
    crypto_round_trip_cost: float = 0.0020  # 0.20%
    # Cache directory
    cache_dir: Path = Path(__file__).resolve().parent.parent / ".cache"
    cache_ttl_seconds: int = 1800  # 30 minutes


DEFAULT_CONFIG = EngineConfig()
