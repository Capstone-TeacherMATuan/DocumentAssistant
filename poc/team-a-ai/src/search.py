"""Search & recommendation engine on PostgreSQL (pgvector + tsvector + RRF)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np
import psycopg


@dataclass(frozen=True)
class AccessContext:
    """Optional ACL scope (used heavily in A03; unrestricted when None in A04)."""

    tenant_id: str
    user_id: str
    is_admin: bool = False


def _acl_clause(acl: AccessContext | None, params: dict[str, Any]) -> str:
    if acl is None:
        return "TRUE"
    params["acl_tenant_id"] = acl.tenant_id
    params["acl_user_id"] = acl.user_id
    if acl.is_admin:
        # Admins only see non-revoked docs within their own tenant.
        return "c.tenant_id = %(acl_tenant_id)s AND c.revoked_at IS NULL"
    return (
        "c.tenant_id = %(acl_tenant_id)s "
        "AND c.revoked_at IS NULL "
        "AND ("
        "    c.visibility = 'tenant' "
        "    OR c.owner_id = %(acl_user_id)s "
        "    OR (c.visibility = 'shared' AND %(acl_user_id)s = ANY(c.shared_with))"
        ")"
    )


def search_fulltext(
    conn: psycopg.Connection,
    query: str,
    top_k: int = 10,
    acl: AccessContext | None = None,
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"q": query, "top_k": top_k}
    where_acl = _acl_clause(acl, params)
    sql = f"""
        WITH q AS (
            SELECT websearch_to_tsquery('simple', immutable_unaccent(%(q)s)) AS tsq
        )
        SELECT
            c.chunk_id,
            c.doc_id,
            d.title,
            d.language,
            d.topic,
            c.page,
            c.offset_start,
            c.offset_end,
            c.content,
            ts_rank_cd(c.tsv, q.tsq) AS score
        FROM chunks c
        JOIN documents d ON d.doc_id = c.doc_id
        CROSS JOIN q
        WHERE c.tsv @@ q.tsq
          AND ({where_acl})
        ORDER BY score DESC, c.doc_id ASC
        LIMIT %(top_k)s;
    """
    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = list(cur.fetchall())
    # If strict AND websearch returned fewer than top_k, widen with OR tokens.
    if len(rows) < top_k:
        seen = {r["chunk_id"] for r in rows}
        tokens = [t.strip() for t in query.replace("?", " ").replace(",", " ").split() if len(t.strip()) > 1]
        if tokens:
            or_query = " OR ".join(tokens)
            params_or: dict[str, Any] = {"q": or_query, "top_k": top_k * 2}
            where_acl_or = _acl_clause(acl, params_or)
            sql_or = f"""
                WITH q AS (
                    SELECT websearch_to_tsquery('simple', immutable_unaccent(%(q)s)) AS tsq
                )
                SELECT
                    c.chunk_id,
                    c.doc_id,
                    d.title,
                    d.language,
                    d.topic,
                    c.page,
                    c.offset_start,
                    c.offset_end,
                    c.content,
                    ts_rank_cd(c.tsv, q.tsq) AS score
                FROM chunks c
                JOIN documents d ON d.doc_id = c.doc_id
                CROSS JOIN q
                WHERE c.tsv @@ q.tsq
                  AND ({where_acl_or})
                ORDER BY score DESC, c.doc_id ASC
                LIMIT %(top_k)s;
            """
            with conn.cursor() as cur:
                cur.execute(sql_or, params_or)
                for r in cur.fetchall():
                    if r["chunk_id"] not in seen:
                        rows.append(r)
                        seen.add(r["chunk_id"])
                        if len(rows) >= top_k:
                            break
    return rows


def search_vector(
    conn: psycopg.Connection,
    query_vec: np.ndarray,
    top_k: int = 10,
    acl: AccessContext | None = None,
    ef_search: int = 200,
    exact_scan: bool = False,
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"qvec": query_vec, "top_k": top_k}
    where_acl = _acl_clause(acl, params)
    sql = f"""
        SELECT
            c.chunk_id,
            c.doc_id,
            d.title,
            d.language,
            d.topic,
            c.page,
            c.offset_start,
            c.offset_end,
            c.content,
            1.0 - (c.embedding <=> %(qvec)s) AS score
        FROM chunks c
        JOIN documents d ON d.doc_id = c.doc_id
        WHERE c.embedding IS NOT NULL
          AND ({where_acl})
        ORDER BY c.embedding <=> %(qvec)s ASC
        LIMIT %(top_k)s;
    """
    with conn.cursor() as cur:
        if exact_scan:
            cur.execute("SET LOCAL enable_indexscan = off;")
            cur.execute("SET LOCAL enable_bitmapscan = off;")
        else:
            cur.execute(f"SET LOCAL hnsw.ef_search = {int(ef_search)};")
        cur.execute(sql, params)
        return list(cur.fetchall())


def reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[dict[str, Any]]],
    top_k: int = 10,
    rrf_k: int = 60,
    weights: Sequence[float] | None = None,
) -> list[dict[str, Any]]:
    if weights is None:
        weights = [1.0] * len(ranked_lists)
    scores: dict[str, float] = {}
    items: dict[str, dict[str, Any]] = {}
    for w, results in zip(weights, ranked_lists):
        for rank, row in enumerate(results, start=1):
            key = row["chunk_id"]
            scores[key] = scores.get(key, 0.0) + w / (rrf_k + rank)
            if key not in items:
                items[key] = dict(row)
    fused = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    out: list[dict[str, Any]] = []
    for key, rrf_score in fused:
        item = items[key]
        item["score"] = round(rrf_score, 6)
        out.append(item)
    return out


def search_hybrid(
    conn: psycopg.Connection,
    query: str,
    query_vec: np.ndarray,
    top_k: int = 10,
    candidate_k: int = 80,
    rrf_k: int = 60,
    acl: AccessContext | None = None,
    ef_search: int = 200,
    exact_scan: bool = False,
) -> list[dict[str, Any]]:
    ft = search_fulltext(conn, query, top_k=candidate_k, acl=acl)
    vec = search_vector(conn, query_vec, top_k=candidate_k, acl=acl, ef_search=ef_search, exact_scan=exact_scan)
    return reciprocal_rank_fusion([ft, vec], top_k=top_k, rrf_k=rrf_k)


def recommend_similar(
    conn: psycopg.Connection,
    doc_id: str,
    top_k: int = 10,
    acl: AccessContext | None = None,
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"doc_id": doc_id, "top_k": top_k}
    where_acl = _acl_clause(acl, params)
    sql = f"""
        WITH seed AS (
            SELECT embedding
            FROM chunks
            WHERE doc_id = %(doc_id)s AND embedding IS NOT NULL
            ORDER BY page ASC, offset_start ASC
            LIMIT 1
        )
        SELECT
            c.chunk_id,
            c.doc_id,
            d.title,
            d.language,
            d.topic,
            c.page,
            c.offset_start,
            c.offset_end,
            c.content,
            1.0 - (c.embedding <=> seed.embedding) AS score
        FROM chunks c
        JOIN documents d ON d.doc_id = c.doc_id
        CROSS JOIN seed
        WHERE c.doc_id <> %(doc_id)s
          AND c.embedding IS NOT NULL
          AND ({where_acl})
        ORDER BY c.embedding <=> seed.embedding ASC
        LIMIT %(top_k)s;
    """
    with conn.cursor() as cur:
        cur.execute("SET LOCAL hnsw.ef_search = 64;")
        cur.execute(sql, params)
        return list(cur.fetchall())
