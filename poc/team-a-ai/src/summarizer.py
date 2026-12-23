"""Structured summarization, map-reduce long-doc handling, and literature matrix engine (A05).

Supports two explicit modes (matching src/rag.py):
1. ``live_llm``: Calls Gemini or OpenAI REST API using ``LLM_API_KEY`` from ``.env``
   with structured JSON output to measure real latency, token usage, and cost.
2. ``extractive_local_baseline``: Deterministic section/keyword-guided extractive
   baseline with exact quote & page attribution when no ``LLM_API_KEY`` is set.
   Never fabricates live LLM latency or billing metrics.
"""
from __future__ import annotations

import csv
import json
import re
import time
import unicodedata
import urllib.request
from pathlib import Path
from typing import Any

from .config import Settings
from .rag import INDICATIVE_PRICING_PER_1M, approx_token_count

MATRIX_FIELDS: tuple[str, ...] = (
    "objective",
    "method",
    "dataset",
    "results",
    "limitations",
)

SUMMARY_FIELDS: tuple[str, ...] = (
    "objective",
    "method",
    "results",
    "limitations",
)

MISSING_LABEL = "MISSING"

AI_NOTICE = (
    "Nội dung do AI tổng hợp — chỉ mang tính tham khảo, cần kiểm chứng theo trích dẫn nguồn."
)

# Bilingual cue phrases for deterministic extractive baseline & section routing.
_FIELD_CUES: dict[str, tuple[str, ...]] = {
    "objective": (
        "objective", "goal", "aim", "purpose", "we propose", "this paper investigates",
        "mục tiêu", "đề xuất", "nhằm", "nghiên cứu này tập trung", "bài báo hướng tới",
    ),
    "method": (
        "method", "methodology", "approach", "architecture", "algorithm", "pipeline",
        "phương pháp", "kiến trúc", "thuật toán", "quy trình", "mô hình sử dụng",
    ),
    "dataset": (
        "dataset", "corpus", "benchmark", "participants", "samples", "setting",
        "tập dữ liệu", "dữ liệu thực nghiệm", "bộ dữ liệu", "mẫu thử", "bối cảnh",
    ),
    "results": (
        "result", "achieved", "outperforms", "accuracy", "f1", "recall", "latency", "findings",
        "kết quả", "đạt được", "độ chính xác", "độ trễ", "cải thiện", "ghi nhận",
    ),
    "limitations": (
        "limitation", "constraint", "drawback", "future work", "weakness", "threat to validity",
        "hạn chế", "giới hạn", "nhược điểm", "chưa hỗ trợ", "cần cải thiện", "hướng phát triển",
    ),
}

_STRUCTURED_SYSTEM_PROMPT = (
    "You are a strict academic summarization assistant. Extract ONLY factual content "
    "present in the provided document pages. Return a valid JSON object with keys: "
    + ", ".join(MATRIX_FIELDS)
    + ". Each key maps to an object {\"value\": string, \"page\": int|null, \"quote\": string}. "
    "If a field is NOT supported by the text, set value to \"MISSING\", page to null, and quote to \"\". "
    "Quotes MUST be verbatim excerpts from the provided page text."
)

_REDUCE_SYSTEM_PROMPT = (
    "You are a strict academic synthesis assistant performing the REDUCE step of map-reduce "
    "summarization. Merge the provided per-section JSON summaries into a single coherent JSON "
    "object with keys: "
    + ", ".join(MATRIX_FIELDS)
    + ". Preserve the exact best supporting \"page\" and verbatim \"quote\" from the map outputs. "
    "Never invent facts or citations. Use \"MISSING\" if all sections lack a field."
)


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text or "").strip()).lower()


def _estimate_cost(model_name: str, in_tok: int, out_tok: int) -> float:
    rates = INDICATIVE_PRICING_PER_1M.get(model_name, {"input": 0.15, "output": 0.60})
    return round((in_tok / 1_000_000) * rates["input"] + (out_tok / 1_000_000) * rates["output"], 6)


