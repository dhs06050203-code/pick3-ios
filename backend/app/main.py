"""FastAPI REST Server for Pick3 iOS App."""

from __future__ import annotations

import logging
import time
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.config import DEFAULT_CONFIG
from app.engine.backtest import run_walk_forward_backtest
from app.engine.selector import Top3Selector
from app.schemas import BacktestReport, Top3Response

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

app = FastAPI(
    title="Pick3 Quant & ML Investment API",
    description="심플하지만 파워풀한 다중자산(국내주식·미국주식·코인) Top 3 추천 엔진 API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class _ServiceCache:
    def __init__(self) -> None:
        self.selector = Top3Selector()
        self.top3: Optional[Top3Response] = None
        self.top3_ts: float = 0.0
        self.performance: Optional[BacktestReport] = None
        self.performance_ts: float = 0.0


_cache = _ServiceCache()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "pick3-backend", "version": "1.0.0"}


@app.get("/api/v1/picks/top3", response_model=Top3Response)
@app.get("/api/v1/picks/top3.json", response_model=Top3Response)
def get_top3_picks(refresh: bool = Query(default=False, description="캐시를 무시하고 즉시 재계산")) -> Top3Response:
    now = time.time()
    if (
        not refresh
        and _cache.top3 is not None
        and (now - _cache.top3_ts) < DEFAULT_CONFIG.cache_ttl_seconds
    ):
        return _cache.top3

    try:
        result = _cache.selector.generate_top3()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Failed to generate Top 3 picks: {exc}") from exc

    _cache.top3 = result
    _cache.top3_ts = now
    return result


@app.get("/api/v1/performance", response_model=BacktestReport)
@app.get("/api/v1/performance.json", response_model=BacktestReport)
def get_performance(refresh: bool = Query(default=False, description="백테스트 즉시 재실행")) -> BacktestReport:
    now = time.time()
    # Cache backtest report for 6 hours
    if not refresh and _cache.performance is not None and (now - _cache.performance_ts) < 21600:
        return _cache.performance

    try:
        report = run_walk_forward_backtest()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Failed to compute backtest report: {exc}") from exc

    _cache.performance = report
    _cache.performance_ts = now
    return report
