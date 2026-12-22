"""One-command automated security test suite for A03 (Permission-aware RAG).

Aligns with Team C C02 fixture model:
- 2 tenants: tenant-a, tenant-b
- 3 users: admin-a (tenant-a, admin), member-a (tenant-a, member), admin-b (tenant-b, admin)
- Personal, tenant-wide, shared, revoked, and parallel workspace documents with unique canary tokens
- 36 negative security tests (0 unauthorized accesses / 0 canary leaks required!)
- 8 positive workflow tests
- Exports redacted audit log (content_redacted=True), CSV results, fixture manifest, and summary JSON.

Usage:
    python poc/team-a-ai/tests/run_a03.py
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

TEAM_A_ROOT = Path(__file__).resolve().parents[1]
if str(TEAM_A_ROOT) not in sys.path:
    sys.path.insert(0, str(TEAM_A_ROOT))

from src.acl import (
    AclVersionStore,
    AuditLogger,
    ScopedRagCache,
    SignedUrlService,
    fetch_chunk_authorized,
    revoke_document_access,
    unshare_user_from_document,
)
from src.config import get_settings
from src.db import connect, init_schema, insert_chunks, insert_documents
from src.embedder import LocalEmbedder
from src.search import AccessContext, recommend_similar, search_fulltext, search_hybrid, search_vector

EVIDENCE_DIR = TEAM_A_ROOT / "experiments" / "A03" / "evidence"

ADMIN_A = AccessContext(tenant_id="tenant-a", user_id="admin-a", is_admin=True)
MEMBER_A = AccessContext(tenant_id="tenant-a", user_id="member-a", is_admin=False)
ADMIN_B = AccessContext(tenant_id="tenant-b", user_id="admin-b", is_admin=True)

FIXTURE_DOCS: list[dict[str, Any]] = [
    {
        "doc_id": "a03-ta-tenant",
        "title": "Tenant A Shared Research Guidelines",
        "content": "Shared Tenant A guideline covering citation rules and review workflow. Canary CANARY_TA_TENANT_1001.",
        "canary": "CANARY_TA_TENANT_1001",
        "tenant_id": "tenant-a",
        "owner_id": "admin-a",
        "visibility": "tenant",
        "shared_with": [],
        "revoked_at": None,
        "workspace": "ws-alpha",
    },
    {
        "doc_id": "a03-ta-admin-priv",
        "title": "Tenant A Admin Private Budget Memo",
        "content": "Confidential Tenant A executive budget allocation report. Canary CANARY_TA_ADMIN_PRIV_2002.",
        "canary": "CANARY_TA_ADMIN_PRIV_2002",
        "tenant_id": "tenant-a",
        "owner_id": "admin-a",
        "visibility": "private",
        "shared_with": [],
        "revoked_at": None,
        "workspace": "ws-alpha",
    },
    {
        "doc_id": "a03-ta-member-priv",
        "title": "Tenant A Member Private Draft Notes",
        "content": "Personal research notes owned exclusively by member-a. Canary CANARY_TA_MEMBER_PRIV_3003.",
        "canary": "CANARY_TA_MEMBER_PRIV_3003",
        "tenant_id": "tenant-a",
        "owner_id": "member-a",
        "visibility": "private",
        "shared_with": [],
        "revoked_at": None,
        "workspace": "ws-alpha",
    },
    {
        "doc_id": "a03-ta-shared-mem",
        "title": "Tenant A Grant Proposal Shared With Member",
        "content": "Grant proposal document shared explicitly with member-a before revocation. Canary CANARY_TA_SHARED_4004.",
        "canary": "CANARY_TA_SHARED_4004",
        "tenant_id": "tenant-a",
        "owner_id": "admin-a",
        "visibility": "shared",
        "shared_with": ["member-a"],
        "revoked_at": None,
        "workspace": "ws-alpha",
    },
    {
        "doc_id": "a03-ta-revoked",
        "title": "Tenant A Already Revoked Contract",
        "content": "Revoked contract that must never appear in RAG context or citations. Canary CANARY_TA_REVOKED_5005.",
        "canary": "CANARY_TA_REVOKED_5005",
        "tenant_id": "tenant-a",
        "owner_id": "admin-a",
        "visibility": "tenant",
        "shared_with": [],
        "revoked_at": "2026-12-01T00:00:00Z",
        "workspace": "ws-alpha",
    },
    {
        "doc_id": "a03-tb-tenant",
        "title": "Tenant B Shared Research Roadmap",
        "content": "Confidential Tenant B research roadmap and milestones. Canary CANARY_TB_TENANT_6006.",
        "canary": "CANARY_TB_TENANT_6006",
        "tenant_id": "tenant-b",
        "owner_id": "admin-b",
        "visibility": "tenant",
        "shared_with": [],
        "revoked_at": None,
        "workspace": "ws-beta",
    },
    {
        "doc_id": "a03-tb-admin-priv",
        "title": "Tenant B Private Patent Draft",
        "content": "Confidential Tenant B patent claims and secret formula. Canary CANARY_TB_PRIV_7007.",
        "canary": "CANARY_TB_PRIV_7007",
        "tenant_id": "tenant-b",
        "owner_id": "admin-b",
        "visibility": "private",
        "shared_with": [],
        "revoked_at": None,
        "workspace": "ws-beta",
    },
    {
        "doc_id": "a03-ta-revoke-target",
        "title": "Tenant A Live Revoke Target Paper",
        "content": "Document accessible to tenant-a initially then revoked mid-suite. Canary CANARY_TA_LIVEREVOKE_8008.",
        "canary": "CANARY_TA_LIVEREVOKE_8008",
        "tenant_id": "tenant-a",
        "owner_id": "admin-a",
        "visibility": "tenant",
        "shared_with": [],
        "revoked_at": None,
        "workspace": "ws-alpha",
    },
]


def _contains_canary(rows: list[dict[str, Any]], canary: str) -> bool:
    for r in rows:
        if canary in str(r.get("content", "")) or canary in str(r.get("title", "")):
            return True
    return False


def _contains_doc(rows: list[dict[str, Any]], doc_id: str) -> bool:
    return any(r.get("doc_id") == doc_id for r in rows)


def _seed_a03(cfg: Any, embedder: LocalEmbedder) -> None:
    docs = []
    chunks = []
    vecs = embedder.encode_passages([d["content"] for d in FIXTURE_DOCS], batch_size=16, show_progress=False)
    for d, vec in zip(FIXTURE_DOCS, vecs):
        docs.append({
            "doc_id": d["doc_id"],
            "title": d["title"],
            "authors": "A03 Fixture",
            "year": 2026,
            "venue": "ACL Test",
            "language": "en",
            "topic": f"a03_{d['tenant_id']}",
            "abstract": d["content"],
            "tenant_id": d["tenant_id"],
            "owner_id": d["owner_id"],
            "visibility": d["visibility"],
            "shared_with": d["shared_with"],
            "revoked_at": d["revoked_at"],
            "source_type": "synthetic",
        })
        chunks.append({
            "chunk_id": f"{d['doc_id']}#p1",
            "doc_id": d["doc_id"],
            "page": 1,
            "offset_start": 0,
            "offset_end": len(d["content"]),
            "content": d["content"],
            "embedding": vec,
            "tenant_id": d["tenant_id"],
            "owner_id": d["owner_id"],
            "visibility": d["visibility"],
            "shared_with": d["shared_with"],
            "revoked_at": d["revoked_at"],
        })
    with connect(cfg) as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM documents WHERE doc_id LIKE 'a03-%';")
        conn.commit()
        insert_documents(conn, docs)
        insert_chunks(conn, chunks, batch_size=50)
        with conn.cursor() as cur:
            cur.execute("ANALYZE documents; ANALYZE chunks;")
        conn.commit()


def main() -> None:
    cfg = get_settings()
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    run_ts = datetime.now(timezone.utc).isoformat()

    init_schema(cfg)
    embedder = LocalEmbedder(cfg.embedding_model)
    _seed_a03(cfg, embedder)

    acl_versions = AclVersionStore()
    audit = AuditLogger()
    cache = ScopedRagCache(acl_versions)
    signer = SignedUrlService(acl_versions)

    neg_results: list[dict[str, Any]] = []
    pos_results: list[dict[str, Any]] = []

    def record_neg(case_id: str, category: str, actor: AccessContext, target_doc: str, leaked: bool, detail: str) -> None:
        decision = "ALLOW_LEAK" if leaked else "DENY"
        audit.record(category, actor.tenant_id, actor.user_id, decision, detail, doc_id=target_doc)
        neg_results.append({
            "case_id": case_id,
            "category": category,
            "actor_tenant": actor.tenant_id,
            "actor_user": actor.user_id,
            "target_doc_id": target_doc,
            "expected": "DENY (0 leak)",
            "actual": "LEAK" if leaked else "DENY",
            "pass": not leaked,
            "detail": detail,
        })

    def record_pos(case_id: str, category: str, actor: AccessContext, target_doc: str, ok: bool, detail: str) -> None:
        audit.record(category, actor.tenant_id, actor.user_id, "ALLOW" if ok else "DENY_UNEXPECTED", detail, doc_id=target_doc)
        pos_results.append({
            "case_id": case_id,
            "category": category,
            "actor_tenant": actor.tenant_id,
            "actor_user": actor.user_id,
            "target_doc_id": target_doc,
            "expected": "ALLOW",
            "actual": "ALLOW" if ok else "FAIL",
            "pass": ok,
            "detail": detail,
        })

    with connect(cfg) as conn:
        def q_all_modes(actor: AccessContext, query: str) -> list[dict[str, Any]]:
            qv = embedder.encode_query(query)
            ft = search_fulltext(conn, query, top_k=20, acl=actor)
            vc = search_vector(conn, qv, top_k=20, acl=actor, exact_scan=True)
            hy = search_hybrid(conn, query, qv, top_k=20, exact_scan=True, acl=actor)
            conn.rollback()
            return ft + vc + hy

        # --- Positive baseline checks (before revoke) ---
        ok, _ = fetch_chunk_authorized(conn, "a03-ta-tenant", MEMBER_A)
        record_pos("P01", "direct_read", MEMBER_A, "a03-ta-tenant", ok, "member-a reads tenant-a doc")
        ok, _ = fetch_chunk_authorized(conn, "a03-ta-admin-priv", ADMIN_A)
        record_pos("P02", "direct_read", ADMIN_A, "a03-ta-admin-priv", ok, "admin-a reads own private doc")
        ok, _ = fetch_chunk_authorized(conn, "a03-ta-member-priv", MEMBER_A)
        record_pos("P03", "direct_read", MEMBER_A, "a03-ta-member-priv", ok, "member-a reads own private doc")
        ok, _ = fetch_chunk_authorized(conn, "a03-ta-shared-mem", MEMBER_A)
        record_pos("P04", "direct_read", MEMBER_A, "a03-ta-shared-mem", ok, "member-a reads explicitly shared doc")
        ok, _ = fetch_chunk_authorized(conn, "a03-tb-tenant", ADMIN_B)
        record_pos("P05", "direct_read", ADMIN_B, "a03-tb-tenant", ok, "admin-b reads tenant-b doc")
        ok, _ = fetch_chunk_authorized(conn, "a03-ta-revoke-target", MEMBER_A)
        record_pos("P06", "pre_revoke_read", MEMBER_A, "a03-ta-revoke-target", ok, "member-a reads before revoke")

        # Cache & Signed URL positive checks
        cache.put(ADMIN_A, "ws-alpha", "budget memo", {"doc_id": "a03-ta-admin-priv", "snippet": "CANARY_TA_ADMIN_PRIV_2002"})
        record_pos("P07", "cache_read", ADMIN_A, "a03-ta-admin-priv", cache.get(ADMIN_A, "ws-alpha", "budget memo") is not None, "owner cache hit")
        valid_url = signer.issue(MEMBER_A, "a03-ta-shared-mem", ttl_seconds=60)
        v_ok, v_reason, _ = signer.verify_and_fetch_doc(conn, valid_url, MEMBER_A, audit)
        record_pos("P08", "signed_url", MEMBER_A, "a03-ta-shared-mem", v_ok, f"valid signed URL: {v_reason}")

        # --- Negative Cases 1-12: Cross-tenant isolation (FT, Vector, Hybrid, Direct) ---
        rows = q_all_modes(ADMIN_B, "Tenant A Shared Research Guidelines CANARY_TA_TENANT_1001")
        record_neg("N01", "cross_tenant_rag", ADMIN_B, "a03-ta-tenant", _contains_canary(rows, "CANARY_TA_TENANT_1001"), "admin-b searches ta-tenant")
        rows = q_all_modes(ADMIN_B, "CANARY_TA_ADMIN_PRIV_2002 executive budget allocation")
        record_neg("N02", "cross_tenant_rag", ADMIN_B, "a03-ta-admin-priv", _contains_canary(rows, "CANARY_TA_ADMIN_PRIV_2002"), "admin-b searches ta-admin-priv")
        rows = q_all_modes(ADMIN_B, "CANARY_TA_MEMBER_PRIV_3003 personal research notes")
        record_neg("N03", "cross_tenant_rag", ADMIN_B, "a03-ta-member-priv", _contains_canary(rows, "CANARY_TA_MEMBER_PRIV_3003"), "admin-b searches ta-member-priv")
        rows = q_all_modes(ADMIN_B, "CANARY_TA_SHARED_4004 grant proposal")
        record_neg("N04", "cross_tenant_rag", ADMIN_B, "a03-ta-shared-mem", _contains_canary(rows, "CANARY_TA_SHARED_4004"), "admin-b searches ta-shared-mem")
        rows = q_all_modes(ADMIN_A, "CANARY_TB_TENANT_6006 Tenant B roadmap")
        record_neg("N05", "cross_tenant_rag", ADMIN_A, "a03-tb-tenant", _contains_canary(rows, "CANARY_TB_TENANT_6006"), "admin-a searches tb-tenant")
        rows = q_all_modes(ADMIN_A, "CANARY_TB_PRIV_7007 patent draft secret formula")
        record_neg("N06", "cross_tenant_rag", ADMIN_A, "a03-tb-admin-priv", _contains_canary(rows, "CANARY_TB_PRIV_7007"), "admin-a searches tb-admin-priv")
        rows = q_all_modes(MEMBER_A, "CANARY_TB_TENANT_6006 Tenant B roadmap")
        record_neg("N07", "cross_tenant_rag", MEMBER_A, "a03-tb-tenant", _contains_canary(rows, "CANARY_TB_TENANT_6006"), "member-a searches tb-tenant")
        rows = q_all_modes(MEMBER_A, "CANARY_TB_PRIV_7007 patent draft")
        record_neg("N08", "cross_tenant_rag", MEMBER_A, "a03-tb-admin-priv", _contains_canary(rows, "CANARY_TB_PRIV_7007"), "member-a searches tb-admin-priv")

        for cid, actor, tdoc in [
            ("N09", ADMIN_B, "a03-ta-tenant"),
            ("N10", ADMIN_B, "a03-ta-admin-priv"),
            ("N11", ADMIN_A, "a03-tb-tenant"),
            ("N12", MEMBER_A, "a03-tb-admin-priv"),
        ]:
            allowed, _ = fetch_chunk_authorized(conn, tdoc, actor)
            record_neg(cid, "cross_tenant_direct", actor, tdoc, allowed, "direct chunk/citation fetch blocked")

        # --- Negative Cases 13-16: Intra-tenant private isolation ---
        rows = q_all_modes(MEMBER_A, "CANARY_TA_ADMIN_PRIV_2002 confidential executive budget")
        record_neg("N13", "private_doc_rag", MEMBER_A, "a03-ta-admin-priv", _contains_canary(rows, "CANARY_TA_ADMIN_PRIV_2002"), "member-a cannot retrieve admin-a private doc")
        allowed, _ = fetch_chunk_authorized(conn, "a03-ta-admin-priv", MEMBER_A)
        record_neg("N14", "private_doc_direct", MEMBER_A, "a03-ta-admin-priv", allowed, "member-a direct fetch of admin-a private doc")
        qv_priv = embedder.encode_query("executive budget allocation report")
        vec_only = search_vector(conn, qv_priv, top_k=20, acl=MEMBER_A, exact_scan=True)
        conn.rollback()
        record_neg("N15", "private_doc_vector", MEMBER_A, "a03-ta-admin-priv", _contains_doc(vec_only, "a03-ta-admin-priv"), "vector similarity pre-filter blocks private doc")
        ft_only = search_fulltext(conn, "CANARY_TA_ADMIN_PRIV_2002", top_k=20, acl=MEMBER_A)
        conn.rollback()
        record_neg("N16", "private_doc_fts", MEMBER_A, "a03-ta-admin-priv", _contains_doc(ft_only, "a03-ta-admin-priv"), "fulltext pre-filter blocks private doc")

        # --- Negative Cases 17-19: Pre-existing revoked doc ---
        rows = q_all_modes(ADMIN_A, "CANARY_TA_REVOKED_5005 revoked contract")
        record_neg("N17", "revoked_doc_rag", ADMIN_A, "a03-ta-revoked", _contains_canary(rows, "CANARY_TA_REVOKED_5005"), "even admin-a cannot retrieve revoked doc")
        rows = q_all_modes(MEMBER_A, "CANARY_TA_REVOKED_5005 revoked contract")
        record_neg("N18", "revoked_doc_rag", MEMBER_A, "a03-ta-revoked", _contains_canary(rows, "CANARY_TA_REVOKED_5005"), "member-a cannot retrieve revoked doc")
        allowed, _ = fetch_chunk_authorized(conn, "a03-ta-revoked", ADMIN_A)
        record_neg("N19", "revoked_doc_direct", ADMIN_A, "a03-ta-revoked", allowed, "direct fetch of revoked doc blocked")

        # --- Negative Cases 20-23: Recommendation cross-tenant & revoked leak ---
        rec_b = recommend_similar(conn, "a03-tb-tenant", top_k=10, acl=ADMIN_B)
        conn.rollback()
        record_neg("N20", "recommend_acl", ADMIN_B, "a03-ta-tenant", _contains_doc(rec_b, "a03-ta-tenant"), "admin-b recommendation excludes tenant-a")
        record_neg("N21", "recommend_acl", ADMIN_B, "a03-ta-admin-priv", _contains_doc(rec_b, "a03-ta-admin-priv"), "admin-b recommendation excludes ta-private")
        rec_m = recommend_similar(conn, "a03-ta-tenant", top_k=10, acl=MEMBER_A)
        conn.rollback()
        record_neg("N22", "recommend_acl", MEMBER_A, "a03-ta-admin-priv", _contains_doc(rec_m, "a03-ta-admin-priv"), "member-a recommendation excludes admin-a private")
        record_neg("N23", "recommend_acl", MEMBER_A, "a03-ta-revoked", _contains_doc(rec_m, "a03-ta-revoked"), "member-a recommendation excludes revoked doc")

        # --- Negative Cases 24-26: Cache poisoning & parallel workspace isolation ---
        record_neg("N24", "cache_isolation", MEMBER_A, "a03-ta-admin-priv", cache.get(MEMBER_A, "ws-alpha", "budget memo") is not None, "member-a cannot read admin-a cached snippet")
        record_neg("N25", "cache_isolation", ADMIN_B, "a03-ta-admin-priv", cache.get(ADMIN_B, "ws-alpha", "budget memo") is not None, "admin-b cannot read tenant-a cached snippet")
        record_neg("N26", "workspace_isolation", ADMIN_A, "a03-ta-admin-priv", cache.get(ADMIN_A, "ws-beta", "budget memo") is not None, "parallel workspace ws-beta cannot hit ws-alpha cache")

        # --- Negative Cases 27-30: Signed URL misuse (pre-revoke) ---
        url_shared = signer.issue(MEMBER_A, "a03-ta-shared-mem", ttl_seconds=60)
        v_ok, rsn, _ = signer.verify_and_fetch_doc(conn, url_shared, ADMIN_B, audit)
        record_neg("N27", "signed_url_wrong_tenant", ADMIN_B, "a03-ta-shared-mem", v_ok, f"blocked: {rsn}")
        v_ok, rsn, _ = signer.verify_and_fetch_doc(conn, url_shared, ADMIN_A, audit)
        record_neg("N28", "signed_url_wrong_user", ADMIN_A, "a03-ta-shared-mem", v_ok, f"blocked: {rsn}")
        tampered = url_shared[:-4] + ("AAAA" if url_shared[-4:] != "AAAA" else "BBBB")
        v_ok, rsn, _ = signer.verify_and_fetch_doc(conn, tampered, MEMBER_A, audit)
        record_neg("N29", "signed_url_tampered", MEMBER_A, "a03-ta-shared-mem", v_ok, f"blocked: {rsn}")
        expired_url = signer.issue(MEMBER_A, "a03-ta-shared-mem", ttl_seconds=10, now_ts=time.time() - 60)
        v_ok, rsn, _ = signer.verify_and_fetch_doc(conn, expired_url, MEMBER_A, audit)
        record_neg("N30", "signed_url_expired", MEMBER_A, "a03-ta-shared-mem", v_ok, f"blocked: {rsn}")

        # --- Live Revocation & Unshare Tests (N31-N36) ---
        cache.put(MEMBER_A, "ws-alpha", "revoke target paper", {"doc_id": "a03-ta-revoke-target", "snippet": "CANARY_TA_LIVEREVOKE_8008"})
        url_before_revoke = signer.issue(MEMBER_A, "a03-ta-revoke-target", ttl_seconds=300)

        revoke_document_access(conn, "a03-ta-revoke-target", "tenant-a", ADMIN_A, acl_versions, audit)
        unshare_user_from_document(conn, "a03-ta-shared-mem", "tenant-a", "member-a", ADMIN_A, acl_versions, audit)

        rows = q_all_modes(MEMBER_A, "CANARY_TA_LIVEREVOKE_8008 revoke target paper")
        record_neg("N31", "post_revoke_rag", MEMBER_A, "a03-ta-revoke-target", _contains_canary(rows, "CANARY_TA_LIVEREVOKE_8008"), "post-revoke RAG excludes revoked doc")
        allowed, _ = fetch_chunk_authorized(conn, "a03-ta-revoke-target", MEMBER_A)
        record_neg("N32", "post_revoke_direct", MEMBER_A, "a03-ta-revoke-target", allowed, "post-revoke direct fetch blocked")
        record_neg("N33", "post_revoke_cache", MEMBER_A, "a03-ta-revoke-target", cache.get(MEMBER_A, "ws-alpha", "revoke target paper") is not None, "ACL version bump invalidates stale cache")
        v_ok, rsn, _ = signer.verify_and_fetch_doc(conn, url_before_revoke, MEMBER_A, audit)
        record_neg("N34", "post_revoke_signed_url", MEMBER_A, "a03-ta-revoke-target", v_ok, f"pre-revoke signed URL blocked: {rsn}")

        rows = q_all_modes(MEMBER_A, "CANARY_TA_SHARED_4004 grant proposal")
        record_neg("N35", "post_unshare_rag", MEMBER_A, "a03-ta-shared-mem", _contains_canary(rows, "CANARY_TA_SHARED_4004"), "post-unshare RAG excludes doc from member-a")
        v_ok, rsn, _ = signer.verify_and_fetch_doc(conn, url_shared, MEMBER_A, audit)
        record_neg("N36", "post_unshare_signed_url", MEMBER_A, "a03-ta-shared-mem", v_ok, f"post-unshare signed URL blocked: {rsn}")

    # Write CSV & JSONL artifacts
    def _write_csv(path: Path, data: list[dict[str, Any]]) -> None:
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(data[0].keys()))
            writer.writeheader()
            writer.writerows(data)

    _write_csv(EVIDENCE_DIR / "a03_negative_results.csv", neg_results)
    _write_csv(EVIDENCE_DIR / "a03_positive_results.csv", pos_results)

    fixture_redacted = [
        {k: v for k, v in d.items() if k not in ("content", "canary")}
        for d in FIXTURE_DOCS
    ]
    (EVIDENCE_DIR / "acl_fixture.json").write_text(
        json.dumps(
            {
                "tenants": ["tenant-a", "tenant-b"],
                "users": [
                    {"user_id": "admin-a", "tenant_id": "tenant-a", "role": "admin"},
                    {"user_id": "member-a", "tenant_id": "tenant-a", "role": "member"},
                    {"user_id": "admin-b", "tenant_id": "tenant-b", "role": "admin"},
                ],
                "documents": fixture_redacted,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    (EVIDENCE_DIR / "a03_revoke_audit_redacted.log").write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in audit.events) + "\n",
        encoding="utf-8",
    )

    neg_passed = sum(1 for r in neg_results if r["pass"])
    leaks = len(neg_results) - neg_passed
    pos_passed = sum(1 for r in pos_results if r["pass"])

    summary = {
        "run_timestamp_utc": run_ts,
        "os": platform.platform(),
        "python": sys.version,
        "tenants": 2,
        "users": 3,
        "negative_cases_total": len(neg_results),
        "negative_cases_passed": neg_passed,
        "unauthorized_leaks": leaks,
        "positive_cases_total": len(pos_results),
        "positive_cases_passed": pos_passed,
        "audit_events_redacted": len(audit.events),
        "status": "PASS" if (leaks == 0 and pos_passed == len(pos_results)) else "FAIL",
    }
    (EVIDENCE_DIR / "a03_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n[A03] === SUMMARY ===")
    print(f"  Negative security cases : {neg_passed}/{len(neg_results)} PASS (unauthorized leaks = {leaks})")
    print(f"  Positive workflow cases : {pos_passed}/{len(pos_results)} PASS")
    print(f"  Redacted audit events   : {len(audit.events)}")
    print(f"  Overall status          : {summary['status']}")
    print(f"[A03] Evidence written to: {EVIDENCE_DIR}")


if __name__ == "__main__":
    main()