def _call_llm_json(
    settings: Settings,
    system_prompt: str,
    user_prompt: str,
    timeout_s: int = 60,
) -> tuple[dict[str, Any] | None, int, int, float, str | None]:
    """Call Gemini or OpenAI REST API requesting JSON output."""
    api_key = settings.llm_api_key.strip()
    provider = settings.llm_provider.strip().lower()
    model = settings.llm_model.strip()

    if not api_key:
        return None, 0, 0, 0.0, "missing_api_key"

    t0 = time.perf_counter()
    try:
        if provider == "gemini":
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent?key={api_key}"
            )
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": 0.0,
                    "responseMimeType": "application/json",
                },
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            text = body["candidates"][0]["content"]["parts"][0]["text"]
            usage = body.get("usageMetadata", {})
            in_tok = int(usage.get("promptTokenCount") or approx_token_count(system_prompt + user_prompt))
            out_tok = int(usage.get("candidatesTokenCount") or approx_token_count(text))
            return json.loads(text), in_tok, out_tok, elapsed_ms, None

        if provider == "openai":
            url = "https://api.openai.com/v1/chat/completions"
            payload = {
                "model": model,
                "temperature": 0.0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            text = body["choices"][0]["message"]["content"]
            usage = body.get("usage", {})
            in_tok = int(usage.get("prompt_tokens") or approx_token_count(system_prompt + user_prompt))
            out_tok = int(usage.get("completion_tokens") or approx_token_count(text))
            return json.loads(text), in_tok, out_tok, elapsed_ms, None

        return None, 0, 0, 0.0, f"unsupported_provider:{provider}"
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return None, 0, 0, elapsed_ms, f"{type(exc).__name__}: {exc}"


def _format_pages_for_prompt(pages: list[dict[str, Any]]) -> str:
    return "\n\n".join(f"[PAGE {p['page']}]\n{p['text']}" for p in pages)


def verify_evidence_quote(pages: list[dict[str, Any]], page: int | None, quote: str) -> tuple[bool, int, int]:
    """Verify verbatim quote exists in the referenced page and return (ok, offset_start, offset_end)."""
    if not quote or page is None:
        return False, -1, -1
    target_page = next((p for p in pages if int(p["page"]) == int(page)), None)
    if target_page is None:
        return False, -1, -1

    page_text = target_page.get("text", "")
    pos = page_text.find(quote)
    if pos >= 0:
        return True, pos, pos + len(quote)

    # Fallback normalized whitespace check (handles PDF line-wrap differences)
    norm_quote = _norm_ws(quote)
    norm_page = _norm_ws(page_text)
    if norm_quote and norm_quote in norm_page:
        return True, 0, len(quote)
    return False, -1, -1


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    return [p.strip() for p in parts if len(p.strip()) >= 12]


def _extract_fields_extractive(pages: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Deterministic bilingual extractive baseline using cue-phrase scoring."""
    extracted: dict[str, dict[str, Any]] = {}
    for field_name in MATRIX_FIELDS:
        cues = _FIELD_CUES[field_name]
        best_score = 0
        best_sent = ""
        best_page: int | None = None

        for p in pages:
            page_num = int(p["page"])
            for sent in _split_sentences(p.get("text", "")):
                low = sent.lower()
                # Exact labeled prefix (e.g., "Objective: ...") gets higher weight
                score = 0
                if low.startswith(f"{field_name}:") or low.startswith(f"{field_name} :"):
                    score += 5
                for cue in cues:
                    if cue in low:
                        score += 2 if len(cue.split()) > 1 else 1
                if score > best_score:
                    best_score = score
                    best_sent = sent
                    best_page = page_num

        if best_score > 0 and best_sent:
            extracted[field_name] = {
                "value": best_sent,
                "page": best_page,
                "quote": best_sent,
            }
        else:
            extracted[field_name] = {
                "value": MISSING_LABEL,
                "page": None,
                "quote": "",
            }
    return extracted


def _normalize_extracted_fields(
    doc_id: str,
    pages: list[dict[str, Any]],
    raw_fields: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    normalized: dict[str, dict[str, Any]] = {}
    for field_name in MATRIX_FIELDS:
        item = raw_fields.get(field_name) if isinstance(raw_fields, dict) else None
        if not isinstance(item, dict):
            normalized[field_name] = {
                "value": MISSING_LABEL,
                "status": MISSING_LABEL,
                "citation": None,
            }
            continue

        value = str(item.get("value") or "").strip()
        if not value or value.upper() == MISSING_LABEL:
            normalized[field_name] = {
                "value": MISSING_LABEL,
                "status": MISSING_LABEL,
                "citation": None,
            }
            continue

        page = item.get("page")
        quote = str(item.get("quote") or "").strip()
        verified, off_start, off_end = verify_evidence_quote(pages, page, quote)
        normalized[field_name] = {
            "value": value,
            "status": "OK",
            "citation": {
                "doc_id": doc_id,
                "page": int(page) if page is not None else None,
                "offset_start": off_start,
                "offset_end": off_end,
                "quote": quote,
                "verified_in_source": verified,
            },
        }
    return normalized


def summarize_document(
    doc: dict[str, Any],
    settings: Settings,
    mode: str = "extractive_local_baseline",
) -> dict[str, Any]:
    """Produce a structured summary with per-field verified citations (FR2-D05-06, FR2-D05-17)."""
    doc_id = str(doc["doc_id"])
    pages = doc.get("pages", [])
    t0 = time.perf_counter()

    in_tok = 0
    out_tok = 0
    cost_usd = 0.0
    error: str | None = None
    actual_mode = mode

    if mode == "live_llm":
        user_prompt = _format_pages_for_prompt(pages)
        raw, in_tok, out_tok, _llm_ms, error = _call_llm_json(
            settings, _STRUCTURED_SYSTEM_PROMPT, user_prompt
        )
        if raw is not None:
            fields = _normalize_extracted_fields(doc_id, pages, raw)
            cost_usd = _estimate_cost(settings.llm_model, in_tok, out_tok)
        else:
            raw_fallback = _extract_fields_extractive(pages)
            fields = _normalize_extracted_fields(doc_id, pages, raw_fallback)
            actual_mode = "extractive_local_baseline_fallback"
    else:
        raw_ext = _extract_fields_extractive(pages)
        fields = _normalize_extracted_fields(doc_id, pages, raw_ext)
        # Estimate tokens for cost projection only (0 USD actual spend in local baseline).
        in_tok = approx_token_count(_STRUCTURED_SYSTEM_PROMPT + _format_pages_for_prompt(pages))
        out_tok = approx_token_count(json.dumps(raw_ext, ensure_ascii=False))
        cost_usd = 0.0

    elapsed_s = round(time.perf_counter() - t0, 4)
    return {
        "doc_id": doc_id,
        "title": doc.get("title", doc_id),
        "language": doc.get("language", ""),
        "num_pages": len(pages),
        "mode": actual_mode,
        "ai_generated": True,
        "ai_notice": AI_NOTICE,
        "fields": fields,
        "elapsed_s": elapsed_s,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "estimated_cost_usd": cost_usd,
        "error": error,
    }


def split_pages_into_chunks(
    pages: list[dict[str, Any]],
    max_chunk_chars: int = 16000,
) -> list[dict[str, Any]]:
    """Group consecutive pages into bounded chunks for map-reduce summarization."""
    chunks: list[dict[str, Any]] = []
    current_pages: list[dict[str, Any]] = []
    current_chars = 0

    for p in pages:
        p_len = len(p.get("text", ""))
        if current_pages and (current_chars + p_len > max_chunk_chars):
            chunks.append(
                {
                    "section_id": f"part-{len(chunks) + 1:02d}",
                    "page_start": int(current_pages[0]["page"]),
                    "page_end": int(current_pages[-1]["page"]),
                    "char_count": current_chars,
                    "pages": current_pages,
                }
            )
            current_pages = []
            current_chars = 0
        current_pages.append(p)
        current_chars += p_len

    if current_pages:
        chunks.append(
            {
                "section_id": f"part-{len(chunks) + 1:02d}",
                "page_start": int(current_pages[0]["page"]),
                "page_end": int(current_pages[-1]["page"]),
                "char_count": current_chars,
                "pages": current_pages,
            }
        )
    return chunks


def summarize_long_document_map_reduce(
    doc: dict[str, Any],
    settings: Settings,
    mode: str = "extractive_local_baseline",
    max_chunk_chars: int = 16000,
) -> dict[str, Any]:
    """Hierarchical map-reduce summarization preserving per-section evidence (FR2-D05-17)."""
    doc_id = str(doc["doc_id"])
    pages = doc.get("pages", [])
    t0 = time.perf_counter()

    chunks = split_pages_into_chunks(pages, max_chunk_chars=max_chunk_chars)
    map_outputs: list[dict[str, Any]] = []
    section_evidence: list[dict[str, Any]] = []
    total_in_tok = 0
    total_out_tok = 0
    total_cost = 0.0

    # MAP phase: summarize each chunk independently while keeping page citations
    for ch in chunks:
        part_doc = {
            "doc_id": doc_id,
            "title": f"{doc.get('title', doc_id)} [{ch['section_id']}]",
            "language": doc.get("language", ""),
            "pages": ch["pages"],
        }
        part_res = summarize_document(part_doc, settings=settings, mode=mode)
        total_in_tok += part_res["input_tokens"]
        total_out_tok += part_res["output_tokens"]
        total_cost += part_res["estimated_cost_usd"]

        map_outputs.append(
            {
                "section_id": ch["section_id"],
                "page_start": ch["page_start"],
                "page_end": ch["page_end"],
                "char_count": ch["char_count"],
                "fields": part_res["fields"],
                "elapsed_s": part_res["elapsed_s"],
            }
        )
        for fname, fobj in part_res["fields"].items():
            if fobj.get("status") == "OK" and fobj.get("citation"):
                section_evidence.append(
                    {
                        "section_id": ch["section_id"],
                        "field": fname,
                        **fobj["citation"],
                    }
                )

    # REDUCE phase: merge intermediate structured summaries without losing evidence links
    merged_fields: dict[str, dict[str, Any]] = {}
    reduce_error: str | None = None
    if mode == "live_llm":
        compact_parts = [
            {
                "section_id": m["section_id"],
                "pages": f"{m['page_start']}-{m['page_end']}",
                "fields": {
                    k: {
                        "value": v["value"],
                        "page": v["citation"]["page"] if v.get("citation") else None,
                        "quote": v["citation"]["quote"] if v.get("citation") else "",
                    }
                    for k, v in m["fields"].items()
                },
            }
            for m in map_outputs
        ]
        raw_merged, r_in, r_out, _r_ms, reduce_error = _call_llm_json(
            settings,
            _REDUCE_SYSTEM_PROMPT,
            json.dumps(compact_parts, ensure_ascii=False, indent=2),
        )
        total_in_tok += r_in
        total_out_tok += r_out
        if raw_merged is not None:
            total_cost += _estimate_cost(settings.llm_model, r_in, r_out)
            merged_fields = _normalize_extracted_fields(doc_id, pages, raw_merged)

    if not merged_fields:
        # Deterministic reduce: keep first verified non-missing candidate per field
        for fname in MATRIX_FIELDS:
            chosen = next(
                (m["fields"][fname] for m in map_outputs if m["fields"][fname]["status"] == "OK"),
                {"value": MISSING_LABEL, "status": MISSING_LABEL, "citation": None},
            )
            merged_fields[fname] = chosen

    elapsed_s = round(time.perf_counter() - t0, 4)
    return {
        "doc_id": doc_id,
        "title": doc.get("title", doc_id),
        "strategy": "map_reduce_hierarchical",
        "mode": mode,
        "ai_generated": True,
        "ai_notice": AI_NOTICE,
        "total_pages": len(pages),
        "total_chars": sum(len(p.get("text", "")) for p in pages),
        "max_chunk_chars": max_chunk_chars,
        "num_parts": len(chunks),
        "final_summary_fields": merged_fields,
        "section_evidence_count": len(section_evidence),
        "section_evidence": section_evidence,
        "map_parts": map_outputs,
        "elapsed_s": elapsed_s,
        "total_input_tokens": total_in_tok,
        "total_output_tokens": total_out_tok,
        "total_estimated_cost_usd": round(total_cost, 6),
        "reduce_error": reduce_error,
    }


def build_literature_matrix(
    set_id: str,
    docs: list[dict[str, Any]],
    settings: Settings,
    mode: str = "extractive_local_baseline",
) -> dict[str, Any]:
    """Build a 5x5 (or N×5) literature matrix with per-cell citations (FR2-D05-18)."""
    t0 = time.perf_counter()
    rows: list[dict[str, Any]] = []
    total_in_tok = 0
    total_out_tok = 0
    total_cost = 0.0

    for doc in docs:
        summary = summarize_document(doc, settings=settings, mode=mode)
        total_in_tok += summary["input_tokens"]
        total_out_tok += summary["output_tokens"]
        total_cost += summary["estimated_cost_usd"]
        rows.append(
            {
                "doc_id": summary["doc_id"],
                "title": summary["title"],
                "language": summary["language"],
                "num_pages": summary["num_pages"],
                "cells": summary["fields"],
            }
        )

    elapsed_s = round(time.perf_counter() - t0, 4)
    return {
        "set_id": set_id,
        "mode": mode,
        "ai_generated": True,
        "ai_notice": AI_NOTICE,
        "depth_note": "Literature matrix bắt buộc theo GV-MSG/CTX-06; độ sâu cuối chờ GVHD xác nhận.",
        "fields": list(MATRIX_FIELDS),
        "num_docs": len(rows),
        "rows": rows,
        "elapsed_s": elapsed_s,
        "total_input_tokens": total_in_tok,
        "total_output_tokens": total_out_tok,
        "total_estimated_cost_usd": round(total_cost, 6),
    }


def export_matrix_csv(matrix: dict[str, Any], path: Path) -> None:
    """Export literature matrix to CSV with source citation columns (FR2-D06-07)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["doc_id", "title"]
    for f in MATRIX_FIELDS:
        fieldnames.extend([f, f"{f}_citation"])

    with path.open("w", encoding="utf-8-sig", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=fieldnames)
        writer.writeheader()
        for row in matrix.get("rows", []):
            out: dict[str, Any] = {"doc_id": row["doc_id"], "title": row["title"]}
            for f in MATRIX_FIELDS:
                cell = row["cells"].get(f, {})
                out[f] = cell.get("value", MISSING_LABEL)
                cit = cell.get("citation")
                if cit and cit.get("page") is not None:
                    out[f"{f}_citation"] = (
                        f"{cit['doc_id']}#p{cit['page']} "
                        f"(verified={cit.get('verified_in_source', False)})"
                    )
                else:
                    out[f"{f}_citation"] = MISSING_LABEL
            writer.writerow(out)


def _keyword_match(pred: str, gold_keywords: list[str]) -> bool:
    if not gold_keywords:
        return True
    low = _norm_ws(pred)
    return all(_norm_ws(kw) in low for kw in gold_keywords)


def score_matrix_against_gold(
    matrix: dict[str, Any],
    gold_by_doc: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Score matrix cells against gold labels (SLO-34: correct value + verified citation)."""
    per_field: dict[str, dict[str, int]] = {
        f: {"total": 0, "correct": 0, "cited_verified": 0, "missing_correct": 0}
        for f in MATRIX_FIELDS
    }
    total_cells = 0
    correct_cells = 0
    cited_verified_cells = 0

    for row in matrix.get("rows", []):
        doc_id = row["doc_id"]
        gold_doc = gold_by_doc.get(doc_id, {})
        for f in MATRIX_FIELDS:
            gold_cell = gold_doc.get(f)
            if not gold_cell:
                continue
            pred_cell = row["cells"].get(f, {})
            pred_val = pred_cell.get("value", MISSING_LABEL)
            pred_status = pred_cell.get("status", MISSING_LABEL)
            cit = pred_cell.get("citation")

            total_cells += 1
            per_field[f]["total"] += 1

            expected_missing = bool(gold_cell.get("is_missing", False))
            if expected_missing:
                ok = pred_status == MISSING_LABEL
                if ok:
                    per_field[f]["missing_correct"] += 1
                    per_field[f]["cited_verified"] += 1
                    cited_verified_cells += 1
            else:
                has_verified_cit = bool(cit and cit.get("verified_in_source"))
                if has_verified_cit:
                    per_field[f]["cited_verified"] += 1
                    cited_verified_cells += 1
                ok = (
                    pred_status == "OK"
                    and has_verified_cit
                    and _keyword_match(pred_val, gold_cell.get("keywords", []))
                )

            if ok:
                correct_cells += 1
                per_field[f]["correct"] += 1

    accuracy = round(correct_cells / total_cells, 4) if total_cells else 0.0
    cit_rate = round(cited_verified_cells / total_cells, 4) if total_cells else 0.0
    return {
        "total_cells": total_cells,
        "correct_cells": correct_cells,
        "field_accuracy": accuracy,
        "verified_citation_or_missing_rate": cit_rate,
        "per_field": per_field,
    }
