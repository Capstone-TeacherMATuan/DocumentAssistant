"""Permission-aware RAG security controls for A03 (aligned with Team C C02 model).

Provides:
- Scoped PostgreSQL ACL helpers (pre-filtering across fulltext, vector, hybrid, and citation lookup).
- Tenant/User/ACL-version-scoped RAG response cache (prevents cache poisoning & stale post-revoke leaks).
- Ephemeral HMAC-SHA256 Signed URL issuance & verification with live revocation re-check.
- Redacted JSONL audit logger (never writes document contents, secrets, or tokens).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import psycopg

from .search import AccessContext


@dataclass
class AclVersionStore:
    """Tracks monotonically increasing ACL version per tenant for instant cache/URL invalidation."""

    versions: dict[str, int] = field(default_factory=dict)

    def get(self, tenant_id: str) -> int:
        return self.versions.get(tenant_id, 1)

    def bump(self, tenant_id: str) -> int:
        new_ver = self.get(tenant_id) + 1
        self.versions[tenant_id] = new_ver
        return new_ver


class AuditLogger:
    """Collects redacted security decision events (content_redacted=True)."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def record(
        self,
        event: str,
        tenant_id: str,
        user_id: str,
        decision: str,
        reason: str,
        doc_id: str | None = None,
        workspace_id: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        entry: dict[str, Any] = {
            "ts_utc": datetime.now(timezone.utc).isoformat(),
            "event": event,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "workspace_id": workspace_id or "",
            "doc_id": doc_id or "",
            "decision": decision,
            "reason": reason,
            "content_redacted": True,
        }
        if extra:
            entry.update(extra)
        self.events.append(entry)


class ScopedRagCache:
    """In-memory RAG cache keyed strictly by (tenant_id, user_id, acl_version, workspace_id, query)."""

    def __init__(self, acl_versions: AclVersionStore) -> None:
        self._acl_versions = acl_versions
        self._store: dict[str, dict[str, Any]] = {}

    def _key(self, acl: AccessContext, workspace_id: str, query: str) -> str:
        ver = self._acl_versions.get(acl.tenant_id)
        raw = f"{acl.tenant_id}|{acl.user_id}|v{ver}|{workspace_id}|{query.strip().lower()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def put(self, acl: AccessContext, workspace_id: str, query: str, payload: dict[str, Any]) -> str:
        k = self._key(acl, workspace_id, query)
        self._store[k] = dict(payload)
        return k

    def get(self, acl: AccessContext, workspace_id: str, query: str) -> dict[str, Any] | None:
        k = self._key(acl, workspace_id, query)
        return self._store.get(k)


