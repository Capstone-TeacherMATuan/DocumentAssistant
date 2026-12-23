"""Similarity and duplicate detection controls for A06.

Covers:
- File / library record deduplication (FR2-D02-11): SHA-256 hash, normalized DOI,
  and fuzzy metadata (title + first author + year).
- Verbatim / near-duplicate text matching (FR2-D05-15): Unicode normalization,
  word k-shingling, Jaccard and containment similarity.
- Semantic similarity candidate detection (FR2-D05-15): cosine similarity over
  dense embeddings (``LocalEmbedder``) with optional PostgreSQL ``pgvector`` HNSW
  and strict ACL pre-filtering (aligned with A03/C02).
- Versioned threshold configuration (FR2-D12-11) and reference-only report
  generation with disclaimer (FR2-D05-16, NFR-15).
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from typing import Any, Sequence

import numpy as np

from .search import AccessContext

SIMILARITY_DISCLAIMER = (
    "Kết quả chỉ mang tính tham khảo, không thay thế đánh giá của con người "
    "và không kết luận đạo văn. (Reference only — not a plagiarism verdict.)"
)

_DOI_PREFIX_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)
_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)


@dataclass(frozen=True)
class SimilarityConfig:
    """Versioned threshold configuration editable by Admin (FR2-D12-11)."""

    version: str = "a06-v1.0"
    shingle_k: int = 5
    verbatim_containment_threshold: float = 0.45
    verbatim_jaccard_threshold: float = 0.30
    semantic_threshold: float = 0.86
    min_match_words: int = 12
    window_words: int = 60
    window_stride_words: int = 45
    top_k_candidates: int = 3
    title_fuzzy_threshold: float = 0.88

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_sha256(data: bytes | str) -> str:
    """Return hex SHA-256 digest of file bytes or UTF-8 text."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(raw).hexdigest()


def normalize_doi(doi: str | None) -> str:
    """Normalize DOI string by stripping URL/prefix, whitespace, and casing."""
    if not doi:
        return ""
    cleaned = _DOI_PREFIX_RE.sub("", doi.strip())
    return cleaned.strip().rstrip(".").lower()


def normalize_text(text: str) -> str:
    """Unicode NFC normalize, lowercase, strip punctuation, and collapse whitespace."""
    nfc = unicodedata.normalize("NFC", text or "").lower()
    tokens = _WORD_RE.findall(nfc)
    return " ".join(tokens)


def tokenize_words(text: str) -> list[str]:
    """Extract normalized alphanumeric Unicode tokens (preserves Vietnamese diacritics)."""
    nfc = unicodedata.normalize("NFC", text or "").lower()
    return _WORD_RE.findall(nfc)


