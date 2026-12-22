"""Database helpers: connections, transactions, migration, C01 retry substitute.

C01 substitute (explicit limit): there is no message broker or distributed
transaction. Every mutating service call is ONE PostgreSQL READ COMMITTED
transaction executed through `run_tx`, which retries a bounded number of times
on serialization failure / deadlock / lock-not-available. Correctness under
concurrency comes from row locks, unique indexes and CHECK constraints in the
schema, not from the retry loop.
"""

from __future__ import annotations

import os
import pathlib
import random
import time
from typing import Any, Callable

import psycopg2
import psycopg2.extras
import psycopg2.errors

# Adapt Python uuid.UUID values to PostgreSQL uuid columns (psycopg2 default
# cannot adapt UUID objects).
psycopg2.extras.register_uuid()

SCHEMA_DIR = pathlib.Path(__file__).resolve().parent / "schema"
DEFAULT_DSN = "postgresql://c03:c03_local_only@localhost:5432/c03"
SCHEMA_LOCK_KEY = 0x433033  # advisory lock id for migrations (c03)

RETRYABLE = (
    psycopg2.errors.SerializationFailure,
    psycopg2.errors.DeadlockDetected,
    psycopg2.errors.LockNotAvailable,
)


def dsn() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DSN)


def connect(dsn_override: str | None = None) -> psycopg2.extensions.connection:
    conn = psycopg2.connect(dsn_override or dsn())
    conn.autocommit = False
    return conn


def cursor(conn) -> psycopg2.extras.RealDictCursor:
    return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)


def run_tx(fn: Callable[[Any], Any], *, max_attempts: int = 4, dsn_override: str | None = None) -> Any:
    """Run fn(cur) inside one transaction, committing on success.

    Retries only on retryable concurrency errors (C01 substitute, explicit).
    Any other exception rolls back and propagates.
    """
    attempt = 0
    while True:
        attempt += 1
        conn = connect(dsn_override)
        try:
            with cursor(conn) as cur:
                result = fn(cur)
            conn.commit()
            return result
        except RETRYABLE:
            conn.rollback()
            if attempt >= max_attempts:
                raise
            time.sleep(random.uniform(0.01, 0.05) * attempt)
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()


def apply_sql_file(conn, path: pathlib.Path) -> None:
    sql = path.read_text(encoding="utf-8")
    with cursor(conn) as cur:
        cur.execute(sql)
    conn.commit()


def migrate(reset: bool = False, dsn_override: str | None = None) -> list[str]:
    """Apply schema migrations and refresh the idempotent synthetic seed.

    `reset=True` drops and recreates the public schema first. Only ever used
    against the C03-only database (never shared).
    """
    applied: list[str] = []
    conn = connect(dsn_override)
    try:
        with cursor(conn) as cur:
            cur.execute("SELECT pg_advisory_lock(%s)", (SCHEMA_LOCK_KEY,))
            conn.commit()
            if reset:
                cur.execute("DROP SCHEMA IF EXISTS public CASCADE")
                cur.execute("CREATE SCHEMA public")
                conn.commit()
            cur.execute("SELECT to_regclass('public.schema_migrations') AS t")
            has_migrations = cur.fetchone()["t"] is not None
            conn.commit()
        if not has_migrations:
            apply_sql_file(conn, SCHEMA_DIR / "001_init.sql")
            applied.append("001_init")
        apply_sql_file(conn, SCHEMA_DIR / "002_seed.sql")
        applied.append("002_seed")
        for version in ("003_debt_actor", "004_sandbox", "005_sandbox_refund"):
            with cursor(conn) as cur:
                cur.execute("SELECT 1 FROM schema_migrations WHERE version=%s", (version,))
                exists = cur.fetchone() is not None
                conn.commit()
            if not exists:
                apply_sql_file(conn, SCHEMA_DIR / f"{version}.sql")
                applied.append(version)
        return applied
    finally:
        try:
            with cursor(conn) as cur:
                cur.execute("SELECT pg_advisory_unlock(%s)", (SCHEMA_LOCK_KEY,))
            conn.commit()
        except Exception:
            pass
        conn.close()


def truncate_runtime_tables() -> None:
    """Test helper: clear runtime tables while keeping plan/offer seed data."""
    tables = [
        "audit_log", "debt_reminders", "debt_history", "debt_proofs", "debt_parties", "debts",
        "ai_usage_charges", "ai_usage_windows", "storage_objects", "seat_members",
        "org_entitlements", "recurring_consents", "revenue_entries", "refunds",
        "mock_provider_transactions", "invoices", "provider_events", "payment_confirmations",
        "subscription_events", "subscriptions", "payments", "app_actors", "app_orgs",
    ]
    def _do(cur):
        cur.execute("TRUNCATE TABLE " + ", ".join(tables) + " CASCADE")
        cur.execute("DELETE FROM offers WHERE code NOT IN ('launch_extended_10')")
        cur.execute("DELETE FROM plans WHERE code NOT IN ('base_standard','base_plus','extended_pro','extended_business')")
    run_tx(_do)