class SignedUrlService:
    """Short-TTL HMAC-SHA256 signed URL token service with live DB ACL re-verification."""

    def __init__(self, acl_versions: AclVersionStore, secret: bytes | None = None) -> None:
        self._acl_versions = acl_versions
        # Ephemeral per-process secret; never hardcoded or written to disk.
        self._secret = secret or secrets.token_bytes(32)

    def _sign(self, body_b64: str) -> str:
        sig = hmac.new(self._secret, body_b64.encode("ascii"), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")

    def issue(self, acl: AccessContext, doc_id: str, ttl_seconds: int = 60, now_ts: float | None = None) -> str:
        now = time.time() if now_ts is None else now_ts
        payload = {
            "doc_id": doc_id,
            "tenant_id": acl.tenant_id,
            "user_id": acl.user_id,
            "acl_ver": self._acl_versions.get(acl.tenant_id),
            "exp": int(now + ttl_seconds),
        }
        body_b64 = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii").rstrip("=")
        sig = self._sign(body_b64)
        return f"https://docs.local/signed/{body_b64}.{sig}"

    def verify_and_fetch_doc(
        self,
        conn: psycopg.Connection,
        url: str,
        caller: AccessContext,
        audit: AuditLogger,
        now_ts: float | None = None,
    ) -> tuple[bool, str, dict[str, Any] | None]:
        now = time.time() if now_ts is None else now_ts
        prefix = "https://docs.local/signed/"
        if not url.startswith(prefix):
            audit.record("signed_url", caller.tenant_id, caller.user_id, "DENY", "invalid_url_format")
            return False, "invalid_url_format", None
        token = url[len(prefix):]
        if "." not in token:
            audit.record("signed_url", caller.tenant_id, caller.user_id, "DENY", "malformed_token")
            return False, "malformed_token", None
        body_b64, sig = token.split(".", 1)
        expected_sig = self._sign(body_b64)
        if not hmac.compare_digest(sig, expected_sig):
            audit.record("signed_url", caller.tenant_id, caller.user_id, "DENY", "bad_signature")
            return False, "bad_signature", None

        padded = body_b64 + "=" * (-len(body_b64) % 4)
        try:
            payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        except Exception:
            audit.record("signed_url", caller.tenant_id, caller.user_id, "DENY", "corrupt_payload")
            return False, "corrupt_payload", None

        doc_id = str(payload.get("doc_id", ""))
        if int(payload.get("exp", 0)) < int(now):
            audit.record("signed_url", caller.tenant_id, caller.user_id, "DENY", "expired", doc_id=doc_id)
            return False, "expired", None
        if payload.get("tenant_id") != caller.tenant_id or payload.get("user_id") != caller.user_id:
            audit.record("signed_url", caller.tenant_id, caller.user_id, "DENY", "caller_mismatch", doc_id=doc_id)
            return False, "caller_mismatch", None
        if int(payload.get("acl_ver", -1)) != self._acl_versions.get(caller.tenant_id):
            audit.record("signed_url", caller.tenant_id, caller.user_id, "DENY", "stale_acl_version", doc_id=doc_id)
            return False, "stale_acl_version", None

        # Live DB ACL + revocation re-check
        allowed, row = fetch_chunk_authorized(conn, doc_id, caller)
        if not allowed:
            audit.record("signed_url", caller.tenant_id, caller.user_id, "DENY", "revoked_or_forbidden", doc_id=doc_id)
            return False, "revoked_or_forbidden", None
        audit.record("signed_url", caller.tenant_id, caller.user_id, "ALLOW", "valid", doc_id=doc_id)
        return True, "valid", row


def fetch_chunk_authorized(
    conn: psycopg.Connection,
    doc_id: str,
    acl: AccessContext,
) -> tuple[bool, dict[str, Any] | None]:
    """Fetch document chunk only if caller satisfies tenant, revocation, and visibility ACL."""
    with conn.cursor() as cur:
        if acl.is_admin:
            cur.execute(
                """
                SELECT c.chunk_id, c.doc_id, c.page, c.content, c.tenant_id, c.owner_id, c.visibility
                FROM chunks c
                WHERE c.doc_id = %s
                  AND c.tenant_id = %s
                  AND c.revoked_at IS NULL
                LIMIT 1;
                """,
                (doc_id, acl.tenant_id),
            )
        else:
            cur.execute(
                """
                SELECT c.chunk_id, c.doc_id, c.page, c.content, c.tenant_id, c.owner_id, c.visibility
                FROM chunks c
                WHERE c.doc_id = %s
                  AND c.tenant_id = %s
                  AND c.revoked_at IS NULL
                  AND (
                      c.visibility = 'tenant'
                      OR c.owner_id = %s
                      OR (c.visibility = 'shared' AND %s = ANY(c.shared_with))
                  )
                LIMIT 1;
                """,
                (doc_id, acl.tenant_id, acl.user_id, acl.user_id),
            )
        row = cur.fetchone()
    conn.rollback()
    return (row is not None), row


def revoke_document_access(
    conn: psycopg.Connection,
    doc_id: str,
    tenant_id: str,
    actor: AccessContext,
    acl_versions: AclVersionStore,
    audit: AuditLogger,
) -> None:
    """Immediately revoke document access in PostgreSQL and bump tenant ACL version."""
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE documents SET revoked_at = NOW() WHERE doc_id = %s AND tenant_id = %s;",
            (doc_id, tenant_id),
        )
        cur.execute(
            "UPDATE chunks SET revoked_at = NOW() WHERE doc_id = %s AND tenant_id = %s;",
            (doc_id, tenant_id),
        )
    conn.commit()
    new_ver = acl_versions.bump(tenant_id)
    audit.record(
        "acl_revoke",
        actor.tenant_id,
        actor.user_id,
        "ALLOW",
        "document_revoked",
        doc_id=doc_id,
        extra={"new_acl_version": new_ver},
    )


def unshare_user_from_document(
    conn: psycopg.Connection,
    doc_id: str,
    tenant_id: str,
    target_user_id: str,
    actor: AccessContext,
    acl_versions: AclVersionStore,
    audit: AuditLogger,
) -> None:
    """Remove a single user from shared_with and bump tenant ACL version."""
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE documents SET shared_with = array_remove(shared_with, %s) WHERE doc_id = %s AND tenant_id = %s;",
            (target_user_id, doc_id, tenant_id),
        )
        cur.execute(
            "UPDATE chunks SET shared_with = array_remove(shared_with, %s) WHERE doc_id = %s AND tenant_id = %s;",
            (target_user_id, doc_id, tenant_id),
        )
    conn.commit()
    new_ver = acl_versions.bump(tenant_id)
    audit.record(
        "acl_unshare",
        actor.tenant_id,
        actor.user_id,
        "ALLOW",
        f"removed_share:{target_user_id}",
        doc_id=doc_id,
        extra={"new_acl_version": new_ver},
    )
