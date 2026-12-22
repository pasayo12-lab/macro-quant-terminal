"""
Exports the Quant Command Center + 40-Year Battle Arena + Static Chart/Watchlist JSONs
into docs/ for 24/7 zero-cost, never-sleeping GitHub Pages hosting!
"""

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import OUTPUT_DIR, PROJECT_DIR
from build_quant_command_center import build_command_center
from command_center_server import analyze_single_ticker, get_chart_ohlcv

STATIC_TICKERS = ["QQQ", "SPY", "SOXX", "QLD", "SOXL", "SCHD", "NVDA", "TSLA"]


def export_github_pages():
    docs_dir = PROJECT_DIR / "docs"
    api_dir = docs_dir / "static_api"
    api_dir.mkdir(parents=True, exist_ok=True)

    # 1. Ensure latest HTML is built
    build_command_center()

    # 2. Export static OHLCV chart JSONs for key tickers
    print(f"[EXPORT] Baking static candlestick charts for {len(STATIC_TICKERS)} tickers...", flush=True)
    for tk in STATIC_TICKERS:
        try:
            d = get_chart_ohlcv(tk)
            (api_dir / f"ohlcv_{tk}.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        except Exception as exc:
            print(f"  [WARN] Chart export skipped for {tk}: {exc}", flush=True)

    # 3. Export static watchlist analysis JSON
    print("[EXPORT] Baking static watchlist snapshot...", flush=True)
    wl_results = [analyze_single_ticker(tk) for tk in STATIC_TICKERS]
    (api_dir / "watchlist.json").write_text(json.dumps({"results": wl_results}, ensure_ascii=False), encoding="utf-8")

    # 4. Copy HTML pages to docs/ (index.html = quant_command_center.html)
    shutil.copy2(OUTPUT_DIR / "quant_command_center.html", docs_dir / "index.html")
    if (OUTPUT_DIR / "40yr_strategy_battle.html").exists():
        shutil.copy2(OUTPUT_DIR / "40yr_strategy_battle.html", docs_dir / "40yr_strategy_battle.html")

    # Also copy static_api into outputs/ so local static file preview works too
    out_api = OUTPUT_DIR / "static_api"
    if out_api.exists():
        shutil.rmtree(out_api)
    shutil.copytree(api_dir, out_api)

    print(f"[DONE] GitHub Pages bundle ready in -> {docs_dir}", flush=True)


if __name__ == "__main__":
    export_github_pages()
