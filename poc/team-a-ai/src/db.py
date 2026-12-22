"""PostgreSQL + pgvector database helper shared by A04, A02, and A03."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from .config import Settings, get_settings

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def connect(settings: Settings | None = None, register_vec: bool = True) -> psycopg.Connection:
    cfg = settings or get_settings()
    conn = psycopg.connect(cfg.dsn, row_factory=dict_row, autocommit=False)
    if register_vec:
        register_vector(conn)
    return conn


def init_schema(settings: Settings | None = None) -> None:
    cfg = settings or get_settings()
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with connect(cfg, register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()


def truncate_all(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute("TRUNCATE TABLE chunks, documents RESTART IDENTITY CASCADE;")
    conn.commit()


def insert_documents(conn: psycopg.Connection, docs: Sequence[dict]) -> int:
    sql = """
        INSERT INTO documents (
            doc_id, title, authors, year, venue, language, topic, abstract,
            tenant_id, owner_id, visibility, shared_with, revoked_at, source_type
        ) VALUES (
            %(doc_id)s, %(title)s, %(authors)s, %(year)s, %(venue)s, %(language)s,
            %(topic)s, %(abstract)s, %(tenant_id)s, %(owner_id)s, %(visibility)s,
            %(shared_with)s, %(revoked_at)s, %(source_type)s
        )
        ON CONFLICT (doc_id) DO UPDATE SET
            title = EXCLUDED.title,
            authors = EXCLUDED.authors,
            year = EXCLUDED.year,
            venue = EXCLUDED.venue,
            language = EXCLUDED.language,
            topic = EXCLUDED.topic,
            abstract = EXCLUDED.abstract,
            tenant_id = EXCLUDED.tenant_id,
            owner_id = EXCLUDED.owner_id,
            visibility = EXCLUDED.visibility,
            shared_with = EXCLUDED.shared_with,
            revoked_at = EXCLUDED.revoked_at,
            source_type = EXCLUDED.source_type;
    """
    with conn.cursor() as cur:
        cur.executemany(sql, docs)
    conn.commit()
    return len(docs)


def insert_chunks(conn: psycopg.Connection, chunks: Iterable[dict], batch_size: int = 500) -> int:
    sql = """
        INSERT INTO chunks (
            chunk_id, doc_id, page, offset_start, offset_end, content, embedding,
            tenant_id, owner_id, visibility, shared_with, revoked_at
        ) VALUES (
            %(chunk_id)s, %(doc_id)s, %(page)s, %(offset_start)s, %(offset_end)s,
            %(content)s, %(embedding)s, %(tenant_id)s, %(owner_id)s, %(visibility)s,
            %(shared_with)s, %(revoked_at)s
        )
        ON CONFLICT (chunk_id) DO UPDATE SET
            content = EXCLUDED.content,
            embedding = EXCLUDED.embedding,
            tenant_id = EXCLUDED.tenant_id,
            owner_id = EXCLUDED.owner_id,
            visibility = EXCLUDED.visibility,
            shared_with = EXCLUDED.shared_with,
            revoked_at = EXCLUDED.revoked_at;
    """
    total = 0
    buf: list[dict] = []
    with conn.cursor() as cur:
        for row in chunks:
            buf.append(row)
            if len(buf) >= batch_size:
                cur.executemany(sql, buf)
                total += len(buf)
                buf.clear()
        if buf:
            cur.executemany(sql, buf)
            total += len(buf)
    conn.commit()
    return total
