"""Document ingestion, OCR (Tesseract / Gemini Multimodal), and CER evaluation helpers for A01."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

import docx
import fitz  # PyMuPDF
from jiwer import cer
from PIL import Image

if TYPE_CHECKING:
    from src.gemini_client import GeminiBenchClient

DEFAULT_WINDOWS_TESSERACT = Path(r"C:/Program Files/Tesseract-OCR/tesseract.exe")

OCR_SYSTEM_PROMPT = (
    "You are a high-precision OCR and document layout extraction engine. "
    "Transcribe ALL visible text from the provided document page accurately, "
    "preserving the original language (Vietnamese or English), diacritics, numbers, "
    "and paragraph breaks. Format tables using clean Markdown table syntax. "
    "Do NOT summarize, translate, comment, or add any introductory/closing text."
)

OCR_USER_PROMPT = (
    "Transcribe every word and table on this page verbatim. "
    "If a word is illegible, mark it as [ILLEGIBLE]."
)

MULTIMODAL_QA_SYSTEM_PROMPT = (
    "You are a precise document analysis assistant. Answer the question strictly "
    "based on the provided image, chart, or table. Return only the concise, factual answer. "
    "If the information is not visible or unreadable, reply with 'NOT_VISIBLE'."
)


def _configure_tesseract(tesseract_cmd: str = "") -> Any:
    """Import pytesseract and configure the binary path from arg/env/default."""
    import pytesseract

    cmd = tesseract_cmd or os.getenv("TESSERACT_CMD", "").strip()
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
    elif os.name == "nt" and DEFAULT_WINDOWS_TESSERACT.exists():
        pytesseract.pytesseract.tesseract_cmd = str(DEFAULT_WINDOWS_TESSERACT)
    return pytesseract


def append_page_spans(
    full_text_parts: list[str],
    page_num: int,
    page_text: str,
    current_offset: int,
) -> tuple[dict[str, Any], int]:
    """Append page text and return its span metadata (page + char offsets) and next offset."""
    clean_text = page_text or ""
    start_offset = current_offset
    end_offset = start_offset + len(clean_text)
    full_text_parts.append(clean_text)
    span: dict[str, Any] = {
        "page": page_num,
        "start_offset": start_offset,
        "end_offset": end_offset,
        "char_count": len(clean_text),
        "text": clean_text,
    }
    # +2 accounts for the "\n\n" separator between pages
    return span, end_offset + 2


def extract_text_pdf(file_path: Path) -> tuple[dict[str, Any], int]:
    """Extract text PDF using PyMuPDF, preserving page numbers and char offsets."""
    doc = fitz.open(file_path)
    spans: list[dict[str, Any]] = []
    full_parts: list[str] = []
    offset = 0

    for idx, page in enumerate(doc, start=1):
        text = page.get_text("text")
        span, offset = append_page_spans(full_parts, idx, text, offset)
        spans.append(span)

    num_pages = len(doc)
    doc.close()
    result: dict[str, Any] = {
        "doc_id": file_path.name,
        "type": "text_pdf",
        "num_pages": num_pages,
        "spans": spans,
        "full_text": "\n\n".join(full_parts),
    }
    return result, num_pages


def extract_docx(file_path: Path) -> tuple[dict[str, Any], int]:
    """Extract DOCX paragraphs and tables using python-docx (1 logical page)."""
    d = docx.Document(file_path)
    paragraphs = [p.text for p in d.paragraphs if p.text.strip()]
    tables_text: list[str] = []
    for table in d.tables:
        for row in table.rows:
            tables_text.append(" | ".join(cell.text.strip() for cell in row.cells))

    combined = "\n".join(
        paragraphs + (["\n[TABLES]\n" + "\n".join(tables_text)] if tables_text else [])
    )
    full_parts: list[str] = []
    span, _ = append_page_spans(full_parts, 1, combined, 0)

    result: dict[str, Any] = {
        "doc_id": file_path.name,
        "type": "docx",
        "num_pages": 1,
        "spans": [span],
        "full_text": combined,
    }
    return result, 1


def extract_scan_with_gemini(
    file_path: Path,
    client: GeminiBenchClient,
    dpi: int = 200,
) -> tuple[dict[str, Any], int, int, int, float]:
    """OCR a scanned PDF or image using Gemini Multimodal."""
    from google.genai import types

    spans: list[dict[str, Any]] = []
    full_parts: list[str] = []
    offset = 0
    total_in_tok = 0
    total_out_tok = 0
    total_cost = 0.0

    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        doc = fitz.open(file_path)
        num_pages = len(doc)
        for idx, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=dpi)
            img_bytes = pix.tobytes("png")
            part = types.Part.from_bytes(data=img_bytes, mime_type="image/png")
            res = client.generate(
                contents=[OCR_USER_PROMPT, part],
                system_instruction=OCR_SYSTEM_PROMPT,
                temperature=0.0,
            )
            if res.error:
                raise RuntimeError(f"Page {idx} OCR failed: {res.error}")

            total_in_tok += res.input_tokens
            total_out_tok += res.output_tokens
            total_cost += res.cost_usd

            span, offset = append_page_spans(full_parts, idx, res.text, offset)
            spans.append(span)
        doc.close()
    else:
        mime = "image/jpeg" if suffix in (".jpg", ".jpeg") else "image/png"
        img_bytes = file_path.read_bytes()
        part = types.Part.from_bytes(data=img_bytes, mime_type=mime)
        res = client.generate(
            contents=[OCR_USER_PROMPT, part],
            system_instruction=OCR_SYSTEM_PROMPT,
            temperature=0.0,
        )
        if res.error:
            raise RuntimeError(f"Image OCR failed: {res.error}")

        total_in_tok = res.input_tokens
        total_out_tok = res.output_tokens
        total_cost = res.cost_usd
        num_pages = 1

        span, offset = append_page_spans(full_parts, 1, res.text, offset)
        spans.append(span)

    result: dict[str, Any] = {
        "doc_id": file_path.name,
        "type": "scan_gemini",
        "num_pages": num_pages,
        "spans": spans,
        "full_text": "\n\n".join(full_parts),
    }
    return result, num_pages, total_in_tok, total_out_tok, round(total_cost, 6)


def extract_scan_with_tesseract(
    file_path: Path,
    dpi: int = 200,
    lang: str = "vie+eng",
    tesseract_cmd: str = "",
) -> tuple[dict[str, Any], int, int, int, float]:
    """OCR a scanned PDF or image locally using Tesseract (zero API cost)."""
    pytesseract = _configure_tesseract(tesseract_cmd)
    spans: list[dict[str, Any]] = []
    full_parts: list[str] = []
    offset = 0

    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        doc = fitz.open(file_path)
        num_pages = len(doc)
        for idx, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=dpi)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            text = pytesseract.image_to_string(img, lang=lang)
            span, offset = append_page_spans(full_parts, idx, text, offset)
            spans.append(span)
        doc.close()
    else:
        img = Image.open(file_path)
        text = pytesseract.image_to_string(img, lang=lang)
        num_pages = 1
        span, offset = append_page_spans(full_parts, 1, text, offset)
        spans.append(span)

    result: dict[str, Any] = {
        "doc_id": file_path.name,
        "type": "scan_tesseract",
        "num_pages": num_pages,
        "spans": spans,
        "full_text": "\n\n".join(full_parts),
    }
    return result, num_pages, 0, 0, 0.0


def compute_cer_if_available(gt_dir: Path, file_path: Path, predicted_text: str) -> float | None:
    """Compare OCR output against matching ``<stem>.txt`` in ``gt_dir`` and return CER (%)."""
    gt_path = gt_dir / f"{file_path.stem}.txt"
    if not gt_path.exists():
        return None
    gt_text = gt_path.read_text(encoding="utf-8").strip()
    pred = (predicted_text or "").strip()
    if not gt_text:
        return None
    return round(float(cer(gt_text, pred)) * 100, 2)


def run_multimodal_qa(
    data_dir: Path,
    client: GeminiBenchClient,
) -> list[dict[str, Any]]:
    """Run multimodal QA items defined in ``data_dir/multimodal_qa.json``."""
    from google.genai import types

    qa_file = data_dir / "multimodal_qa.json"
    if not qa_file.exists():
        return []

    team_a_root = data_dir.parents[1] if len(data_dir.parents) >= 2 else data_dir
    items = json.loads(qa_file.read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []
    for item in items:
        img_path = Path(item["image_path"])
        if not img_path.is_absolute():
            candidate = team_a_root / img_path
            img_path = candidate if candidate.exists() else team_a_root.parent.parent / img_path
        if not img_path.exists():
            results.append({**item, "prediction": None, "error": f"Image not found: {img_path}"})
            continue

        mime = "image/jpeg" if img_path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
        part = types.Part.from_bytes(data=img_path.read_bytes(), mime_type=mime)
        prompt = f"Question: {item['question']}"
        res = client.generate(
            contents=[prompt, part],
            system_instruction=MULTIMODAL_QA_SYSTEM_PROMPT,
            temperature=0.0,
        )
        results.append(
            {
                "id": item.get("id"),
                "question": item["question"],
                "expected": item.get("expected"),
                "prediction": res.text.strip(),
                "latency_s": res.latency_s,
                "cost_usd": res.cost_usd,
                "error": res.error,
            }
        )
    return results
