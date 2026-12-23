"""Deterministic benchmark dataset builder for A05 (Structured Summary & Literature Matrix).

Produces:
- 10 matrix sets × 5 documents × 5 gold fields (250 gold cells, bilingual EN/VI),
  including intentional MISSING fields to verify anti-hallucination behavior.
- 1 long multi-section document exceeding typical single-pass chunk caps to test
  hierarchical map-reduce summarization with per-section evidence preservation.
"""
from __future__ import annotations

from typing import Any

_TOPICS: list[dict[str, Any]] = [
    {
        "lang": "en",
        "title": "Hybrid RAG with Permission Pre-Filtering",
        "objective": "Objective: This paper investigates permission-aware hybrid retrieval to prevent unauthorized data leakage in scholarly RAG assistants.",
        "method": "Method: The proposed architecture combines PostgreSQL pgvector HNSW embeddings with unaccented tsvector full-text search under RRF ranking and SQL WHERE ACL pre-filtering.",
        "dataset": "Dataset: Experiments are conducted on a 20,000-document bilingual EN/VI corpus with 130 QA evaluation queries across two simulated tenants.",
        "results": "Results: The pipeline achieved Recall@5 of 0.99, MRR of 0.9567, and zero unauthorized exposures across 36 negative security tests.",
        "limitations": "Limitations: Live generative LLM latency depends on external API quotas and requires separate verification when keys are unavailable.",
        "keywords": {
            "objective": ["permission", "leakage"],
            "method": ["pgvector", "rrf"],
            "dataset": ["20,000", "bilingual"],
            "results": ["0.99", "zero"],
            "limitations": ["api", "latency"],
        },
    },
    {
        "lang": "vi",
        "title": "Đánh giá OCR tiếng Việt trên tài liệu scan học thuật",
        "objective": "Mục tiêu: Nghiên cứu này tập trung đánh giá độ chính xác nhận dạng ký tự quang học trên bài báo khoa học tiếng Việt dạng ảnh quét.",
        "method": "Phương pháp: Quy trình thực nghiệm đối chiếu Tesseract song ngữ Việt Anh với mô hình đa phương thức trên ảnh render ở độ phân giải 200 DPI.",
        "dataset": "Tập dữ liệu: Bộ dữ liệu gồm 10 trang scan sạch Việt Anh kèm nhãn ground truth chuẩn hóa và 10 tệp PDF văn bản.",
        "results": "Kết quả: Mô hình đa phương thức cải thiện rõ rệt độ chính xác dấu thanh và giữ cấu trúc bảng Markdown với tỷ lệ lỗi ký tự thấp hơn baseline.",
        "limitations": "Hạn chế: Các trang scan bị nghiêng nặng hoặc mờ chữ viết tay vẫn cần bước tiền xử lý ảnh trước khi nhận dạng.",
        "keywords": {
            "objective": ["ocr", "tiếng việt"],
            "method": ["tesseract", "200 dpi"],
            "dataset": ["10 trang", "ground truth"],
            "results": ["dấu thanh", "markdown"],
            "limitations": ["nghiêng", "tiền xử lý"],
        },
    },
    {
        "lang": "en",
        "title": "Offline-First Annotation Sync for Cross-Platform Readers",
        "objective": "Objective: We aim to guarantee zero loss of user highlights and notes across web, Windows desktop, and mobile clients during intermittent connectivity.",
        "method": "Method: The approach uses an append-only local operation queue with idempotency keys and deterministic version reconciliation upon reconnect.",
        "dataset": "Dataset: Evaluation simulates 20 disconnect-reconnect cycles with 100 queued annotation operations per cycle across two concurrent users.",
        "results": "Results: Reconnect synchronization achieved 100% acknowledged op durability with p95 recovery latency under 4.2 seconds.",
        "limitations": "Limitations: Offline permission revocation remains bounded by local cache TTL until the device regains network access.",
        "keywords": {
            "objective": ["zero loss", "highlights"],
            "method": ["queue", "idempotency"],
            "dataset": ["20 disconnect", "100 queued"],
            "results": ["durability", "4.2"],
            "limitations": ["revocation", "ttl"],
        },
    },
    {
        "lang": "vi",
        "title": "Kiểm tra trùng lặp bản thảo kết hợp k-Shingle và Embedding",
        "objective": "Mục tiêu: Bài báo hướng tới xây dựng công cụ cảnh báo trùng lặp tham khảo cho bản thảo nghiên cứu mà không kết luận đạo văn tự động.",
        "method": "Phương pháp: Hệ thống kết hợp k-shingle Jaccard và containment cho khớp nguyên văn cùng cosine similarity của multilingual-e5-small cho ứng viên diễn đạt lại.",
        "dataset": "Tập dữ liệu: Thử nghiệm sử dụng 100 cặp đoạn văn có nhãn cân bằng và 30 bản thảo dài 5.000 từ song ngữ Việt Anh.",
        "results": "Kết quả: Giải pháp chạy hoàn toàn cục bộ với chi phí API bằng 0 và định vị chính xác tọa độ đoạn trùng kèm nguồn trích dẫn.",
        "limitations": "Hạn chế: Khả năng phát hiện diễn đạt lại xuyên ngôn ngữ sâu còn phụ thuộc vào không gian biểu diễn của mô hình nhúng.",
        "keywords": {
            "objective": ["trùng lặp", "tham khảo"],
            "method": ["k-shingle", "multilingual-e5-small"],
            "dataset": ["100 cặp", "5.000 từ"],
            "results": ["0", "trích dẫn"],
            "limitations": ["xuyên ngôn ngữ", "mô hình nhúng"],
        },
    },
    {
        "lang": "en",
        "title": "Reliable Async Document Ingestion with RabbitMQ Outbox",
        "objective": "Objective: This study aims to ensure durable asynchronous PDF processing and prevent duplicate side effects during worker crashes.",
        "method": "Method: The pipeline applies a transactional outbox, bounded retries with exponential backoff, dead-letter queues, and idempotent database writes.",
        "dataset": "Dataset: Benchmarks inject forced PostgreSQL restarts, lock contention, and duplicate broker deliveries across 19 integration test suites.",
        "results": "Results: All 19 integration tests and 14 Docker fault-injection probes passed with zero lost acknowledged jobs.",
        "limitations": "Limitations: Long-running broker outages without operator intervention still require automated alerting playbooks in production.",
        "keywords": {
            "objective": ["durable", "worker crashes"],
            "method": ["outbox", "dead-letter"],
            "dataset": ["19 integration", "lock"],
            "results": ["14 docker", "zero lost"],
            "limitations": ["outages", "alerting"],
        },
    },
]


