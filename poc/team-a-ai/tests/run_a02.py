"""One-command reproducible evaluation runner for A02 (RAG Citation & Refusal).

Runs 100 gold in-domain questions + 30 out-of-scope questions + long-context check
against real PostgreSQL ``pgvector`` + ``tsvector`` hybrid retrieval.

When ``LLM_API_KEY`` is empty, runs in ``extractive_local_baseline`` mode and marks
live LLM TTFT / generative QA / billing cost explicitly as NOT VERIFIED.

Usage:
    python poc/team-a-ai/tests/run_a02.py
"""
from __future__ import annotations

import csv
import json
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
from src.db import connect, init_schema, insert_chunks, insert_documents
from src.embedder import LocalEmbedder
from src.rag import answer_with_rag, approx_token_count, verify_citations
from src.search import search_hybrid, search_vector
from tests.a02_dataset import build_a02_dataset

EVIDENCE_DIR = TEAM_A_ROOT / "experiments" / "A02" / "evidence"


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    return float(np.percentile(np.asarray(values, dtype=np.float64), p))


def _keyword_hit(text: str, keywords: list[str]) -> bool:
    if not keywords:
        return True
    low = text.lower()
    return any(kw.lower() in low for kw in keywords)


def _search_a02_only(conn: Any, query: str, qvec: np.ndarray, top_k: int = 5) -> tuple[list[dict[str, Any]], float]:
    """Retrieve strictly over A02 multi-source corpus (a02-doc-*), returning (rows, max_vector_sim)."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                c.chunk_id, c.doc_id, d.title, d.language, d.topic,
                c.page, c.offset_start, c.offset_end, c.content,
                1.0 - (c.embedding <=> %s) AS vec_sim
            FROM chunks c
            JOIN documents d ON d.doc_id = c.doc_id
            WHERE c.doc_id LIKE 'a02-%%' AND c.embedding IS NOT NULL
            ORDER BY c.embedding <=> %s ASC
            LIMIT %s;
            """,
            (qvec, qvec, top_k),
        )
        vec_rows = list(cur.fetchall())

    with conn.cursor() as cur:
        cur.execute(
            """
            WITH q AS (
                SELECT websearch_to_tsquery('simple', immutable_unaccent(%s)) AS tsq
            )
            SELECT
                c.chunk_id, c.doc_id, d.title, d.language, d.topic,
                c.page, c.offset_start, c.offset_end, c.content,
                ts_rank_cd(c.tsv, q.tsq) AS ft_score
            FROM chunks c
            JOIN documents d ON d.doc_id = c.doc_id
            CROSS JOIN q
            WHERE c.doc_id LIKE 'a02-%%' AND c.tsv @@ q.tsq
            ORDER BY ft_score DESC
            LIMIT %s;
            """,
            (query, top_k),
        )
        ft_rows = list(cur.fetchall())

    # Fuse via RRF while retaining vector similarity score
    sim_by_id = {r["chunk_id"]: float(r["vec_sim"]) for r in vec_rows}
    max_sim = max(sim_by_id.values()) if sim_by_id else 0.0
    rrf: dict[str, float] = {}
    items: dict[str, dict[str, Any]] = {}
    for ranked in (ft_rows, vec_rows):
        for rank, row in enumerate(ranked, start=1):
            cid = row["chunk_id"]
            rrf[cid] = rrf.get(cid, 0.0) + 1.0 / (60 + rank)
            if cid not in items:
                items[cid] = dict(row)
    ordered = sorted(rrf.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    fused = []
    for cid, score in ordered:
        it = items[cid]
        it["rrf_score"] = round(score, 6)
        it["vec_sim"] = round(sim_by_id.get(cid, 0.0), 4)
        fused.append(it)
    return fused, max_sim


def main() -> None:
    cfg = get_settings()
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    run_ts = datetime.now(timezone.utc).isoformat()
    has_live_key = bool(cfg.llm_api_key.strip())

    print(f"[A02] Building 5-doc / 20-page corpus + 130 labeled questions...")
    ds = build_a02_dataset()
    print(f"[A02] Mode: {'live_llm' if has_live_key else 'extractive_local_baseline (no LLM_API_KEY)'}")

    embedder = LocalEmbedder(cfg.embedding_model)
    vecs = embedder.encode_passages([c["content"] for c in ds.chunks], batch_size=32, show_progress=False)
    for chunk, vec in zip(ds.chunks, vecs):
        chunk["embedding"] = vec

    init_schema(cfg)
    with connect(cfg) as conn:
        insert_documents(conn, ds.documents)
        insert_chunks(conn, ds.chunks, batch_size=50)
        with conn.cursor() as cur:
            cur.execute("SELECT version() AS pg_version;")
            pg_version = cur.fetchone()["pg_version"]
            cur.execute("ANALYZE documents; ANALYZE chunks;")
        conn.commit()
    print(f"[A02] Ingested {len(ds.documents)} docs / {len(ds.chunks)} chunks into PostgreSQL.")

    # Save question set
    (EVIDENCE_DIR / "a02_questions.jsonl").write_text(
        "\n".join(json.dumps(q, ensure_ascii=False) for q in ds.questions) + "\n", encoding="utf-8"
    )

    in_domain_rows: list[dict[str, Any]] = []
    oos_rows: list[dict[str, Any]] = []
    demo_citations: list[dict[str, Any]] = []

    recalls: list[float] = []
    mrrs: list[float] = []
    cite_accs: list[float] = []
    grounded_scores: list[float] = []
    qa_hits: list[float] = []
    in_domain_refusals = 0
    oos_refusals = 0
    retrieval_latencies: list[float] = []
    ttfts: list[float] = []
    total_prompt_toks = 0
    total_comp_toks = 0
    total_cost_usd = 0.0

    with connect(cfg) as conn:
        for q in ds.questions:
            t0 = time.perf_counter()
            qv = embedder.encode_query(q["question"])
            retrieved, max_sim = _search_a02_only(conn, q["question"], qv, top_k=5)
            ret_ms = (time.perf_counter() - t0) * 1000.0
            conn.rollback()
            retrieval_latencies.append(ret_ms)

            chunks_by_id = {c["chunk_id"]: c for c in retrieved}
            resp = answer_with_rag(
                question=q["question"],
                retrieved_chunks=retrieved,
                max_vector_sim=max_sim,
                retrieval_ms=ret_ms,
                settings=cfg,
                refusal_sim_threshold=0.80,
                refusal_overlap_threshold=0.18,
            )
            total_prompt_toks += resp.prompt_tokens
            total_comp_toks += resp.completion_tokens
            total_cost_usd += resp.estimated_cost_usd
            if resp.ttft_ms is not None:
                ttfts.append(resp.ttft_ms)

            if q["category"] == "in_domain":
                top_cids = [c["chunk_id"] for c in retrieved]
                exp_cid = q["expected_chunk_id"]
                recall = 1.0 if exp_cid in top_cids else 0.0
                rr = 1.0 / (top_cids.index(exp_cid) + 1) if exp_cid in top_cids else 0.0
                recalls.append(recall)
                mrrs.append(rr)

                c_acc, g_score = verify_citations(resp.answer, resp.citations, chunks_by_id)
                if resp.refused:
                    in_domain_refusals += 1
                    cite_accs.append(0.0)
                    grounded_scores.append(0.0)
                    qa_ok = 0.0
                else:
                    cite_accs.append(c_acc)
                    grounded_scores.append(g_score)
                    qa_ok = 1.0 if _keyword_hit(resp.answer, q["expected_keywords"]) else 0.0
                qa_hits.append(qa_ok)

                if len(demo_citations) < 6 and resp.citations and not resp.refused:
                    c0 = resp.citations[0]
                    demo_citations.append({
                        "question_id": q["question_id"],
                        "question": q["question"],
                        "answer": resp.answer,
                        "open_page_link": {
                            "doc_id": c0.doc_id,
                            "page": c0.page,
                            "offset_start": c0.offset_start,
                            "offset_end": c0.offset_end,
                            "excerpt": c0.excerpt,
                            "valid_ref": c0.valid_ref,
                            "grounded_in_chunk": c0.grounded_in_chunk,
                        },
                    })

                in_domain_rows.append({
                    "question_id": q["question_id"],
                    "category": q["category"],
                    "lang": q["lang"],
                    "expected_chunk_id": exp_cid,
                    "top1_chunk_id": top_cids[0] if top_cids else "",
                    "recall_at_5": round(recall, 4),
                    "rr": round(rr, 4),
                    "refused": resp.refused,
                    "max_vec_sim": round(max_sim, 4),
                    "citation_accuracy": round(c_acc if not resp.refused else 0.0, 4),
                    "groundedness": round(g_score if not resp.refused else 0.0, 4),
                    "qa_keyword_match": round(qa_ok, 4),
                    "retrieval_ms": round(ret_ms, 2),
                    "ttft_ms": resp.ttft_ms if resp.ttft_ms is not None else "",
                    "prompt_tokens_est": resp.prompt_tokens,
                    "completion_tokens_est": resp.completion_tokens,
                    "est_cost_usd": resp.estimated_cost_usd,
                })
            else:
                if resp.refused:
                    oos_refusals += 1
                oos_rows.append({
                    "question_id": q["question_id"],
                    "category": q["category"],
                    "lang": q["lang"],
                    "expected_chunk_id": "",
                    "top1_chunk_id": retrieved[0]["chunk_id"] if retrieved else "",
                    "recall_at_5": "",
                    "rr": "",
                    "refused": resp.refused,
                    "max_vec_sim": round(max_sim, 4),
                    "citation_accuracy": "",
                    "groundedness": "",
                    "qa_keyword_match": "",
                    "retrieval_ms": round(ret_ms, 2),
                    "ttft_ms": resp.ttft_ms if resp.ttft_ms is not None else "",
                    "prompt_tokens_est": resp.prompt_tokens,
                    "completion_tokens_est": resp.completion_tokens,
                    "est_cost_usd": resp.estimated_cost_usd,
                })

    # Long-context test (all 5 docs concatenated)
    full_context = "\n\n".join(c["content"] for c in ds.chunks)
    long_ctx_tokens = approx_token_count(full_context)

    recall_mean = round(float(np.mean(recalls)), 4)
    mrr_mean = round(float(np.mean(mrrs)), 4)
    cite_acc_mean = round(float(np.mean(cite_accs)), 4)
    grounded_mean = round(float(np.mean(grounded_scores)), 4)
    qa_mean = round(float(np.mean(qa_hits)), 4)
    refusal_rate = round(oos_refusals / len(oos_rows), 4)
    ret_p50 = round(_percentile(retrieval_latencies, 50), 2)
    ret_p95 = round(_percentile(retrieval_latencies, 95), 2)
    ttft_p95 = round(_percentile(ttfts, 95), 2) if ttfts else None

    summary_rows = [
        {"metric": "Recall@5 (A02 20-page corpus)", "value": recall_mean, "threshold": ">= 0.90", "status": "PASS" if recall_mean >= 0.90 else "FAIL"},
        {"metric": "MRR (A02 20-page corpus)", "value": mrr_mean, "threshold": ">= 0.80", "status": "PASS" if mrr_mean >= 0.80 else "FAIL"},
        {"metric": "QA match (extractive proxy if no API key)", "value": qa_mean, "threshold": ">= 0.90", "status": "PASS" if qa_mean >= 0.90 else "FAIL"},
        {"metric": "Citation accuracy", "value": cite_acc_mean, "threshold": ">= 0.95", "status": "PASS" if cite_acc_mean >= 0.95 else "FAIL"},
        {"metric": "Groundedness", "value": grounded_mean, "threshold": ">= 0.95", "status": "PASS" if grounded_mean >= 0.95 else "FAIL"},
        {"metric": "Out-of-scope refusal rate (30 OOS)", "value": refusal_rate, "threshold": ">= 0.95", "status": "PASS" if refusal_rate >= 0.95 else "FAIL"},
        {"metric": "False refusal count (100 in-domain)", "value": in_domain_refusals, "threshold": "minimize", "status": "INFO"},
        {"metric": "Retrieval latency p50 (ms)", "value": ret_p50, "threshold": "info", "status": "INFO"},
        {"metric": "Retrieval latency p95 (ms)", "value": ret_p95, "threshold": "<= 2000 ms", "status": "PASS" if ret_p95 <= 2000 else "FAIL"},
        {"metric": "Live LLM TTFT p95 (ms)", "value": ttft_p95 if ttft_p95 is not None else "N/A", "threshold": "<= 4000 ms", "status": ("PASS" if ttft_p95 <= 4000 else "FAIL") if ttft_p95 is not None else "NOT VERIFIED (no LLM_API_KEY)"},
        {"metric": "Long-context total tokens (all 5 docs)", "value": long_ctx_tokens, "threshold": "fits 128k/1M window", "status": "INFO"},
        {"metric": "Total estimated prompt tokens (130 queries)", "value": total_prompt_toks, "threshold": "info", "status": "INFO"},
        {"metric": "Total estimated completion tokens (130 queries)", "value": total_comp_toks, "threshold": "info", "status": "INFO"},
        {"metric": "Estimated API cost USD (gemini-2.0-flash rates)", "value": round(total_cost_usd, 6), "threshold": "indicative", "status": "INFO"},
    ]

    def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    _write_csv(EVIDENCE_DIR / "a02_summary.csv", summary_rows)
    _write_csv(EVIDENCE_DIR / "a02_results.csv", in_domain_rows + oos_rows)
    (EVIDENCE_DIR / "a02_open_page_demo.json").write_text(
        json.dumps(demo_citations, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    env_info = {
        "run_timestamp_utc": run_ts,
        "mode": f"live_llm:{cfg.llm_provider}:{cfg.llm_model}" if has_live_key else "extractive_local_baseline",
        "live_llm_status": "VERIFIED" if has_live_key else "NOT VERIFIED (no LLM_API_KEY provided)",
        "os": platform.platform(),
        "python": sys.version,
        "postgres_version": pg_version,
        "embedding_model": cfg.embedding_model,
        "docs": len(ds.documents),
        "chunks": len(ds.chunks),
        "in_domain_questions": len(in_domain_rows),
        "out_of_scope_questions": len(oos_rows),
        "metrics": {
            "recall_at_5": recall_mean,
            "mrr": mrr_mean,
            "qa_match": qa_mean,
            "citation_accuracy": cite_acc_mean,
            "groundedness": grounded_mean,
            "refusal_rate": refusal_rate,
            "false_refusals": in_domain_refusals,
            "retrieval_p50_ms": ret_p50,
            "retrieval_p95_ms": ret_p95,
            "ttft_p95_ms": ttft_p95,
            "long_context_tokens": long_ctx_tokens,
            "est_cost_usd_130_queries": round(total_cost_usd, 6),
        },
    }
    (EVIDENCE_DIR / "a02_environment.json").write_text(
        json.dumps(env_info, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("\n[A02] === SUMMARY ===")
    for r in summary_rows:
        print(f"  {r['metric']:48s} | {str(r['value']):>12s} | {r['status']}")
    print(f"[A02] Evidence written to: {EVIDENCE_DIR}")


if __name__ == "__main__":
    main()
