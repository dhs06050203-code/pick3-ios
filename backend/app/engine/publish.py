"""Static JSON publisher for serverless GitHub Actions + GitHub Pages deployment."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from app.data.provider import MarketDataProvider, ResilientMarketDataProvider
from app.engine.backtest import run_walk_forward_backtest
from app.engine.selector import Top3Selector


def publish_static_site(
    output_dir: Path,
    provider: MarketDataProvider | None = None,
) -> dict[str, Path]:
    """Generate static JSON endpoints and a minimal status page for GitHub Pages."""
    prov = provider or ResilientMarketDataProvider()
    api_picks_dir = output_dir / "api" / "v1" / "picks"
    api_v1_dir = output_dir / "api" / "v1"
    api_picks_dir.mkdir(parents=True, exist_ok=True)
    api_v1_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate Top 3 Picks JSON
    selector = Top3Selector(provider=prov)
    top3 = selector.generate_top3()
    top3_path = api_picks_dir / "top3.json"
    top3_path.write_text(top3.model_dump_json(indent=2), encoding="utf-8")

    # 2. Generate Walk-Forward Backtest Performance JSON
    report = run_walk_forward_backtest(provider=prov)
    perf_path = api_v1_dir / "performance.json"
    perf_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

    # 3. Minimal status index.html
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sections_html = ""
    for sec in top3.asset_class_picks:
        items_html = ""
        for p in sec.picks:
            if p.action.value == "HOLD_CASH":
                items_html += (
                    f"<li><strong>#{p.rank} [현금보유] {p.name}</strong> — "
                    f"권장 현금 비중 {p.allocation_pct:.0f}% · {p.sell_timing_summary}</li>"
                )
            else:
                items_html += (
                    f"<li><strong>#{p.rank} {p.name} ({p.display_symbol})</strong> — "
                    f"매수가 {p.buy_price} {p.currency} · 보유 {p.holding_period_label} · "
                    f"목표매도가 {p.target_sell_price} (+{p.expected_return_pct:.1f}%)</li>"
                )
        sections_html += (
            f"<h3>{sec.asset_class.value} · {sec.regime.label_kr} ({sec.stance_label_kr})</h3>"
            f"<ul>{items_html}</ul>"
        )
    index_html = f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Pick3 Quant API Feed</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, sans-serif; max-width: 720px; margin: 48px auto; padding: 0 20px; color: #111; line-height: 1.6; }}
    code {{ background: #f3f4f6; padding: 2px 6px; border-radius: 6px; }}
    .meta {{ color: #666; font-size: 0.9rem; }}
  </style>
</head>
<body>
  <h1>Pick3 Quant &amp; ML Feed</h1>
  <p class="meta">Last updated: {now_str} · Data source: {top3.data_source}</p>
  <h2>Today's Picks (국내 3 · 미국 3 · 코인 3 + 현금보유)</h2>
  {sections_html}
  <h2>JSON Endpoints (iOS App)</h2>
  <ul>
    <li><a href="./api/v1/picks/top3.json"><code>/api/v1/picks/top3.json</code></a></li>
    <li><a href="./api/v1/performance.json"><code>/api/v1/performance.json</code></a></li>
  </ul>
</body>
</html>
"""
    index_path = output_dir / "index.html"
    index_path.write_text(index_html, encoding="utf-8")

    return {"top3": top3_path, "performance": perf_path, "index": index_path}


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish Pick3 static JSON feeds for GitHub Pages.")
    parser.add_argument("--out", type=Path, default=Path("public"), help="Output directory")
    args = parser.parse_args()

    paths = publish_static_site(args.out)
    for name, path in paths.items():
        print(f"Published {name:12s} -> {path.resolve()}")


if __name__ == "__main__":
    main()