def build_shingles(tokens: Sequence[str], k: int = 5) -> set[tuple[str, ...]]:
    """Build set of k-word shingles from normalized tokens."""
    if not tokens:
        return set()
    if len(tokens) < k:
        return {tuple(tokens)}
    return {tuple(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def jaccard_similarity(a: set[tuple[str, ...]], b: set[tuple[str, ...]]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def containment_similarity(
    query_shingles: set[tuple[str, ...]],
    source_shingles: set[tuple[str, ...]],
) -> float:
    """Fraction of query shingles present in source shingles."""
    if not query_shingles or not source_shingles:
        return 0.0
    return len(query_shingles & source_shingles) / len(query_shingles)


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom <= 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def _first_author(authors: str) -> str:
    if not authors:
        return ""
    first = re.split(r"[;,]| and ", authors, maxsplit=1)[0]
    return normalize_text(first)


def detect_file_duplicates(
    candidate: dict[str, Any],
    existing_records: Sequence[dict[str, Any]],
    config: SimilarityConfig | None = None,
) -> dict[str, Any]:
    """Detect duplicate file or library metadata records (FR2-D02-11).

    Checks in priority order: exact SHA-256 hash -> normalized DOI -> fuzzy
    (title + first author + year).
    """
    cfg = config or SimilarityConfig()
    cand_hash = (candidate.get("sha256") or "").strip().lower()
    cand_doi = normalize_doi(candidate.get("doi"))
    cand_title = normalize_text(candidate.get("title", ""))
    cand_author = _first_author(candidate.get("authors", ""))
    cand_year = candidate.get("year")

    matches: list[dict[str, Any]] = []
    for rec in existing_records:
        rec_id = rec.get("doc_id", "")
        rec_hash = (rec.get("sha256") or "").strip().lower()
        if cand_hash and rec_hash and cand_hash == rec_hash:
            matches.append({"doc_id": rec_id, "reason": "sha256_exact", "score": 1.0})
            continue

        rec_doi = normalize_doi(rec.get("doi"))
        if cand_doi and rec_doi and cand_doi == rec_doi:
            matches.append({"doc_id": rec_id, "reason": "doi_exact", "score": 1.0})
            continue

        rec_title = normalize_text(rec.get("title", ""))
        if cand_title and rec_title:
            title_ratio = SequenceMatcher(None, cand_title, rec_title).ratio()
            same_year = (cand_year is not None and rec.get("year") == cand_year)
            rec_author = _first_author(rec.get("authors", ""))
            same_author = bool(cand_author and rec_author and cand_author == rec_author)
            if title_ratio >= cfg.title_fuzzy_threshold and (same_year or same_author):
                matches.append(
                    {
                        "doc_id": rec_id,
                        "reason": "metadata_fuzzy",
                        "score": round(title_ratio, 4),
                    }
                )

    return {
        "candidate_id": candidate.get("doc_id", ""),
        "is_duplicate": bool(matches),
        "matches": matches,
        "config_version": cfg.version,
    }


def classify_pair(
    text_a: str,
    text_b: str,
    config: SimilarityConfig | None = None,
    vec_a: np.ndarray | None = None,
    vec_b: np.ndarray | None = None,
) -> dict[str, Any]:
    """Score and classify a single pair of passages as exact / paraphrase / none."""
    cfg = config or SimilarityConfig()
    toks_a = tokenize_words(text_a)
    toks_b = tokenize_words(text_b)
    sh_a = build_shingles(toks_a, k=cfg.shingle_k)
    sh_b = build_shingles(toks_b, k=cfg.shingle_k)

    jac = jaccard_similarity(sh_a, sh_b)
    cont_ab = containment_similarity(sh_a, sh_b)
    cont_ba = containment_similarity(sh_b, sh_a)
    cont = max(cont_ab, cont_ba)

    sem = cosine_similarity(vec_a, vec_b) if (vec_a is not None and vec_b is not None) else 0.0

    is_verbatim = (
        cont >= cfg.verbatim_containment_threshold or jac >= cfg.verbatim_jaccard_threshold
    )
    is_semantic = sem >= cfg.semantic_threshold

    if is_verbatim:
        pred_type = "exact"
        is_dup = True
    elif is_semantic:
        pred_type = "paraphrase"
        is_dup = True
    else:
        pred_type = "none"
        is_dup = False

    return {
        "predicted_type": pred_type,
        "predicted_is_duplicate": is_dup,
        "jaccard_score": round(jac, 4),
        "containment_score": round(cont, 4),
        "semantic_score": round(sem, 4),
    }


def compute_confusion_matrix(
    y_true: Sequence[bool],
    y_pred: Sequence[bool],
) -> dict[str, Any]:
    """Compute binary TP/FP/TN/FN, Precision, Recall, F1, and Accuracy."""
    tp = fp = tn = fn = 0
    for truth, pred in zip(y_true, y_pred):
        if truth and pred:
            tp += 1
        elif (not truth) and pred:
            fp += 1
        elif (not truth) and (not pred):
            tn += 1
        else:
            fn += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    total = tp + fp + tn + fn
    accuracy = (tp + tn) / total if total > 0 else 0.0

    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "accuracy": round(accuracy, 4),
    }


def split_into_windows(
    text: str,
    window_words: int = 60,
    stride_words: int = 45,
) -> list[dict[str, Any]]:
    """Split draft text into overlapping word windows preserving character offsets."""
    matches = list(re.finditer(r"\S+", text or ""))
    if not matches:
        return []

    windows: list[dict[str, Any]] = []
    idx = 0
    n = len(matches)
    while idx < n:
        end_idx = min(idx + window_words, n)
        char_start = matches[idx].start()
        char_end = matches[end_idx - 1].end()
        excerpt = text[char_start:char_end]
        windows.append(
            {
                "window_id": len(windows),
                "word_start": idx,
                "word_end": end_idx,
                "char_start": char_start,
                "char_end": char_end,
                "word_count": end_idx - idx,
                "text": excerpt,
            }
        )
        if end_idx >= n:
            break
        idx += max(stride_words, 1)
    return windows


def _acl_sql_clause(acl: AccessContext) -> tuple[str, list[Any]]:
    if acl.is_admin:
        return "c.tenant_id = %s AND c.revoked_at IS NULL", [acl.tenant_id]
    return (
        """
        c.tenant_id = %s
        AND c.revoked_at IS NULL
        AND (
            c.visibility = 'tenant'
            OR c.owner_id = %s
            OR (c.visibility = 'shared' AND %s = ANY(c.shared_with))
        )
        """,
        [acl.tenant_id, acl.user_id, acl.user_id],
    )


def search_candidates_pgvector(
    conn: Any,
    query_vec: np.ndarray,
    acl: AccessContext,
    top_k: int = 3,
) -> list[dict[str, Any]]:
    """Fetch top-k nearest chunks under strict ACL pre-filtering (PostgreSQL pgvector)."""
    acl_sql, acl_params = _acl_sql_clause(acl)
    sql = f"""
        SELECT
            c.chunk_id,
            c.doc_id,
            c.page,
            c.offset_start,
            c.offset_end,
            c.content,
            1.0 - (c.embedding <=> %s) AS semantic_score
        FROM chunks c
        WHERE {acl_sql}
          AND c.embedding IS NOT NULL
        ORDER BY c.embedding <=> %s
        LIMIT %s;
    """
    params = [query_vec, *acl_params, query_vec, top_k]
    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = list(cur.fetchall())
    conn.rollback()
    return rows


def check_draft_similarity(
    draft_id: str,
    draft_text: str,
    window_vectors: np.ndarray,
    candidate_fn: Any,
    config: SimilarityConfig | None = None,
    corpus_size: int = 0,
    backend_name: str = "pgvector_hnsw",
) -> dict[str, Any]:
    """Compare a draft against authorized corpus chunks and build a reference-only report.

    ``candidate_fn(window_idx, query_vec, top_k)`` must return authorized candidate rows
    containing ``doc_id``, ``page``, ``offset_start``, ``offset_end``, ``content``,
    and ``semantic_score``.
    """
    cfg = config or SimilarityConfig()
    windows = split_into_windows(
        draft_text,
        window_words=cfg.window_words,
        stride_words=cfg.window_stride_words,
    )
    total_words = len(re.findall(r"\S+", draft_text or ""))
    matched_word_indices: set[int] = set()
    verbatim_word_indices: set[int] = set()
    semantic_word_indices: set[int] = set()

    matched_segments: list[dict[str, Any]] = []
    source_words: dict[str, set[int]] = {}

    for w in windows:
        if w["word_count"] < cfg.min_match_words:
            continue
        w_toks = tokenize_words(w["text"])
        w_sh = build_shingles(w_toks, k=cfg.shingle_k)
        q_vec = window_vectors[w["window_id"]]

        candidates = candidate_fn(w["window_id"], q_vec, cfg.top_k_candidates)
        best_hit: dict[str, Any] | None = None
        best_rank_score = -1.0

        for cand in candidates:
            c_toks = tokenize_words(cand.get("content", ""))
            c_sh = build_shingles(c_toks, k=cfg.shingle_k)
            cont = containment_similarity(w_sh, c_sh)
            jac = jaccard_similarity(w_sh, c_sh)
            sem = float(cand.get("semantic_score", 0.0))

            is_verbatim = (
                cont >= cfg.verbatim_containment_threshold
                or jac >= cfg.verbatim_jaccard_threshold
            )
            is_semantic = sem >= cfg.semantic_threshold

            if not (is_verbatim or is_semantic):
                continue

            match_type = "verbatim" if is_verbatim else "semantic_candidate"
            rank_score = (1.0 + cont) if is_verbatim else sem
            if rank_score > best_rank_score:
                best_rank_score = rank_score
                best_hit = {
                    "window_id": w["window_id"],
                    "draft_char_start": w["char_start"],
                    "draft_char_end": w["char_end"],
                    "draft_word_start": w["word_start"],
                    "draft_word_end": w["word_end"],
                    "draft_excerpt": w["text"][:220],
                    "match_type": match_type,
                    "containment_score": round(cont, 4),
                    "jaccard_score": round(jac, 4),
                    "semantic_score": round(sem, 4),
                    "source_doc_id": cand.get("doc_id", ""),
                    "source_page": int(cand.get("page", 1)),
                    "source_offset_start": int(cand.get("offset_start", 0)),
                    "source_offset_end": int(cand.get("offset_end", 0)),
                    "source_excerpt": (cand.get("content") or "")[:220],
                }

        if best_hit is not None:
            matched_segments.append(best_hit)
            idx_range = range(w["word_start"], w["word_end"])
            matched_word_indices.update(idx_range)
            if best_hit["match_type"] == "verbatim":
                verbatim_word_indices.update(idx_range)
            else:
                semantic_word_indices.update(idx_range)
            source_words.setdefault(best_hit["source_doc_id"], set()).update(idx_range)

    denom = max(total_words, 1)
    overall_pct = round(100.0 * len(matched_word_indices) / denom, 2)
    verbatim_pct = round(100.0 * len(verbatim_word_indices) / denom, 2)
    semantic_pct = round(100.0 * len(semantic_word_indices - verbatim_word_indices) / denom, 2)

    source_breakdown = sorted(
        [
            {
                "source_doc_id": doc_id,
                "matched_words": len(words),
                "similarity_percent": round(100.0 * len(words) / denom, 2),
            }
            for doc_id, words in source_words.items()
        ],
        key=lambda x: x["matched_words"],
        reverse=True,
    )

    return {
        "draft_id": draft_id,
        "ai_generated": True,
        "disclaimer": SIMILARITY_DISCLAIMER,
        "backend": backend_name,
        "corpus_size": corpus_size,
        "config": cfg.to_dict(),
        "formula": "overall_similarity_percent = unique_matched_draft_words / total_draft_words * 100",
        "total_words": total_words,
        "matched_words": len(matched_word_indices),
        "overall_similarity_percent": overall_pct,
        "verbatim_similarity_percent": verbatim_pct,
        "semantic_candidate_percent": semantic_pct,
        "source_breakdown": source_breakdown,
        "matched_segments": matched_segments,
    }
