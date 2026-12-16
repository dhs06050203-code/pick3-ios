"""Purged Walk-Forward Backtester simulating Triple-Barrier execution with transaction costs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from app.config import DEFAULT_CONFIG, AssetClass, EngineConfig
from app.data.provider import MarketDataProvider, ResilientMarketDataProvider, get_all_required_tickers
from app.engine.selector import Top3Selector
from app.schemas import AssetClassPerformance, BacktestReport, PickAction


@dataclass
class SimulatedTrade:
    ticker: str
    asset_class: AssetClass
    entry_date: pd.Timestamp
    exit_date: pd.Timestamp
    holding_days: int
    net_return: float
    exit_reason: str  # TAKE_PROFIT | STOP_LOSS | TIME_EXIT


def _simulate_triple_barrier_trade(
    future_df: pd.DataFrame,
    buy_price: float,
    target_price: float,
    stop_price: float,
    max_bars: int,
    round_trip_cost: float,
) -> Optional[SimulatedTrade]:
    """Simulate realistic limit entry + Triple-Barrier exit over future OHLCV bars."""
    if future_df.empty:
        return None

    # Allow up to 3 sessions for limit buy order to fill; if not filled, enter at bar-0 open if close enough
    entry_idx = None
    entry_exec_price = buy_price
    for i in range(min(3, len(future_df))):
        row = future_df.iloc[i]
        if float(row["Low"]) <= buy_price:
            entry_idx = i
            entry_exec_price = min(buy_price, float(row["Open"])) if float(row["Open"]) < buy_price else buy_price
            break

    if entry_idx is None:
        # Limit pullback didn't trigger within 3 days -> skip trade (disciplined limit entry)
        return None

    window = future_df.iloc[entry_idx + 1 : entry_idx + 1 + max_bars]
    if window.empty:
        return None

    entry_date = future_df.index[entry_idx]
    for step, (dt, row) in enumerate(window.iterrows(), start=1):
        low = float(row["Low"])
        high = float(row["High"])
        # Conservative ordering: check stop-loss first if both barriers touched in same bar
        if low <= stop_price:
            gross = (stop_price - entry_exec_price) / entry_exec_price
            return SimulatedTrade(
                ticker="",
                asset_class=AssetClass.US_STOCK,
                entry_date=entry_date,
                exit_date=dt,
                holding_days=step,
                net_return=gross - round_trip_cost,
                exit_reason="STOP_LOSS",
            )
        if high >= target_price:
            gross = (target_price - entry_exec_price) / entry_exec_price
            return SimulatedTrade(
                ticker="",
                asset_class=AssetClass.US_STOCK,
                entry_date=entry_date,
                exit_date=dt,
                holding_days=step,
                net_return=gross - round_trip_cost,
                exit_reason="TAKE_PROFIT",
            )

    # Vertical barrier: time exit at close of final bar
    final_close = float(window["Close"].iloc[-1])
    gross = (final_close - entry_exec_price) / entry_exec_price
    return SimulatedTrade(
        ticker="",
        asset_class=AssetClass.US_STOCK,
        entry_date=entry_date,
        exit_date=window.index[-1],
        holding_days=len(window),
        net_return=gross - round_trip_cost,
        exit_reason="TIME_EXIT",
    )


def run_walk_forward_backtest(
    provider: Optional[MarketDataProvider] = None,
    config: EngineConfig = DEFAULT_CONFIG,
    rebalance_step_bars: int = 15,
    n_rebalances: int = 8,
) -> BacktestReport:
    """Run strictly causal walk-forward backtest across historical rebalance dates."""
    prov = provider or ResilientMarketDataProvider()
    tickers = get_all_required_tickers()
    full_data = prov.fetch_ohlcv_batch(tickers, period_days=720)

    # Build common calendar from most complete benchmark
    bench_lengths = [(t, len(df)) for t, df in full_data.items() if len(df) >= 220]
    if not bench_lengths:
        raise RuntimeError("Insufficient historical bars for walk-forward backtest.")

    ref_ticker = max(bench_lengths, key=lambda x: x[1])[0]
    ref_dates = full_data[ref_ticker].index
    max_horizon = max(config.horizons)

    # Rebalance points leave at least `max_horizon + 5` future bars to resolve Triple-Barrier
    end_idx = len(ref_dates) - max_horizon - 5
    start_idx = max(180, end_idx - rebalance_step_bars * (n_rebalances - 1))
    rebalance_indices = list(range(start_idx, end_idx + 1, rebalance_step_bars))

    selector = Top3Selector(provider=prov, config=config)
    trades: List[SimulatedTrade] = []
    portfolio_period_returns: List[float] = []

    for idx in rebalance_indices:
        cutoff_dt = ref_dates[idx]
        sliced_data = {
            t: df.loc[df.index <= cutoff_dt]
            for t, df in full_data.items()
            if len(df.loc[df.index <= cutoff_dt]) >= 120
        }
        try:
            top3 = selector.generate_top3_from_data(
                sliced_data,
                data_source=prov.source_name,
                as_of=cutoff_dt.date(),
            )
        except Exception:
            continue

        period_rets: List[float] = []
        all_section_picks = (
            [p for sec in top3.asset_class_picks for p in sec.picks]
            if top3.asset_class_picks
            else top3.picks
        )
        for pick in all_section_picks:
            if pick.action == PickAction.HOLD_CASH:
                # Holding cash preserves capital (0% return) for its allocated slots
                cash_slots = max(1, int(round(pick.allocation_pct / 33.3)))
                period_rets.extend([0.0] * cash_slots)
                continue
            full_df = full_data.get(pick.ticker)
            if full_df is None:
                continue
            future_df = full_df.loc[full_df.index > cutoff_dt]
            cost = (
                config.crypto_round_trip_cost
                if pick.asset_class == AssetClass.CRYPTO
                else config.stock_round_trip_cost
            )
            max_bars = pick.holding_days_max
            sim = _simulate_triple_barrier_trade(
                future_df=future_df,
                buy_price=pick.buy_price,
                target_price=pick.target_sell_price,
                stop_price=pick.stop_loss_price,
                max_bars=max_bars,
                round_trip_cost=cost,
            )
            if sim is not None:
                sim.ticker = pick.ticker
                sim.asset_class = pick.asset_class
                trades.append(sim)
                period_rets.append(sim.net_return)

        if period_rets:
            portfolio_period_returns.append(float(np.mean(period_rets)))

    if not trades:
        raise RuntimeError("Walk-forward backtest produced 0 filled trades.")

    returns = np.array([t.net_return for t in trades], dtype=float)
    wins = returns > 0
    win_rate = float(wins.mean() * 100.0)
    avg_ret = float(returns.mean() * 100.0)

    # Equal-weight portfolio equity curve across rebalance periods
    p_rets = np.array(portfolio_period_returns, dtype=float)
    equity = np.cumprod(1.0 + p_rets)
    cum_return = float((equity[-1] - 1.0) * 100.0)
    running_max = np.maximum.accumulate(np.concatenate([[1.0], equity]))[1:]
    drawdowns = (equity - running_max) / running_max
    max_dd = float(drawdowns.min() * 100.0)

    periods_per_year = 252.0 / max(rebalance_step_bars, 1)
    p_std = float(np.std(p_rets, ddof=1)) if len(p_rets) > 1 else 0.0
    sharpe = float((np.mean(p_rets) / p_std) * np.sqrt(periods_per_year)) if p_std > 1e-8 else 0.0

    gross_profit = float(returns[returns > 0].sum())
    gross_loss = float(abs(returns[returns < 0].sum()))
    profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 1e-8 else 3.0

    exit_counts: Dict[str, int] = {"TAKE_PROFIT": 0, "STOP_LOSS": 0, "TIME_EXIT": 0}
    for t in trades:
        exit_counts[t.exit_reason] = exit_counts.get(t.exit_reason, 0) + 1

    by_asset: List[AssetClassPerformance] = []
    for ac in AssetClass:
        ac_trades = [t for t in trades if t.asset_class == ac]
        if not ac_trades:
            continue
        ac_rets = np.array([t.net_return for t in ac_trades], dtype=float)
        by_asset.append(
            AssetClassPerformance(
                asset_class=ac,
                trades=len(ac_trades),
                win_rate_pct=round(float((ac_rets > 0).mean() * 100.0), 1),
                avg_return_pct=round(float(ac_rets.mean() * 100.0), 2),
            )
        )

    return BacktestReport(
        generated_at=datetime.now(timezone.utc),
        period_start=ref_dates[rebalance_indices[0]].date(),
        period_end=ref_dates[min(len(ref_dates) - 1, rebalance_indices[-1] + max_horizon)].date(),
        data_source=prov.source_name,
        total_trades=len(trades),
        win_rate_pct=round(win_rate, 1),
        avg_return_per_trade_pct=round(avg_ret, 2),
        cumulative_return_pct=round(cum_return, 2),
        annualized_sharpe=round(sharpe, 2),
        max_drawdown_pct=round(max_dd, 2),
        avg_holding_days=round(float(np.mean([t.holding_days for t in trades])), 1),
        profit_factor=profit_factor,
        exit_breakdown=exit_counts,
        by_asset_class=by_asset,
    )


if __name__ == "__main__":
    print("=== Running Pick3 Purged Walk-Forward Backtest ===")
    report = run_walk_forward_backtest()
    print(f"Data Source      : {report.data_source}")
    print(f"Period           : {report.period_start} ~ {report.period_end}")
    print(f"Total Trades     : {report.total_trades}")
    print(f"Win Rate         : {report.win_rate_pct:.1f}%")
    print(f"Avg Return/Trade : {report.avg_return_per_trade_pct:+.2f}%")
    print(f"Cumulative Return: {report.cumulative_return_pct:+.2f}%")
    print(f"Annualized Sharpe: {report.annualized_sharpe:.2f}")
    print(f"Max Drawdown     : {report.max_drawdown_pct:.2f}%")
    print(f"Profit Factor    : {report.profit_factor:.2f}")
    print(f"Avg Holding Days : {report.avg_holding_days:.1f}d")
    print(f"Exit Breakdown   : {report.exit_breakdown}")
    for row in report.by_asset_class:
        print(
            f"  - {row.asset_class.value:8s}: {row.trades:2d} trades | "
            f"win {row.win_rate_pct:5.1f}% | avg {row.avg_return_pct:+6.2f}%"
        )

    print("\n=== Latest Live Top 3 Recommendations ===")
    top3 = Top3Selector().generate_top3()
    for p in top3.picks:
        print(
            f"#{p.rank} [{p.asset_class.value}] {p.name} ({p.display_symbol}) | "
            f"확신도 {p.conviction_score:.1f} | 매수가 {p.buy_price} ({p.currency}) | "
            f"보유 {p.holding_period_label} | 목표매도가 {p.target_sell_price} (+{p.expected_return_pct:.1f}%) | "
            f"손절가 {p.stop_loss_price} ({p.stop_loss_pct:.1f}%) | 손익비 {p.risk_reward_ratio:.1f}:1"
        )
