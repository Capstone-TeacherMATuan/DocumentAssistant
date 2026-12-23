"""Benchmarking, resource-measurement, and evidence-saving utilities for Team A PoCs."""
from __future__ import annotations

import csv
import json
import os
import platform
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

import numpy as np
import psutil


def get_ram_mb() -> float:
    """Return current process RSS memory usage in MB."""
    process = psutil.Process(os.getpid())
    return round(process.memory_info().rss / (1024 * 1024), 2)


@contextmanager
def measure_time_and_ram() -> Iterator[dict[str, float]]:
    """Context manager measuring elapsed wall time (s) and RSS RAM delta (MB)."""
    ram_before = get_ram_mb()
    t0 = time.perf_counter()
    stats: dict[str, float] = {
        "elapsed_s": 0.0,
        "ram_before_mb": ram_before,
        "ram_after_mb": 0.0,
        "ram_delta_mb": 0.0,
    }
    try:
        yield stats
    finally:
        ram_after = get_ram_mb()
        stats["elapsed_s"] = round(time.perf_counter() - t0, 4)
        stats["ram_after_mb"] = ram_after
        stats["ram_delta_mb"] = round(ram_after - ram_before, 2)


def compute_percentiles(values: Iterable[float | None]) -> dict[str, float | int]:
    """Compute count, min, mean, p50, p95, and max for a sequence of numeric values."""
    arr = np.array([v for v in values if v is not None], dtype=float)
    if arr.size == 0:
        return {"count": 0, "min": 0.0, "mean": 0.0, "p50": 0.0, "p95": 0.0, "max": 0.0}
    return {
        "count": int(arr.size),
        "min": round(float(np.min(arr)), 4),
        "mean": round(float(np.mean(arr)), 4),
        "p50": round(float(np.percentile(arr, 50)), 4),
        "p95": round(float(np.percentile(arr, 95)), 4),
        "max": round(float(np.max(arr)), 4),
    }


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def record_env_info(output_dir: Path, model_id: str) -> dict[str, Any]:
    """Write machine/runtime metadata JSON for reproducible experiment evidence."""
    mem = psutil.virtual_memory()
    info: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "os": platform.platform(),
        "python_version": platform.python_version(),
        "cpu_count_logical": os.cpu_count(),
        "ram_total_gb": round(mem.total / (1024**3), 2),
        "model_id": model_id,
    }
    save_json(output_dir / "env_info.json", info)
    return info
