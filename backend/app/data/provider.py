"""Market data provider abstraction with YFinance live provider and synthetic deterministic fallback.

Architecture note:
    To integrate Korea Investment & Securities OpenAPI (KIS) or Polygon.io later,
    implement `MarketDataProvider.fetch_ohlcv_batch()` and swap it in `create_default_provider()`.
"""

from __future__ import annotations

import hashlib
import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import numpy as np
import pandas as pd

from app.config import (
    ALL_UNIVERSE,
    BENCHMARK_TICKERS,
    DEFAULT_CONFIG,
    UNIVERSE_BY_TICKER,
    AssetClass,
)

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = ["Open", "High", "Low", "Close", "Volume"]


def _normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and normalize an OHLCV DataFrame to standard columns and UTC-naive DatetimeIndex."""
    if df is None or df.empty:
        return pd.DataFrame(columns=REQUIRED_COLUMNS)

    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [c[0] for c in out.columns]

    missing = [c for c in REQUIRED_COLUMNS if c not in out.columns]
    if missing:
        return pd.DataFrame(columns=REQUIRED_COLUMNS)

    out = out[REQUIRED_COLUMNS].copy()
    out.index = pd.to_datetime(out.index)
    if out.index.tz is not None:
        out.index = out.index.tz_localize(None)
    out = out.sort_index()
    out = out[~out.index.duplicated(keep="last")]

    for col in REQUIRED_COLUMNS:
        out[col] = pd.to_numeric(out[col], errors="coerce")

    out = out.dropna(subset=["Open", "High", "Low", "Close"])
    out["Volume"] = out["Volume"].fillna(0.0).clip(lower=0.0)
    out = out[out["Close"] > 0]
    return out


class MarketDataProvider(ABC):
    """Abstract base class for market data sources."""

    source_name: str = "abstract"

    @abstractmethod
    def fetch_ohlcv_batch(
        self,
        tickers: Iterable[str],
        period_days: int = 550,
    ) -> Dict[str, pd.DataFrame]:
        """Fetch daily OHLCV DataFrames keyed by ticker."""


class YFinanceMarketDataProvider(MarketDataProvider):
    """Fetches KR/US stocks and Crypto OHLCV via Yahoo Finance with local disk caching."""

    source_name = "Yahoo Finance (Live Public Data)"

    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        cache_ttl_seconds: int = DEFAULT_CONFIG.cache_ttl_seconds,
    ) -> None:
        self.cache_dir = cache_dir or DEFAULT_CONFIG.cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl_seconds = cache_ttl_seconds

    def _cache_path(self, ticker: str) -> Path:
        safe = ticker.replace("/", "_").replace("^", "IDX_")
        return self.cache_dir / f"{safe}.csv"

    def _load_cached(self, ticker: str) -> Optional[pd.DataFrame]:
        path = self._cache_path(ticker)
        if not path.exists():
            return None
        age = time.time() - path.stat().st_mtime
        if age > self.cache_ttl_seconds:
            return None
        try:
            df = pd.read_csv(path, index_col=0, parse_dates=True)
            norm = _normalize_ohlcv(df)
            return norm if not norm.empty else None
        except Exception:
            return None

    def _save_cache(self, ticker: str, df: pd.DataFrame) -> None:
        try:
            df.to_csv(self._cache_path(ticker))
        except Exception as exc:
            logger.debug("Failed to cache %s: %s", ticker, exc)

    def fetch_ohlcv_batch(
        self,
        tickers: Iterable[str],
        period_days: int = 550,
    ) -> Dict[str, pd.DataFrame]:
        import yfinance as yf

        ticker_list = list(dict.fromkeys(tickers))
        result: Dict[str, pd.DataFrame] = {}
        to_download: List[str] = []

        for t in ticker_list:
            cached = self._load_cached(t)
            if cached is not None:
                result[t] = cached
            else:
                to_download.append(t)

        if not to_download:
            return result

        end_dt = datetime.now(timezone.utc).date() + timedelta(days=1)
        start_dt = end_dt - timedelta(days=period_days)

        # Download in chunks to avoid Yahoo Finance rate limits / timeouts
        chunk_size = 20
        for i in range(0, len(to_download), chunk_size):
            chunk = to_download[i : i + chunk_size]
            try:
                raw = yf.download(
                    tickers=chunk,
                    start=start_dt.isoformat(),
                    end=end_dt.isoformat(),
                    interval="1d",
                    group_by="ticker",
                    auto_adjust=True,
                    progress=False,
                    threads=True,
                    timeout=6,
                )
            except Exception as exc:
                logger.warning("yfinance batch download failed for chunk %s: %s", chunk[:3], exc)
                if i == 0:
                    break
                continue

            if raw is None or raw.empty:
                if i == 0:
                    break
                continue

            added_in_chunk = 0
            if len(chunk) == 1:
                t = chunk[0]
                norm = _normalize_ohlcv(raw)
                if not norm.empty:
                    result[t] = norm
                    self._save_cache(t, norm)
                    added_in_chunk += 1
            else:
                top_levels = set(raw.columns.get_level_values(0)) if isinstance(raw.columns, pd.MultiIndex) else set()
                for t in chunk:
                    if t not in top_levels:
                        continue
                    sub = raw[t]
                    norm = _normalize_ohlcv(sub)
                    if not norm.empty:
                        result[t] = norm
                        self._save_cache(t, norm)
                        added_in_chunk += 1

            if i == 0 and added_in_chunk == 0:
                break

        return result


class SyntheticMarketDataProvider(MarketDataProvider):
    """Deterministic realistic multi-asset OHLCV generator for offline testing & CI.

    Generates correlated factor-driven price series across KR stocks, US stocks, and Crypto
    with realistic volatility regimes, momentum persistence, mean-reversion pullbacks, and volume surges.
    """

    source_name = "Simulated Market Feed (Offline Deterministic Fallback)"

    def __init__(self, seed: int = 42, end_date: Optional[datetime] = None) -> None:
        self.seed = seed
        self.end_date = end_date or datetime(2026, 12, 8)

    def _ticker_seed(self, ticker: str) -> int:
        digest = hashlib.sha256(f"{self.seed}:{ticker}".encode()).hexdigest()
        return int(digest[:8], 16)

    def fetch_ohlcv_batch(
        self,
        tickers: Iterable[str],
        period_days: int = 550,
    ) -> Dict[str, pd.DataFrame]:
        n_bars = max(360, int(period_days * 0.72))
        dates = pd.bdate_range(end=self.end_date, periods=n_bars)

        # Shared macro factors per asset class so correlations & benchmark alphas are realistic
        base_rng = np.random.default_rng(self.seed)
        macro_factors: Dict[AssetClass, np.ndarray] = {}
        for ac, (drift, vol) in {
            AssetClass.KR_STOCK: (0.00025, 0.011),
            AssetClass.US_STOCK: (0.00050, 0.010),
            AssetClass.CRYPTO: (0.00080, 0.028),
        }.items():
            # Smoothly evolving regime drift + AR(1) shocks
            t = np.linspace(0, 4 * np.pi, n_bars)
            regime_wave = drift + (vol * 0.12) * np.sin(t + base_rng.uniform(0, 2 * np.pi))
            shocks = base_rng.normal(0.0, vol, size=n_bars)
            macro_factors[ac] = regime_wave + shocks

        result: Dict[str, pd.DataFrame] = {}

        # Generate benchmarks first
        for ac, bench_ticker in BENCHMARK_TICKERS.items():
            if bench_ticker in tickers:
                result[bench_ticker] = self._build_series(
                    bench_ticker,
                    dates,
                    macro_factors[ac],
                    base_price={"^KS11": 2650.0, "SPY": 595.0, "BTC-USD": 92000.0}[bench_ticker],
                    beta=1.0,
                    idio_vol=0.003,
                    base_volume=1.5e7,
                )

        # Generate individual assets
        for ticker in tickers:
            if ticker in result:
                continue
            meta = UNIVERSE_BY_TICKER.get(ticker)
            ac = meta.asset_class if meta else AssetClass.US_STOCK
            rng = np.random.default_rng(self._ticker_seed(ticker))

            if ac == AssetClass.KR_STOCK:
                base_price = float(rng.uniform(25_000, 450_000))
                idio_vol = float(rng.uniform(0.012, 0.024))
                base_volume = float(rng.uniform(3e5, 8e6))
            elif ac == AssetClass.US_STOCK:
                base_price = float(rng.uniform(45, 780))
                idio_vol = float(rng.uniform(0.011, 0.025))
                base_volume = float(rng.uniform(2e6, 4e7))
            else:
                base_price = float(rng.uniform(0.5, 3500))
                idio_vol = float(rng.uniform(0.024, 0.048))
                base_volume = float(rng.uniform(5e6, 9e7))

            beta = float(rng.uniform(0.65, 1.35))
            result[ticker] = self._build_series(
                ticker,
                dates,
                macro_factors[ac],
                base_price=base_price,
                beta=beta,
                idio_vol=idio_vol,
                base_volume=base_volume,
            )

        return result

    def _build_series(
        self,
        ticker: str,
        dates: pd.DatetimeIndex,
        macro_ret: np.ndarray,
        base_price: float,
        beta: float,
        idio_vol: float,
        base_volume: float,
    ) -> pd.DataFrame:
        rng = np.random.default_rng(self._ticker_seed(ticker) + 7)
        n = len(dates)

        # Latent alpha state (persistent momentum + occasional regime shift)
        alpha_state = np.zeros(n)
        state = rng.normal(0.0, 0.0008)
        for i in range(n):
            if i % 35 == 0:
                state = 0.55 * state + rng.normal(0.0, 0.0014)
            alpha_state[i] = state

        idio = rng.normal(0.0, idio_vol, size=n)
        # Add mild mean reversion on extreme 3-day moves to mimic realistic pullback entries
        returns = np.zeros(n)
        for i in range(n):
            recent = returns[i - 1] + returns[i - 2] if i >= 2 else 0.0
            mr_term = -0.06 * recent
            returns[i] = np.clip(beta * macro_ret[i] + alpha_state[i] + idio[i] + mr_term, -0.18, 0.22)

        close = base_price * np.exp(np.cumsum(returns))
        prev_close = np.concatenate([[base_price], close[:-1]])
        gap = rng.normal(0.0, idio_vol * 0.25, size=n)
        open_p = prev_close * np.exp(gap)
        intraday_range = np.abs(rng.normal(0.0, idio_vol * 0.85, size=n)) + 0.004
        high = np.maximum(open_p, close) * (1.0 + intraday_range * 0.65)
        low = np.minimum(open_p, close) * (1.0 - intraday_range * 0.65)
        low = np.maximum(low, close * 0.75)

        # Volume surges when absolute return or positive momentum accelerates
        vol_mult = np.exp(rng.normal(0.0, 0.35, size=n) + 8.0 * np.abs(returns))
        volume = base_volume * np.clip(vol_mult, 0.3, 6.0)

        return pd.DataFrame(
            {"Open": open_p, "High": high, "Low": low, "Close": close, "Volume": volume},
            index=dates,
        )


class ResilientMarketDataProvider(MarketDataProvider):
    """Attempts live public market data first and falls back gracefully if offline/rate-limited."""

    def __init__(self, allow_fallback: bool = True) -> None:
        self.live = YFinanceMarketDataProvider()
        self.fallback = SyntheticMarketDataProvider()
        self.allow_fallback = allow_fallback
        self.source_name = self.live.source_name

    def fetch_ohlcv_batch(
        self,
        tickers: Iterable[str],
        period_days: int = 550,
    ) -> Dict[str, pd.DataFrame]:
        ticker_list = list(dict.fromkeys(tickers))
        data = self.live.fetch_ohlcv_batch(ticker_list, period_days=period_days)

        # Require at least 15 assets + 2 benchmarks for live data to be considered healthy
        if len(data) >= min(15, len(ticker_list)):
            self.source_name = self.live.source_name
            return data

        if not self.allow_fallback:
            return data

        logger.warning(
            "Live market data returned only %d/%d tickers; falling back to %s.",
            len(data),
            len(ticker_list),
            self.fallback.source_name,
        )
        self.source_name = self.fallback.source_name
        return self.fallback.fetch_ohlcv_batch(ticker_list, period_days=period_days)


def get_all_required_tickers() -> List[str]:
    """All universe tickers plus benchmark indices."""
    tickers = [a.ticker for a in ALL_UNIVERSE]
    for bench in BENCHMARK_TICKERS.values():
        if bench not in tickers:
            tickers.append(bench)
    return tickers
