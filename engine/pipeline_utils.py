"""
Patch v3.8 — Shared Pipeline Resilience, Atomic I/O & Narrative Schema Utilities
- Atomic JSON / Parquet writes (temp file + os.replace) prevent partial/corrupt crash dumps.
- Guarded step runner isolates transient network/API errors without aborting master pipeline.
- Provides clean narrative_feed.json loader so future bee-collector + Google Workspace
  integration plugs in seamlessly.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from config import STATE_DIR

NARRATIVE_FEED_PATH = STATE_DIR / "narrative_feed.json"


def kst_now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M KST")


def load_json_safe(path: Path, default: Any = None) -> Any:
    if default is None:
        default = {}
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json_atomic(path: Path, payload: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return path


def write_parquet_atomic(path: Path, df: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp.parquet")
    df.to_parquet(tmp, index=True)
    os.replace(tmp, path)
    return path


def run_step_guarded(
    name: str,
    fn: Callable[[], Any],
    fallback: Any = None,
    health_log: list[dict[str, Any]] | None = None,
) -> Any:
    """Execute a pipeline step safely, recording status & duration without crashing the run."""
    t0 = time.perf_counter()
    try:
        res = fn()
        elapsed = round(time.perf_counter() - t0, 2)
        if health_log is not None:
            health_log.append({
                "step": name,
                "status": "OK",
                "elapsed_s": elapsed,
                "error": None,
            })
        return res
    except Exception as exc:
        elapsed = round(time.perf_counter() - t0, 2)
        err_msg = f"{type(exc).__name__}: {str(exc)[:220]}"
        print(f"[WARN] Step '{name}' failed in {elapsed}s -> {err_msg}", flush=True)
        if health_log is not None:
            health_log.append({
                "step": name,
                "status": "FALLBACK" if fallback is not None else "FAILED",
                "elapsed_s": elapsed,
                "error": err_msg,
            })
        return fallback


def load_narrative_feed() -> dict[str, Any]:
    """Safe loader for state/narrative_feed.json (future Workspace/bee-collector contract)."""
    default_feed = {
        "schema_version": "1.0",
        "status": "READY",
        "updated_at": None,
        "source": "workspace_noise_gate",
        "items": [],
    }
    data = load_json_safe(NARRATIVE_FEED_PATH, default=default_feed)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return default_feed
    return data
