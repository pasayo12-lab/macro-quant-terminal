"""
Exports the Quant Command Center + 40-Year Battle Arena + Static Chart/Watchlist JSONs
into docs/ for 24/7 zero-cost, never-sleeping GitHub Pages hosting!
Pre-bakes 26 popular US & Korean stocks/ETFs in parallel so web users can freely
add, remove, and chart them directly on GitHub Pages with zero server cost.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import OUTPUT_DIR, PROJECT_DIR
from build_quant_command_center import build_command_center
from command_center_server import analyze_single_ticker, get_chart_ohlcv

STATIC_TICKERS = [
    # Default 6 requested by user
    "SPY", "QQQ", "SOXX", "005930.KS", "000660.KS", "SCHD",
    # Popular Leverage / Big Tech / Dividend / Bond / KR Stocks
    "QLD", "TQQQ", "SOXL", "NVDA", "TSLA", "AAPL", "MSFT",
    "GOOGL", "AMZN", "META", "AVGO", "AMD", "PLTR",
    "JEPI", "JEPQ", "TLT", "GLD", "IBIT",
    "035420.KS", "005380.KS",
]


def _bake_one(tk: str):
    chart_data = None
    wl_data = None
    try:
        chart_data = get_chart_ohlcv(tk)
    except Exception as exc:
        print(f"  [WARN] Chart export skipped for {tk}: {exc}", flush=True)
    try:
        wl_data = analyze_single_ticker(tk)
    except Exception as exc:
        wl_data = {"ticker": tk, "error": f"수집 실패: {exc}"}
    return tk, chart_data, wl_data


def export_github_pages():
    docs_dir = PROJECT_DIR / "docs"
    api_dir = docs_dir / "static_api"
    api_dir.mkdir(parents=True, exist_ok=True)

    # 1. Ensure latest HTML is built
    build_command_center()

    # 2. Export static OHLCV charts + watchlist catalog in parallel
    print(f"[EXPORT] Baking {len(STATIC_TICKERS)} static charts & watchlist catalog in parallel...", flush=True)
    wl_map = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_bake_one, tk) for tk in STATIC_TICKERS]
        for f in as_completed(futs):
            tk, chart_data, wl_data = f.result()
            if chart_data and not chart_data.get("error"):
                (api_dir / f"ohlcv_{tk}.json").write_text(json.dumps(chart_data, ensure_ascii=False), encoding="utf-8")
            if wl_data:
                wl_map[tk] = wl_data

    wl_results = [wl_map[tk] for tk in STATIC_TICKERS if tk in wl_map]
    (api_dir / "watchlist.json").write_text(
        json.dumps({"catalog_count": len(wl_results), "results": wl_results}, ensure_ascii=False),
        encoding="utf-8",
    )

    # 3. Copy HTML pages to docs/ (index.html = quant_command_center.html)
    shutil.copy2(OUTPUT_DIR / "quant_command_center.html", docs_dir / "index.html")
    if (OUTPUT_DIR / "40yr_strategy_battle.html").exists():
        shutil.copy2(OUTPUT_DIR / "40yr_strategy_battle.html", docs_dir / "40yr_strategy_battle.html")

    # Also copy static_api into outputs/ so local static file preview works too
    out_api = OUTPUT_DIR / "static_api"
    if out_api.exists():
        shutil.rmtree(out_api)
    shutil.copytree(api_dir, out_api)

    print(f"[DONE] GitHub Pages bundle ready ({len(wl_results)} tickers) -> {docs_dir}", flush=True)


if __name__ == "__main__":
    export_github_pages()