def build_a05_matrix_sets(
    num_sets: int = 10,
    docs_per_set: int = 5,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Build ``num_sets`` literature matrix sets (each ``docs_per_set`` docs × 5 fields)."""
    sets: list[dict[str, Any]] = []
    gold_by_doc: dict[str, dict[str, Any]] = {}

    for s_idx in range(num_sets):
        set_id = f"matrix-set-{s_idx + 1:02d}"
        docs: list[dict[str, Any]] = []
        for d_idx in range(docs_per_set):
            topic = _TOPICS[(s_idx + d_idx) % len(_TOPICS)]
            doc_id = f"a05-s{s_idx + 1:02d}-d{d_idx + 1:02d}"

            # Intentionally omit limitations on 1 doc every 2 sets to test MISSING handling.
            omit_limitations = (s_idx % 2 == 1 and d_idx == docs_per_set - 1)
            pages = [
                {
                    "page": 1,
                    "text": (
                        f"{topic['title']} (Set {s_idx + 1}, Paper {d_idx + 1}).\n"
                        f"{topic['objective']}\n"
                        f"{topic['method']}"
                    ),
                },
                {
                    "page": 2,
                    "text": (
                        f"Experimental Setup and Evaluation.\n"
                        f"{topic['dataset']}\n"
                        f"{topic['results']}"
                    ),
                },
            ]
            if not omit_limitations:
                pages.append(
                    {
                        "page": 3,
                        "text": f"Discussion and Threats to Validity.\n{topic['limitations']}",
                    }
                )
            else:
                pages.append(
                    {
                        "page": 3,
                        "text": "Conclusion. Further system deployment details are deferred to future engineering milestones.",
                    }
                )

            docs.append(
                {
                    "doc_id": doc_id,
                    "title": f"{topic['title']} [S{s_idx + 1}-D{d_idx + 1}]",
                    "language": topic["lang"],
                    "pages": pages,
                }
            )

            gold_by_doc[doc_id] = {
                "objective": {"is_missing": False, "keywords": topic["keywords"]["objective"]},
                "method": {"is_missing": False, "keywords": topic["keywords"]["method"]},
                "dataset": {"is_missing": False, "keywords": topic["keywords"]["dataset"]},
                "results": {"is_missing": False, "keywords": topic["keywords"]["results"]},
                "limitations": {
                    "is_missing": omit_limitations,
                    "keywords": [] if omit_limitations else topic["keywords"]["limitations"],
                },
            }
        sets.append({"set_id": set_id, "docs": docs})

    return sets, gold_by_doc


def build_a05_long_document() -> dict[str, Any]:
    """Build a synthetic long document (~45k+ chars across 12 pages) for map-reduce testing."""
    background_block = (
        "Comprehensive literature reviews synthesize empirical evidence across heterogeneous "
        "academic sources while preserving traceable page-level provenance. "
    ) * 24  # ~3,500 chars per block

    pages: list[dict[str, Any]] = []
    for p in range(1, 13):
        if p == 1:
            text = (
                "Long-Context Scholarly Synthesis Benchmark Paper.\n"
                "Objective: This long-form study aims to validate hierarchical map-reduce summarization "
                "without losing verifiable section citations across multi-chapter theses.\n"
                + background_block
            )
        elif p == 4:
            text = (
                "Chapter 4: System Architecture.\n"
                "Method: The proposed pipeline partitions oversized PDFs into bounded chunks, runs "
                "structured map extraction per chunk, and merges findings in a grounded reduce stage.\n"
                + background_block
            )
        elif p == 7:
            text = (
                "Chapter 7: Experimental Corpus.\n"
                "Dataset: Evaluation spans 12 chapters totaling more than 40,000 characters with "
                "embedded provenance anchors across distributed pages.\n"
                + background_block
            )
        elif p == 10:
            text = (
                "Chapter 10: Quantitative Findings.\n"
                "Results: Map-reduce retained 100% of verified section citations while staying strictly "
                "within single-pass token limits for each API call.\n"
                + background_block
            )
        elif p == 12:
            text = (
                "Chapter 12: Threats to Validity.\n"
                "Limitations: Cross-chapter contradictions require explicit conflict resolution prompts "
                "during the reduce step.\n"
                + background_block
            )
        else:
            text = f"Chapter {p}: Supporting analysis and extended appendix notes.\n" + background_block

        pages.append({"page": p, "text": text})

    return {
        "doc_id": "a05-long-thesis-001",
        "title": "Long-Context Scholarly Synthesis Benchmark Paper (12 Chapters)",
        "language": "en",
        "pages": pages,
    }
