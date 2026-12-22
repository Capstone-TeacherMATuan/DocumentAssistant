"""One-command reproducible benchmark runner for A04:
Full-text (tsvector), Vector (pgvector HNSW), Hybrid (RRF), and Recommendation.

Usage (from repo root or poc/team-a-ai):
    python poc/team-a-ai/tests/run_a04.py --corpus-size 20000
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
from typing import Any, Callable

import numpy as np

TEAM_A_ROOT = Path(__file__).resolve().parents[1]
if str(TEAM_A_ROOT) not in sys.path:
    sys.path.insert(0, str(TEAM_A_ROOT))

from src.config import get_settings
from src.db import connect, init_schema, insert_chunks, insert_documents, truncate_all
from src.embedder import LocalEmbedder
from src.search import recommend_similar, search_fulltext, search_hybrid, search_vector
from tests.a04_dataset import generate_a04_dataset

EVIDENCE_DIR = TEAM_A_ROOT / "experiments" / "A04" / "evidence"
CACHE_DIR = TEAM_A_ROOT / "data" / "cache"


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    return float(np.percentile(np.asarray(values, dtype=np.float64), p))


def _metrics_for_query(retrieved_doc_ids: list[str], relevant: set[str], k: int = 10) -> tuple[float, float]:
    top = retrieved_doc_ids[:k]
    hits = len(set(top) & relevant)
    recall = hits / len(relevant) if relevant else 0.0
    rr = 0.0
    for rank, doc_id in enumerate(top, start=1):
        if doc_id in relevant:
            rr = 1.0 / rank
            break
    return recall, rr


def _dedupe_docs(rows: list[dict[str, Any]]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for r in rows:
        did = r["doc_id"]
        if did not in seen:
            seen.add(did)
            out.append(did)
    return out


def _get_or_build_embeddings(
    embedder: LocalEmbedder,
    chunks: list[dict[str, Any]],
    corpus_size: int,
    seed: int,
    batch_size: int,
) -> tuple[np.ndarray, float, bool]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    safe_model = embedder.model_name.replace("/", "__")
    cache_path = CACHE_DIR / f"a04_{safe_model}_n{corpus_size}_s{seed}.npy"
    if cache_path.exists():
        t0 = time.perf_counter()
        vecs = np.load(cache_path)
        if vecs.shape[0] == len(chunks):
            return vecs, round(time.perf_counter() - t0, 3), True

    t0 = time.perf_counter()
    texts = [c["content"] for c in chunks]
    vecs = embedder.encode_passages(texts, batch_size=batch_size, show_progress=True)
    elapsed = round(time.perf_counter() - t0, 3)
    np.save(cache_path, vecs)
    return vecs, elapsed, False


def _run_phase(
    name: str,
    queries: list[dict[str, Any]],
    query_vecs: dict[str, np.ndarray],
    fn: Callable[[dict[str, Any], np.ndarray], list[dict[str, Any]]],
    phase: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    recalls: list[float] = []
    mrrs: list[float] = []
    latencies_ms: list[float] = []
    rows_out: list[dict[str, Any]] = []

    for q in queries:
        qv = query_vecs[q["query_id"]]
        t0 = time.perf_counter()
        res = fn(q, qv)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        doc_ids = _dedupe_docs(res)
        rel = set(q["relevant_doc_ids"])
        rec, rr = _metrics_for_query(doc_ids, rel, k=10)
        recalls.append(rec)
        mrrs.append(rr)
        latencies_ms.append(elapsed_ms)
        rows_out.append({
            "phase": phase,
            "method": name,
            "query_id": q["query_id"],
            "lang": q["lang"],
            "query_type": q["type"],
            "recall_at_10": round(rec, 4),
            "rr": round(rr, 4),
            "latency_ms": round(elapsed_ms, 2),
            "top_doc_ids": "|".join(doc_ids[:5]),
            "relevant_doc_ids": "|".join(q["relevant_doc_ids"]),
        })

    summary = {
        "phase": phase,
        "method": name,
        "queries": len(queries),
        "recall_at_10_mean": round(float(np.mean(recalls)), 4),
        "mrr_mean": round(float(np.mean(mrrs)), 4),
        "latency_p50_ms": round(_percentile(latencies_ms, 50), 2),
        "latency_p95_ms": round(_percentile(latencies_ms, 95), 2),
        "latency_max_ms": round(max(latencies_ms), 2),
    }
    return summary, rows_out


def main() -> None:
    parser = argparse.ArgumentParser(description="Run A04 Hybrid Search & Recommendation PoC benchmark")
    parser.add_argument("--corpus-size", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--skip-ingest", action="store_true", help="Reuse already ingested PostgreSQL corpus")
    parser.add_argument("--rebuild-hnsw", action="store_true", help="Drop & rebuild HNSW index (m=32, ef_construction=128)")
    parser.add_argument("--ef-search", type=int, default=200)
    args = parser.parse_args()

    cfg = get_settings()
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    run_ts = datetime.now(timezone.utc).isoformat()

    print(f"[A04] Generating dataset (corpus_size={args.corpus_size}, seed={args.seed})...")
    ds = generate_a04_dataset(corpus_size=args.corpus_size, seed=args.seed)

    print(f"[A04] Loading local embedding model: {cfg.embedding_model} ...")
    embedder = LocalEmbedder(cfg.embedding_model)
    print(f"[A04] Model loaded in {embedder.load_time_s}s (dim={embedder.dim})")

    encode_time_s = 0.0
    cache_hit = False
    ingest_time_s = 0.0

    print("[A04] Initializing PostgreSQL schema...")
    init_schema(cfg)

    with connect(cfg) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT version() AS pg_version;")
            pg_version = cur.fetchone()["pg_version"]
            cur.execute("SELECT COUNT(*) AS n FROM chunks;")
            existing_chunks = int(cur.fetchone()["n"])

        if not args.skip_ingest or existing_chunks != len(ds.chunks):
            vecs, encode_time_s, cache_hit = _get_or_build_embeddings(
                embedder, ds.chunks, args.corpus_size, args.seed, args.batch_size
            )
            print(f"[A04] Embeddings ready ({vecs.shape}, {encode_time_s}s, cache_hit={cache_hit})")
            for chunk, vec in zip(ds.chunks, vecs):
                chunk["embedding"] = vec

            t_ing = time.perf_counter()
            truncate_all(conn)
            insert_documents(conn, ds.documents)
            insert_chunks(conn, ds.chunks, batch_size=500)
            with conn.cursor() as cur:
                cur.execute("ANALYZE documents; ANALYZE chunks;")
            conn.commit()
            ingest_time_s = round(time.perf_counter() - t_ing, 3)
            print(f"[A04] Ingested {len(ds.documents)} docs / {len(ds.chunks)} chunks in {ingest_time_s}s")
        else:
            print(f"[A04] Reusing {existing_chunks} existing chunks in PostgreSQL (--skip-ingest).")

        if args.rebuild_hnsw:
            t_idx = time.perf_counter()
            print("[A04] Rebuilding HNSW index (m=32, ef_construction=128)...")
            with conn.cursor() as cur:
                cur.execute("DROP INDEX IF EXISTS idx_chunks_embedding_hnsw;")
                cur.execute(
                    "CREATE INDEX idx_chunks_embedding_hnsw ON chunks "
                    "USING hnsw (embedding vector_cosine_ops) WITH (m = 32, ef_construction = 128);"
                )
                cur.execute("ANALYZE chunks;")
            conn.commit()
            print(f"[A04] HNSW index rebuilt in {round(time.perf_counter() - t_idx, 2)}s")

    # Encode queries once (also measure per-query encoding latency separately)
    query_vecs: dict[str, np.ndarray] = {}
    q_enc_latencies: list[float] = []
    for q in ds.queries:
        t0 = time.perf_counter()
        query_vecs[q["query_id"]] = embedder.encode_query(q["text"])
        q_enc_latencies.append((time.perf_counter() - t0) * 1000.0)

    # Save dataset manifest & queries
    manifest = {
        "run_timestamp_utc": run_ts,
        "corpus_size": len(ds.documents),
        "chunks": len(ds.chunks),
        "curated_gold_docs": sum(1 for d in ds.documents if d["source_type"] == "curated_academic"),
        "synthetic_bg_docs": sum(1 for d in ds.documents if d["source_type"] == "synthetic"),
        "languages": {
            "vi": sum(1 for d in ds.documents if d["language"] == "vi"),
            "en": sum(1 for d in ds.documents if d["language"] == "en"),
        },
        "queries_total": len(ds.queries),
        "queries_vi": sum(1 for q in ds.queries if q["lang"] == "vi"),
        "queries_en": sum(1 for q in ds.queries if q["lang"] == "en"),
        "recommendation_seeds": len(ds.seed_docs),
        "seed": args.seed,
    }
    (EVIDENCE_DIR / "dataset_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    (EVIDENCE_DIR / "queries_a04.jsonl").write_text(
        "\n".join(json.dumps(q, ensure_ascii=False) for q in ds.queries) + "\n", encoding="utf-8"
    )

    # Execute Cold pass (fresh connection per method) and Warm pass (reused connection)
    summaries: list[dict[str, Any]] = []
    all_rows: list[dict[str, Any]] = []

    methods = [
        ("fulltext", lambda conn, q, qv: search_fulltext(conn, q["text"], top_k=10)),
        ("vector_hnsw", lambda conn, q, qv: search_vector(conn, qv, top_k=10, ef_search=args.ef_search, exact_scan=False)),
        ("vector_exact", lambda conn, q, qv: search_vector(conn, qv, top_k=10, exact_scan=True)),
        ("hybrid_rrf", lambda conn, q, qv: search_hybrid(conn, q["text"], qv, top_k=10, candidate_k=80, ef_search=args.ef_search)),
    ]

    for phase in ("cold", "warm"):
        print(f"[A04] Running {phase} benchmark pass...")
        for mname, mfn in methods:
            with connect(cfg) as conn:
                if phase == "warm":
                    # Warm up DB buffer / index pages once
                    _ = mfn(conn, ds.queries[0], query_vecs[ds.queries[0]["query_id"]])
                    conn.rollback()

                def _call(q: dict[str, Any], qv: np.ndarray) -> list[dict[str, Any]]:
                    res = mfn(conn, q, qv)
                    conn.rollback()
                    return res

                summary, rows = _run_phase(mname, ds.queries, query_vecs, _call, phase=phase)
                # Threshold check per S002-02 PoC
                lat_limit_ms = 1000.0 if mname == "fulltext" else 2000.0
                summary["slo_recall_pass"] = summary["recall_at_10_mean"] >= 0.90
                summary["slo_mrr_pass"] = summary["mrr_mean"] >= 0.80
                summary["slo_latency_p95_pass"] = summary["latency_p95_ms"] <= lat_limit_ms
                summary["slo_latency_limit_ms"] = lat_limit_ms
                summaries.append(summary)
                all_rows.extend(rows)
                print(
                    f"  - {phase:4s} | {mname:10s} | Recall@10={summary['recall_at_10_mean']:.4f} "
                    f"| MRR={summary['mrr_mean']:.4f} | p50={summary['latency_p50_ms']:.2f}ms "
                    f"| p95={summary['latency_p95_ms']:.2f}ms"
                )

    # Recommendation benchmark (warm connection over 20 seeds)
    rec_rows: list[dict[str, Any]] = []
    rec_latencies: list[float] = []
    rec_recalls: list[float] = []
    rec_p4: list[float] = []
    with connect(cfg) as conn:
        for s in ds.seed_docs:
            t0 = time.perf_counter()
            res = recommend_similar(conn, s["doc_id"], top_k=10)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            conn.rollback()
            top_ids = _dedupe_docs(res)
            rel = set(s["relevant_doc_ids"])
            rec, rr = _metrics_for_query(top_ids, rel, k=10)
            p_at_4 = len(set(top_ids[:4]) & rel) / 4.0
            rec_latencies.append(elapsed_ms)
            rec_recalls.append(rec)
            rec_p4.append(p_at_4)
            rec_rows.append({
                "seed_doc_id": s["doc_id"],
                "topic": s["topic"],
                "recall_at_10": round(rec, 4),
                "precision_at_4": round(p_at_4, 4),
                "rr": round(rr, 4),
                "latency_ms": round(elapsed_ms, 2),
                "top_recommended_ids": "|".join(top_ids[:5]),
            })

    rec_summary = {
        "seeds": len(ds.seed_docs),
        "recall_at_10_mean": round(float(np.mean(rec_recalls)), 4),
        "precision_at_4_mean": round(float(np.mean(rec_p4)), 4),
        "latency_p50_ms": round(_percentile(rec_latencies, 50), 2),
        "latency_p95_ms": round(_percentile(rec_latencies, 95), 2),
        "slo_latency_limit_ms": 2000.0,
        "slo_latency_p95_pass": _percentile(rec_latencies, 95) <= 2000.0,
    }
    print(
        f"[A04] recommendation | Recall@10={rec_summary['recall_at_10_mean']:.4f} "
        f"| P@4={rec_summary['precision_at_4_mean']:.4f} "
        f"| p50={rec_summary['latency_p50_ms']:.2f}ms | p95={rec_summary['latency_p95_ms']:.2f}ms"
    )

    # Write CSV artifacts
    def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    _write_csv(EVIDENCE_DIR / "a04_summary.csv", summaries)
    _write_csv(EVIDENCE_DIR / "a04_per_query.csv", all_rows)
    _write_csv(EVIDENCE_DIR / "a04_recommendation.csv", rec_rows)

    env_info = {
        "run_timestamp_utc": run_ts,
        "command": " ".join(sys.argv),
        "os": platform.platform(),
        "python": sys.version,
        "postgres_version": pg_version,
        "embedding_model": cfg.embedding_model,
        "embedding_dim": embedder.dim,
        "embedding_load_time_s": embedder.load_time_s,
        "corpus_encode_time_s": encode_time_s,
        "embedding_cache_hit": cache_hit,
        "pg_ingest_time_s": ingest_time_s,
        "query_encode_p50_ms": round(_percentile(q_enc_latencies, 50), 2),
        "query_encode_p95_ms": round(_percentile(q_enc_latencies, 95), 2),
        "recommendation_summary": rec_summary,
        "search_summaries": summaries,
    }
    (EVIDENCE_DIR / "a04_environment.json").write_text(json.dumps(env_info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[A04] Done. Evidence written to: {EVIDENCE_DIR}")


if __name__ == "__main__":
    main()
