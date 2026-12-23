"""One-command reproducible benchmark runner for A06 (Similarity & Duplicate Detection).

Runs:
1. File / library duplicate detection tests (FR2-D02-11: SHA-256, DOI, fuzzy metadata).
2. 100-pair paragraph benchmark (exact / paraphrase / none) with threshold sweep,
   confusion matrix, Precision (SLO-36 >= 90%), and Recall (SLO-37 >= 85%).
3. 30-draft (~5,000 words each) similarity check against PostgreSQL pgvector HNSW
   (when reachable) or local in-memory fallback, measuring p50/p95 (SLO-23 <= 60s).
4. Negative ACL leak check verifying tenant-b private docs are never matched.

Usage:
    python poc/team-a-ai/tests/run_a06.py
    python poc/team-a-ai/tests/run_a06.py --mode local --drafts 30 --draft-words 5000
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

TEAM_A_ROOT = Path(__file__).resolve().parents[1]
if str(TEAM_A_ROOT) not in sys.path:
    sys.path.insert(0, str(TEAM_A_ROOT))

from src.config import get_settings
from src.search import AccessContext
from src.similarity import (
    SIMILARITY_DISCLAIMER,
    SimilarityConfig,
    check_draft_similarity,
    classify_pair,
    compute_confusion_matrix,
    detect_file_duplicates,
    search_candidates_pgvector,
    split_into_windows,
)
from tests.a06_dataset import (
    build_a06_corpus,
    build_a06_drafts,
    build_a06_pairs,
    build_file_dedup_fixtures,
)

EVIDENCE_DIR = TEAM_A_ROOT / "experiments" / "A06" / "evidence"


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    return round(float(np.percentile(np.asarray(values, dtype=np.float64), p)), 4)


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _save_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _save_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _try_connect_db(settings: Any) -> Any | None:
    try:
        from src.db import connect

        conn = connect(settings)
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM chunks;")
            row = cur.fetchone()
        conn.rollback()
        if row and int(row["cnt"]) > 0:
            return conn
        conn.close()
        return None
    except Exception:
        return None


def _encode_texts(embedder: Any, texts: list[str]) -> np.ndarray:
    return embedder.encode_passages(texts, batch_size=64, show_progress=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run A06 similarity & duplicate benchmark.")
    parser.add_argument(
        "--mode",
        choices=("auto", "db", "local"),
        default="auto",
        help="Search backend mode: auto (prefer pgvector DB if populated), db, or local.",
    )
    parser.add_argument("--drafts", type=int, default=30, help="Number of drafts to benchmark.")
    parser.add_argument("--draft-words", type=int, default=5000, help="Words per draft.")
    parser.add_argument(
        "--local-corpus-size",
        type=int,
        default=200,
        help="Synthetic corpus size when running in local fallback mode.",
    )
    parser.add_argument(
        "--semantic-threshold",
        type=float,
        default=0.86,
        help="Initial semantic cosine similarity threshold.",
    )
    parser.add_argument(
        "--verbatim-threshold",
        type=float,
        default=0.45,
        help="Initial verbatim shingle containment threshold.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = get_settings()
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    from src.embedder import LocalEmbedder

    embedder = LocalEmbedder(settings.embedding_model)
    cfg = SimilarityConfig(
        verbatim_containment_threshold=args.verbatim_threshold,
        semantic_threshold=args.semantic_threshold,
    )

    # 1. File / library duplicate detection (FR2-D02-11)
    existing_records, dedup_candidates = build_file_dedup_fixtures()
    dedup_results: list[dict[str, Any]] = []
    dedup_passed = 0
    for item in dedup_candidates:
        res = detect_file_duplicates(item["record"], existing_records, config=cfg)
        actual_reason = res["matches"][0]["reason"] if res["matches"] else ""
        ok = (
            res["is_duplicate"] == item["expected_duplicate"]
            and actual_reason == item["expected_reason"]
        )
        if ok:
            dedup_passed += 1
        dedup_results.append(
            {
                "case": item["case"],
                "expected_duplicate": item["expected_duplicate"],
                "expected_reason": item["expected_reason"],
                "actual_duplicate": res["is_duplicate"],
                "actual_reason": actual_reason,
                "pass": ok,
                "matches": res["matches"],
            }
        )
    _save_json(EVIDENCE_DIR / "a06_file_dedup_results.json", dedup_results)

    # 2. 100-pair evaluation & threshold sweep (SLO-36, SLO-37)
    pairs = build_a06_pairs()
    _save_jsonl(EVIDENCE_DIR / "a06_pairs_labels.jsonl", pairs)

    vecs_a = _encode_texts(embedder, [p["text_a"] for p in pairs])
    vecs_b = _encode_texts(embedder, [p["text_b"] for p in pairs])

    pair_rows: list[dict[str, Any]] = []
    y_true = [bool(p["is_duplicate"]) for p in pairs]
    y_pred: list[bool] = []
    for idx, p in enumerate(pairs):
        scored = classify_pair(
            p["text_a"], p["text_b"], config=cfg, vec_a=vecs_a[idx], vec_b=vecs_b[idx]
        )
        y_pred.append(scored["predicted_is_duplicate"])
        pair_rows.append(
            {
                "pair_id": p["pair_id"],
                "language": p["language"],
                "gold_label": p["label"],
                "gold_is_duplicate": p["is_duplicate"],
                "predicted_type": scored["predicted_type"],
                "predicted_is_duplicate": scored["predicted_is_duplicate"],
                "containment_score": scored["containment_score"],
                "jaccard_score": scored["jaccard_score"],
                "semantic_score": scored["semantic_score"],
                "correct": scored["predicted_is_duplicate"] == p["is_duplicate"],
            }
        )
    _save_csv(EVIDENCE_DIR / "a06_pairs_results.csv", pair_rows)
    cm = compute_confusion_matrix(y_true, y_pred)

    sweep_rows: list[dict[str, Any]] = []
    for sem_th in (0.78, 0.80, 0.82, 0.84, 0.86, 0.88, 0.90, 0.92):
        sw_cfg = SimilarityConfig(
            verbatim_containment_threshold=cfg.verbatim_containment_threshold,
            semantic_threshold=sem_th,
        )
        preds = [
            classify_pair(
                pairs[i]["text_a"],
                pairs[i]["text_b"],
                config=sw_cfg,
                vec_a=vecs_a[i],
                vec_b=vecs_b[i],
            )["predicted_is_duplicate"]
            for i in range(len(pairs))
        ]
        m = compute_confusion_matrix(y_true, preds)
        sweep_rows.append({"semantic_threshold": sem_th, **m})
    _save_csv(EVIDENCE_DIR / "a06_threshold_sweep.csv", sweep_rows)
    _save_json(
        EVIDENCE_DIR / "a06_confusion_matrix.json",
        {"config": cfg.to_dict(), "confusion_matrix": cm},
    )

    # 3. Draft benchmark (30 drafts × 5,000 words) & negative ACL check
    conn = None
    if args.mode in ("auto", "db"):
        conn = _try_connect_db(settings)
        if args.mode == "db" and conn is None:
            raise RuntimeError("PostgreSQL pgvector DB is unavailable or empty.")

    acl_alice = AccessContext(tenant_id="tenant-a", user_id="user-alice", is_admin=False)
    if conn is not None:
        backend_name = "pgvector_hnsw"
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM chunks WHERE revoked_at IS NULL;")
            corpus_size = int(cur.fetchone()["cnt"])
            cur.execute(
                """
                SELECT chunk_id, doc_id, page, offset_start, offset_end, content, tenant_id
                FROM chunks
                WHERE tenant_id = 'tenant-a' AND revoked_at IS NULL
                LIMIT 30;
                """
            )
            corpus_samples = list(cur.fetchall())
        conn.rollback()

        def candidate_fn(_win_id: int, q_vec: np.ndarray, top_k: int) -> list[dict[str, Any]]:
            return search_candidates_pgvector(conn, q_vec, acl=acl_alice, top_k=top_k)

    else:
        backend_name = "local_in_memory"
        corpus_docs = build_a06_corpus(corpus_size=args.local_corpus_size)
        corpus_size = len(corpus_docs)
        corpus_samples = corpus_docs[:30]
        corpus_vecs = _encode_texts(embedder, [d["content"] for d in corpus_docs])

        authorized_indices = [
            i
            for i, d in enumerate(corpus_docs)
            if d["tenant_id"] == acl_alice.tenant_id
            and d["revoked_at"] is None
            and (
                d["visibility"] == "tenant"
                or d["owner_id"] == acl_alice.user_id
                or acl_alice.user_id in d["shared_with"]
            )
        ]
        auth_vecs = corpus_vecs[authorized_indices]
        auth_docs = [corpus_docs[i] for i in authorized_indices]

        def candidate_fn(_win_id: int, q_vec: np.ndarray, top_k: int) -> list[dict[str, Any]]:
            sims = auth_vecs @ q_vec
            order = np.argsort(sims)[::-1][:top_k]
            return [{**auth_docs[int(j)], "semantic_score": float(sims[int(j)])} for j in order]

    drafts = build_a06_drafts(
        corpus_samples=corpus_samples,
        num_drafts=args.drafts,
        target_words=args.draft_words,
    )

    draft_rows: list[dict[str, Any]] = []
    latencies_s: list[float] = []
    sample_report: dict[str, Any] | None = None
    acl_leaks = 0

    for d in drafts:
        t0 = time.perf_counter()
        windows = split_into_windows(
            d["text"],
            window_words=cfg.window_words,
            stride_words=cfg.window_stride_words,
        )
        win_vecs = _encode_texts(embedder, [w["text"] for w in windows])
        report = check_draft_similarity(
            draft_id=d["draft_id"],
            draft_text=d["text"],
            window_vectors=win_vecs,
            candidate_fn=candidate_fn,
            config=cfg,
            corpus_size=corpus_size,
            backend_name=backend_name,
        )
        elapsed_s = round(time.perf_counter() - t0, 4)
        latencies_s.append(elapsed_s)

        for seg in report["matched_segments"]:
            if "tenant-b" in seg["source_doc_id"] or "secret" in seg["source_doc_id"]:
                acl_leaks += 1

        if sample_report is None:
            sample_report = report

        draft_rows.append(
            {
                "draft_id": d["draft_id"],
                "language": d["language"],
                "word_count": report["total_words"],
                "elapsed_s": elapsed_s,
                "overall_similarity_percent": report["overall_similarity_percent"],
                "verbatim_similarity_percent": report["verbatim_similarity_percent"],
                "semantic_candidate_percent": report["semantic_candidate_percent"],
                "matched_segment_count": len(report["matched_segments"]),
                "top_source_doc_id": (
                    report["source_breakdown"][0]["source_doc_id"]
                    if report["source_breakdown"]
                    else ""
                ),
            }
        )

    if conn is not None:
        conn.close()

    _save_csv(EVIDENCE_DIR / "a06_draft_benchmark.csv", draft_rows)
    if sample_report is not None:
        _save_json(EVIDENCE_DIR / "a06_sample_report.json", sample_report)

    env_info = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "os": platform.platform(),
        "python_version": platform.python_version(),
        "cpu_count_logical": os.cpu_count(),
        "embedding_model": settings.embedding_model,
        "embedding_dim": embedder.dim,
        "backend": backend_name,
        "corpus_size": corpus_size,
        "api_cost_usd": 0.0,
    }
    _save_json(EVIDENCE_DIR / "a06_environment.json", env_info)

    summary = {
        "experiment": "A06",
        "backend": backend_name,
        "corpus_size": corpus_size,
        "disclaimer": SIMILARITY_DISCLAIMER,
        "config": cfg.to_dict(),
        "file_dedup_passed": f"{dedup_passed}/{len(dedup_candidates)}",
        "pairs_metrics": cm,
        "draft_latency_s": {
            "count": len(latencies_s),
            "p50": _percentile(latencies_s, 50),
            "p95": _percentile(latencies_s, 95),
            "max": round(max(latencies_s), 4) if latencies_s else 0.0,
        },
        "acl_negative_leaks": acl_leaks,
        "targets": {
            "slo_36_precision_ge": 0.90,
            "slo_37_recall_ge": 0.85,
            "slo_23_p95_le_s": 60.0,
            "acl_leaks_eq": 0,
        },
        "status": {
            "slo_36_precision_pass": cm["precision"] >= 0.90,
            "slo_37_recall_pass": cm["recall"] >= 0.85,
            "slo_23_latency_pass": (_percentile(latencies_s, 95) <= 60.0),
            "acl_zero_leak_pass": acl_leaks == 0,
        },
        "api_cost_usd": 0.0,
    }
    _save_json(EVIDENCE_DIR / "a06_summary.json", summary)
    print("A06 completed. Summary:")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
