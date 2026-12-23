"""One-command reproducible benchmark runner for A01 (Ingestion, OCR & Multimodal QA).

Extracts text PDFs (PyMuPDF), DOCX files (python-docx), and scanned PDFs/images
(Tesseract local or Gemini Multimodal when configured with ``LLM_API_KEY``),
records latency/RAM/CER metrics, and writes evidence into
``experiments/A01/evidence/``.

Usage:
    python poc/team-a-ai/tests/run_a01.py
    python poc/team-a-ai/tests/run_a01.py --ocr-engine gemini --run-qa
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path
from typing import Any

TEAM_A_ROOT = Path(__file__).resolve().parents[1]
if str(TEAM_A_ROOT) not in sys.path:
    sys.path.insert(0, str(TEAM_A_ROOT))

from src.bench_utils import (
    compute_percentiles,
    measure_time_and_ram,
    record_env_info,
    save_csv,
    save_json,
)
from src.config import get_settings
from src.ingestion import (
    compute_cer_if_available,
    extract_docx,
    extract_scan_with_gemini,
    extract_scan_with_tesseract,
    extract_text_pdf,
    run_multimodal_qa,
)

DATA_DIR = TEAM_A_ROOT / "data" / "A01"
GT_DIR = DATA_DIR / "ground_truth"
EVIDENCE_DIR = TEAM_A_ROOT / "experiments" / "A01" / "evidence"
SAMPLES_DIR = EVIDENCE_DIR / "samples"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run A01 ingestion and OCR benchmark.")
    parser.add_argument(
        "--ocr-engine",
        choices=("tesseract", "gemini"),
        default="tesseract",
        help="OCR backend for scanned documents/images (default: tesseract).",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=200,
        help="DPI used when rendering scanned PDF pages (default: 200).",
    )
    parser.add_argument(
        "--lang",
        default="vie+eng",
        help="Tesseract language pack(s) (default: vie+eng).",
    )
    parser.add_argument(
        "--run-qa",
        action="store_true",
        help="Run multimodal QA if data/A01/multimodal_qa.json exists and LLM_API_KEY is set.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = get_settings()

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    errors_log = EVIDENCE_DIR / "errors.log"

    client = None
    if args.ocr_engine == "gemini" or args.run_qa:
        if settings.llm_api_key:
            from src.gemini_client import GeminiBenchClient

            client = GeminiBenchClient(settings)
        elif args.ocr_engine == "gemini":
            raise ValueError(
                "LLM_API_KEY is required when --ocr-engine gemini is selected. "
                "Set it in poc/team-a-ai/.env or use --ocr-engine tesseract."
            )
        else:
            print("WARNING: LLM_API_KEY not set; skipping multimodal QA.")

    model_label = settings.llm_model if args.ocr_engine == "gemini" else f"tesseract:{args.lang}"
    record_env_info(EVIDENCE_DIR, model_label)

    metrics_rows: list[dict[str, Any]] = []
    text_norm_latencies: list[float] = []  # normalized to 30 pages
    scan_norm_latencies: list[float] = []  # normalized to 20 pages
    cer_values: list[float] = []

    def log_error(msg: str) -> None:
        with errors_log.open("a", encoding="utf-8") as f:
            f.write(msg + "\n")

    # 1. Text PDFs
    text_dir = DATA_DIR / "text"
    for fp in sorted(text_dir.glob("*.pdf")) if text_dir.exists() else []:
        try:
            with measure_time_and_ram() as stats:
                data, num_pages = extract_text_pdf(fp)
            norm_30p = (stats["elapsed_s"] / max(num_pages, 1)) * 30
            text_norm_latencies.append(norm_30p)

            save_json(SAMPLES_DIR / f"{fp.stem}.json", data)
            metrics_rows.append(
                {
                    "doc_id": fp.name,
                    "type": "text_pdf",
                    "num_pages": num_pages,
                    "elapsed_s": stats["elapsed_s"],
                    "norm_latency_s": round(norm_30p, 4),
                    "ram_after_mb": stats["ram_after_mb"],
                    "ram_delta_mb": stats["ram_delta_mb"],
                    "cer_percent": "",
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cost_usd": 0.0,
                    "status": "OK",
                }
            )
        except Exception:
            log_error(f"[text_pdf] {fp.name}:\n{traceback.format_exc()}")
            metrics_rows.append({"doc_id": fp.name, "type": "text_pdf", "status": "ERROR"})

    # 2. DOCX
    docx_dir = DATA_DIR / "docx"
    for fp in sorted(docx_dir.glob("*.docx")) if docx_dir.exists() else []:
        try:
            with measure_time_and_ram() as stats:
                data, num_pages = extract_docx(fp)
            save_json(SAMPLES_DIR / f"{fp.stem}.json", data)
            metrics_rows.append(
                {
                    "doc_id": fp.name,
                    "type": "docx",
                    "num_pages": num_pages,
                    "elapsed_s": stats["elapsed_s"],
                    "norm_latency_s": stats["elapsed_s"],
                    "ram_after_mb": stats["ram_after_mb"],
                    "ram_delta_mb": stats["ram_delta_mb"],
                    "cer_percent": "",
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cost_usd": 0.0,
                    "status": "OK",
                }
            )
        except Exception:
            log_error(f"[docx] {fp.name}:\n{traceback.format_exc()}")
            metrics_rows.append({"doc_id": fp.name, "type": "docx", "status": "ERROR"})

    # 3. Scan PDFs & Images
    scan_dir = DATA_DIR / "scan"
    scan_files = (
        [
            p
            for p in sorted(scan_dir.glob("*"))
            if p.suffix.lower() in (".pdf", ".png", ".jpg", ".jpeg")
        ]
        if scan_dir.exists()
        else []
    )
    scan_type = f"scan_{args.ocr_engine}"
    for fp in scan_files:
        try:
            with measure_time_and_ram() as stats:
                if args.ocr_engine == "gemini":
                    assert client is not None
                    data, num_pages, in_tok, out_tok, cost = extract_scan_with_gemini(
                        fp, client=client, dpi=args.dpi
                    )
                else:
                    data, num_pages, in_tok, out_tok, cost = extract_scan_with_tesseract(
                        fp,
                        dpi=args.dpi,
                        lang=args.lang,
                        tesseract_cmd=settings.tesseract_cmd,
                    )
            norm_20p = (stats["elapsed_s"] / max(num_pages, 1)) * 20
            scan_norm_latencies.append(norm_20p)

            cer_pct = compute_cer_if_available(GT_DIR, fp, data["full_text"])
            if cer_pct is not None:
                cer_values.append(cer_pct)

            save_json(SAMPLES_DIR / f"{fp.stem}.json", data)
            metrics_rows.append(
                {
                    "doc_id": fp.name,
                    "type": scan_type,
                    "num_pages": num_pages,
                    "elapsed_s": stats["elapsed_s"],
                    "norm_latency_s": round(norm_20p, 4),
                    "ram_after_mb": stats["ram_after_mb"],
                    "ram_delta_mb": stats["ram_delta_mb"],
                    "cer_percent": "" if cer_pct is None else cer_pct,
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                    "cost_usd": cost,
                    "status": "OK",
                }
            )
        except Exception:
            log_error(f"[{scan_type}] {fp.name}:\n{traceback.format_exc()}")
            metrics_rows.append({"doc_id": fp.name, "type": scan_type, "status": "ERROR"})

    # 4. Multimodal QA (optional, requires LLM_API_KEY)
    if args.run_qa and client is not None:
        qa_results = run_multimodal_qa(DATA_DIR, client)
        save_json(EVIDENCE_DIR / "a01_multimodal_qa.json", qa_results)

    # 5. Save CSV & Summary
    save_csv(EVIDENCE_DIR / "a01_metrics.csv", metrics_rows)
    summary: dict[str, Any] = {
        "ocr_engine": args.ocr_engine,
        "text_pdf_latency_per_30_pages_s": compute_percentiles(text_norm_latencies),
        "scan_latency_per_20_pages_s": compute_percentiles(scan_norm_latencies),
        "scan_cer_percent": compute_percentiles(cer_values),
        "targets": {
            "text_p95_per_30p_le_s": 60,
            "scan_p95_per_20p_le_s": 180,
            "cer_le_percent": 5.0,
        },
        "total_docs_processed": len(metrics_rows),
        "total_errors": sum(1 for r in metrics_rows if r.get("status") == "ERROR"),
        "total_cost_usd": round(sum(float(r.get("cost_usd", 0) or 0) for r in metrics_rows), 6),
    }
    save_json(EVIDENCE_DIR / "a01_summary.json", summary)
    print("A01 completed. Summary:")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
