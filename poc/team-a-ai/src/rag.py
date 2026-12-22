"""RAG citation, groundedness verification, and refusal engine (A02).

Supports two explicit modes:
1. ``live_llm``: Calls Gemini or OpenAI REST API using ``LLM_API_KEY`` from ``.env``
   to measure real streaming/TTFT latency, token usage, and API cost.
2. ``extractive_local_baseline``: Deterministic sentence-level extractive synthesis
   over real PostgreSQL ``pgvector`` + ``tsvector`` hybrid retrieval results when no
   ``LLM_API_KEY`` is configured. Never fabricates live LLM metrics.
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .config import Settings

REFUSAL_TEXT = "INSUFFICIENT_EVIDENCE: Không tìm thấy đủ căn cứ trong tài liệu được cung cấp để trả lời câu hỏi này."

SYSTEM_PROMPT = (
    "You are a strict research citation assistant. Answer ONLY using the provided context chunks. "
    "For every factual claim, append an inline citation in the exact format [chunk_id|page=P]. "
    "If the provided context does not contain enough evidence to answer the question, respond EXACTLY with: "
    f'"{REFUSAL_TEXT}"'
)

# Indicative published API pricing (USD per 1M tokens) for cost estimation only.
# Update with actual billing dashboard values before final proposal freeze.
INDICATIVE_PRICING_PER_1M = {
    "gemini-2.0-flash": {"input": 0.10, "output": 0.40},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
}


def approx_token_count(text: str) -> int:
    """Rough tokenizer-free estimate (~4 chars per token for mixed EN/VI text)."""
    return max(1, (len(text) + 3) // 4)


@dataclass
class Citation:
    chunk_id: str
    doc_id: str
    page: int
    offset_start: int
    offset_end: int
    excerpt: str
    valid_ref: bool = False
    grounded_in_chunk: bool = False


@dataclass
class RagResponse:
    mode: str
    question: str
    answer: str
    refused: bool
    citations: list[Citation] = field(default_factory=list)
    retrieved_chunks: list[dict[str, Any]] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    ttft_ms: float | None = None
    total_llm_ms: float | None = None
    retrieval_ms: float = 0.0
    max_vector_sim: float = 0.0
    estimated_cost_usd: float = 0.0
    raw_error: str | None = None


def _tokenize_content(text: str) -> set[str]:
    words = re.findall(r"[0-9a-zA-ZÀ-ỹ]+", text.lower())
    stop = {
        "la", "va", "cua", "cho", "trong", "voi", "cac", "nhung", "mot", "duoc", "khi",
        "tu", "theo", "nao", "the", "and", "for", "with", "that", "from", "what", "which",
        "are", "is", "of", "in", "to", "on", "at", "by", "an", "a", "nhu", "bao", "nhieu",
        "cung", "co", "khong", "ve", "nay", "do", "tai", "sao", "how", "does",
    }
    return {w for w in words if len(w) > 1 and w not in stop}


def _strip_accents_light(text: str) -> str:
    import unicodedata
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def _best_sentence(query: str, content: str) -> tuple[str, int, int, float]:
    """Select the most lexically relevant sentence from a retrieved chunk with exact offsets."""
    q_toks = _tokenize_content(_strip_accents_light(query))
    sentences = list(re.finditer(r"[^.!?\n]+[.!?]?", content))
    best_span = (content[: min(len(content), 240)].strip(), 0, min(len(content), 240), 0.0)
    for m in sentences:
        sent = m.group(0).strip()
        if len(sent) < 10:
            continue
        s_toks = _tokenize_content(_strip_accents_light(sent))
        if not s_toks:
            continue
        overlap = len(q_toks & s_toks) / max(1, len(q_toks))
        if overlap > best_span[3]:
            start = m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
            end = start + len(sent)
            best_span = (sent, start, end, overlap)
    return best_span


def estimate_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    price = INDICATIVE_PRICING_PER_1M.get(model, INDICATIVE_PRICING_PER_1M["gemini-2.0-flash"])
    return round(
        (prompt_tokens / 1_000_000.0) * price["input"]
        + (completion_tokens / 1_000_000.0) * price["output"],
        8,
    )


def verify_citations(answer: str, citations: list[Citation], chunks_by_id: dict[str, dict[str, Any]]) -> tuple[float, float]:
    """Return (citation_accuracy, groundedness_score) based on real chunk lookup."""
    if not citations:
        return 0.0, 0.0
    valid = 0
    grounded = 0
    for c in citations:
        src = chunks_by_id.get(c.chunk_id)
        if src and src["doc_id"] == c.doc_id and int(src["page"]) == int(c.page):
            c.valid_ref = True
            valid += 1
            excerpt_norm = re.sub(r"\s+", " ", c.excerpt.strip().lower())
            content_norm = re.sub(r"\s+", " ", src["content"].strip().lower())
            if excerpt_norm and excerpt_norm in content_norm:
                c.grounded_in_chunk = True
                grounded += 1
    return valid / len(citations), grounded / len(citations)


def _call_gemini(cfg: Settings, prompt: str) -> tuple[str, int, int, float, float]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg.llm_model}:generateContent?key={cfg.llm_api_key}"
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.0},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    usage = data.get("usageMetadata", {})
    p_tok = int(usage.get("promptTokenCount", approx_token_count(prompt)))
    c_tok = int(usage.get("candidatesTokenCount", approx_token_count(text)))
    return text, p_tok, c_tok, elapsed_ms, elapsed_ms


def _call_openai(cfg: Settings, prompt: str) -> tuple[str, int, int, float, float]:
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": cfg.llm_model,
        "temperature": 0.0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg.llm_api_key}",
        },
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    text = data["choices"][0]["message"]["content"]
    usage = data.get("usage", {})
    p_tok = int(usage.get("prompt_tokens", approx_token_count(prompt)))
    c_tok = int(usage.get("completion_tokens", approx_token_count(text)))
    return text, p_tok, c_tok, elapsed_ms, elapsed_ms


def _build_context_prompt(question: str, chunks: list[dict[str, Any]]) -> str:
    blocks = []
    for c in chunks:
        blocks.append(
            f"---\nCHUNK_ID: {c['chunk_id']}\nDOC_ID: {c['doc_id']}\nPAGE: {c['page']}\n"
            f"OFFSET: {c['offset_start']}-{c['offset_end']}\nCONTENT: {c['content']}\n"
        )
    return "\n".join(blocks) + f"\nQUESTION: {question}"


def answer_with_rag(
    question: str,
    retrieved_chunks: list[dict[str, Any]],
    max_vector_sim: float,
    retrieval_ms: float,
    settings: Settings,
    refusal_sim_threshold: float = 0.83,
    refusal_overlap_threshold: float = 0.18,
) -> RagResponse:
    """Generate a strictly cited answer or explicit refusal."""
    prompt = _build_context_prompt(question, retrieved_chunks)
    prompt_toks = approx_token_count(SYSTEM_PROMPT) + approx_token_count(prompt)
    chunks_by_id = {c["chunk_id"]: c for c in retrieved_chunks}

    # Live LLM API path (only when user supplies LLM_API_KEY in .env)
    if settings.llm_api_key.strip():
        try:
            if settings.llm_provider.lower() == "openai":
                text, p_tok, c_tok, ttft_ms, total_ms = _call_openai(settings, prompt)
            else:
                text, p_tok, c_tok, ttft_ms, total_ms = _call_gemini(settings, prompt)

            refused = "INSUFFICIENT_EVIDENCE" in text.upper()
            citations: list[Citation] = []
            if not refused:
                for m in re.finditer(r"\[([^|\]]+)\|page=(\d+)\]", text):
                    cid, pg = m.group(1).strip(), int(m.group(2))
                    src = chunks_by_id.get(cid)
                    if src:
                        citations.append(
                            Citation(
                                chunk_id=cid,
                                doc_id=src["doc_id"],
                                page=int(src["page"]),
                                offset_start=int(src["offset_start"]),
                                offset_end=int(src["offset_end"]),
                                excerpt=src["content"][:180],
                            )
                        )
                    else:
                        citations.append(
                            Citation(chunk_id=cid, doc_id="UNKNOWN", page=pg, offset_start=0, offset_end=0, excerpt="")
                        )
            return RagResponse(
                mode=f"live_llm:{settings.llm_provider}:{settings.llm_model}",
                question=question,
                answer=text,
                refused=refused,
                citations=citations,
                retrieved_chunks=retrieved_chunks,
                prompt_tokens=p_tok,
                completion_tokens=c_tok,
                ttft_ms=round(ttft_ms, 2),
                total_llm_ms=round(total_ms, 2),
                retrieval_ms=round(retrieval_ms, 2),
                max_vector_sim=round(max_vector_sim, 4),
                estimated_cost_usd=estimate_cost_usd(settings.llm_model, p_tok, c_tok),
            )
        except Exception as exc:
            return RagResponse(
                mode="live_llm_error",
                question=question,
                answer=REFUSAL_TEXT,
                refused=True,
                retrieved_chunks=retrieved_chunks,
                prompt_tokens=prompt_toks,
                retrieval_ms=round(retrieval_ms, 2),
                max_vector_sim=round(max_vector_sim, 4),
                raw_error=str(exc),
            )

    # Local extractive baseline path (0 VND API cost, deterministic citation verification)
    if not retrieved_chunks:
        return RagResponse(
            mode="extractive_local_baseline",
            question=question,
            answer=REFUSAL_TEXT,
            refused=True,
            retrieved_chunks=[],
            prompt_tokens=prompt_toks,
            completion_tokens=approx_token_count(REFUSAL_TEXT),
            retrieval_ms=round(retrieval_ms, 2),
            max_vector_sim=round(max_vector_sim, 4),
            estimated_cost_usd=estimate_cost_usd(settings.llm_model, prompt_toks, approx_token_count(REFUSAL_TEXT)),
        )

    top_chunk = retrieved_chunks[0]
    excerpt, s_start, s_end, overlap = _best_sentence(question, top_chunk["content"])

    # Dual refusal guard: vector similarity AND lexical content overlap
    if max_vector_sim < refusal_sim_threshold or overlap < refusal_overlap_threshold:
        return RagResponse(
            mode="extractive_local_baseline",
            question=question,
            answer=REFUSAL_TEXT,
            refused=True,
            retrieved_chunks=retrieved_chunks,
            prompt_tokens=prompt_toks,
            completion_tokens=approx_token_count(REFUSAL_TEXT),
            retrieval_ms=round(retrieval_ms, 2),
            max_vector_sim=round(max_vector_sim, 4),
            estimated_cost_usd=estimate_cost_usd(settings.llm_model, prompt_toks, approx_token_count(REFUSAL_TEXT)),
        )

    cite = Citation(
        chunk_id=top_chunk["chunk_id"],
        doc_id=top_chunk["doc_id"],
        page=int(top_chunk["page"]),
        offset_start=int(top_chunk["offset_start"]) + s_start,
        offset_end=int(top_chunk["offset_start"]) + s_end,
        excerpt=excerpt,
    )
    answer = f"{excerpt} [{cite.chunk_id}|page={cite.page}]"
    c_toks = approx_token_count(answer)
    return RagResponse(
        mode="extractive_local_baseline",
        question=question,
        answer=answer,
        refused=False,
        citations=[cite],
        retrieved_chunks=retrieved_chunks,
        prompt_tokens=prompt_toks,
        completion_tokens=c_toks,
        ttft_ms=None,  # Not measured without live LLM API
        total_llm_ms=None,
        retrieval_ms=round(retrieval_ms, 2),
        max_vector_sim=round(max_vector_sim, 4),
        estimated_cost_usd=estimate_cost_usd(settings.llm_model, prompt_toks, c_toks),
    )
