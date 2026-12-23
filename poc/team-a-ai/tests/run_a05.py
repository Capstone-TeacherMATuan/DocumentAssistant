"""One-command reproducible evaluation runner for A05 (Summary & Literature Matrix).

Runs:
1. 10 literature matrix sets (5 docs × 5 fields = 250 gold cells) with structured
   per-document summary comparison and verified citation checking.
2. 1 oversized multi-chapter document summarized via hierarchical map-reduce,
   preserving intermediate per-section evidence links.
3. Exports CSV/JSON matrices (FR2-D06-07), scoring metrics (SLO-34 >= 90%),
   latency percentiles (SLO-19 <= 30s/30p, SLO-22 <= 120s/5x5), and token/cost logs.

Usage:
    python poc/team-a-ai/tests/run_a05.py
    python poc/team-a-ai/tests/run_a05.py --mode live_llm
    python poc/team-a-ai/tests/run_a05.py --mode extractive_baseline
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

TEAM_A_ROOT = Path(__file__).resolve().parents[1]
if str(TEAM_A_ROOT) not in sys.path:
    sys.path.insert(0, str(TEAM_A_ROOT))

from src.config import get_settings
from src.summarizer import (
    build_literature_matrix,
    export_matrix_csv,
    score_matrix_against_gold,
    summarize_long_document_map_reduce,
)
from tests.a05_dataset import build_a05_long_document, build_a05_matrix_sets

EVIDENCE_DIR = TEAM_A_ROOT / "experiments" / "A05" / "evidence"
MATRIX_OUT_DIR = EVIDENCE_DIR / "a05_matrix_outputs"
SUMMARY_OUT_DIR = EVIDENCE_DIR / "a05_summary_outputs"


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    return round(float(np.percentile(np.asarray(values, dtype=np.float64), p)), 4)


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _save_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run A05 structured summary & literature matrix PoC.")
    parser.add_argument(
        "--mode",
        choices=("auto", "live_llm", "extractive_baseline"),
        default="auto",
        help="Execution mode (auto uses live_llm if LLM_API_KEY is set, else extractive_baseline).",
    )
    parser.add_argument("--sets", type=int, default=10, help="Number of 5x5 matrix sets.")
    parser.add_argument("--docs-per-set", type=int, default=5, help="Documents per matrix set.")
    parser.add_argument(
        "--max-chunk-chars",
        type=int,
        default=16000,
        help="Max characters per map chunk for long-document map-reduce.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = get_settings()
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    MATRIX_OUT_DIR.mkdir(parents=True, exist_ok=True)
    SUMMARY_OUT_DIR.mkdir(parents=True, exist_ok=True)

    if args.mode == "auto":
        mode = "live_llm" if settings.llm_api_key else "extractive_local_baseline"
    elif args.mode == "live_llm":
        if not settings.llm_api_key:
            raise ValueError("LLM_API_KEY is required for --mode live_llm.")
        mode = "live_llm"
    else:
        mode = "extractive_local_baseline"

    sets, gold_by_doc = build_a05_matrix_sets(num_sets=args.sets, docs_per_set=args.docs_per_set)
    _save_json(EVIDENCE_DIR / "a05_gold_labels.json", gold_by_doc)

    metrics_rows: list[dict[str, Any]] = []
    matrix_latencies_s: list[float] = []
    norm_30p_summary_latencies_s: list[float] = []
    total_cells = 0
    correct_cells = 0
    verified_cells = 0
    total_in_tok = 0
    total_out_tok = 0
    total_cost_usd = 0.0

    # 1. Run 10 literature matrix sets (each 5 docs × 5 fields)
    for idx, s in enumerate(sets):
        set_id = s["set_id"]
        matrix = build_literature_matrix(set_id, s["docs"], settings=settings, mode=mode)
        score = score_matrix_against_gold(matrix, gold_by_doc)

        matrix_latencies_s.append(matrix["elapsed_s"])
        total_pages_in_set = sum(len(d["pages"]) for d in s["docs"])
        avg_doc_30p = (matrix["elapsed_s"] / max(total_pages_in_set, 1)) * 30.0
        norm_30p_summary_latencies_s.append(avg_doc_30p)

        total_cells += score["total_cells"]
        correct_cells += score["correct_cells"]
        verified_cells += int(round(score["verified_citation_or_missing_rate"] * score["total_cells"]))
        total_in_tok += matrix["total_input_tokens"]
        total_out_tok += matrix["total_output_tokens"]
        total_cost_usd += matrix["total_estimated_cost_usd"]

        _save_json(MATRIX_OUT_DIR / f"{set_id}.json", matrix)
        export_matrix_csv(matrix, MATRIX_OUT_DIR / f"{set_id}.csv")
        if idx == 0:
            _save_json(SUMMARY_OUT_DIR / "sample_structured_summary_set01.json", matrix["rows"][0])

        metrics_rows.append(
            {
                "set_id": set_id,
                "mode": mode,
                "num_docs": matrix["num_docs"],
                "total_pages": total_pages_in_set,
                "elapsed_s": matrix["elapsed_s"],
                "norm_30p_s": round(avg_doc_30p, 4),
                "total_cells": score["total_cells"],
                "correct_cells": score["correct_cells"],
                "field_accuracy": score["field_accuracy"],
                "verified_cit_rate": score["verified_citation_or_missing_rate"],
                "input_tokens": matrix["total_input_tokens"],
                "output_tokens": matrix["total_output_tokens"],
                "cost_usd": matrix["total_estimated_cost_usd"],
            }
        )

    _save_csv(EVIDENCE_DIR / "a05_metrics.csv", metrics_rows)

    # 2. Long-document hierarchical map-reduce test
    long_doc = build_a05_long_document()
    long_res = summarize_long_document_map_reduce(
        long_doc,
        settings=settings,
        mode=mode,
        max_chunk_chars=args.max_chunk_chars,
    )
    _save_json(EVIDENCE_DIR / "a05_long_doc_mapreduce.json", long_res)

    overall_accuracy = round(correct_cells / total_cells, 4) if total_cells else 0.0
    overall_verified_rate = round(verified_cells / total_cells, 4) if total_cells else 0.0
    is_live = mode == "live_llm"

    scoring = {
        "mode": mode,
        "total_matrix_sets": len(sets),
        "total_cells": total_cells,
        "correct_cells": correct_cells,
        "field_accuracy": overall_accuracy,
        "verified_citation_or_missing_rate": overall_verified_rate,
        "long_doc_map_reduce": {
            "doc_id": long_res["doc_id"],
            "total_chars": long_res["total_chars"],
            "num_parts": long_res["num_parts"],
            "section_evidence_count": long_res["section_evidence_count"],
            "elapsed_s": long_res["elapsed_s"],
        },
    }
    _save_json(EVIDENCE_DIR / "a05_scoring.json", scoring)

    env_info = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "os": platform.platform(),
        "python_version": platform.python_version(),
        "cpu_count_logical": os.cpu_count(),
        "mode": mode,
        "llm_provider": settings.llm_provider if is_live else "none (extractive_local_baseline)",
        "llm_model": settings.llm_model if is_live else "none",
    }
    _save_json(EVIDENCE_DIR / "a05_environment.json", env_info)

    summary = {
        "experiment": "A05",
        "mode": mode,
        "depth_note": "Literature matrix bắt buộc theo GV-MSG/CTX-06; độ sâu cuối chờ GVHD xác nhận.",
        "field_accuracy": overall_accuracy,
        "verified_citation_or_missing_rate": overall_verified_rate,
        "summary_norm_30p_p95_s": _percentile(norm_30p_summary_latencies_s, 95),
        "matrix_5x5_p95_s": _percentile(matrix_latencies_s, 95),
        "live_llm_latency_verified": is_live,
        "total_input_tokens_est_or_actual": total_in_tok + long_res["total_input_tokens"],
        "total_output_tokens_est_or_actual": total_out_tok + long_res["total_output_tokens"],
        "actual_cost_usd": round(total_cost_usd + long_res["total_estimated_cost_usd"], 6) if is_live else 0.0,
        "targets": {
            "slo_19_summary_p95_per_30p_le_s": 30.0,
            "slo_22_matrix_p95_le_s": 120.0,
            "slo_34_field_accuracy_ge": 0.90,
        },
        "status": {
            "slo_34_accuracy_pass": overall_accuracy >= 0.90,
            "slo_19_latency_status": (
                "PASS" if _percentile(norm_30p_summary_latencies_s, 95) <= 30.0 else "FAIL"
            )
            if is_live
            else "NOT VERIFIED (no LLM_API_KEY)",
            "slo_22_latency_status": (
                "PASS" if _percentile(matrix_latencies_s, 95) <= 120.0 else "FAIL"
            )
            if is_live
            else "NOT VERIFIED (no LLM_API_KEY)",
        },
    }
    _save_json(EVIDENCE_DIR / "a05_summary.json", summary)
    print("A05 completed. Summary:")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
