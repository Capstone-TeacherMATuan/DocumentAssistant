"""Deterministic benchmark dataset builder for A06 (Similarity & Duplicate Detection).

Produces:
- 100 labeled paragraph pairs (35 exact/near-verbatim, 35 paraphrase, 30 non-duplicate)
  across Vietnamese and English academic content.
- 30 synthetic drafts (~5,000 words each) with controlled verbatim/paraphrase injections
  from corpus documents to test SLO-23 latency and source attribution.
- File/library duplicate fixtures (SHA-256 exact, normalized DOI, fuzzy metadata, unique).
"""
from __future__ import annotations

import random
from typing import Any

from src.similarity import compute_sha256

# Base academic passages (bilingual EN/VI) used to build deterministic pairs & corpus.
_EN_BASE_TOPICS: list[tuple[str, str, str]] = [
    (
        "retrieval-augmented generation combines dense vector search with lexical matching to ground language model responses in verifiable document passages and reduce unsupported hallucinations during scholarly reading",
        "hybrid retrieval fuses semantic embeddings with keyword indexing so that large language models anchor answers to traceable source spans and minimize fabricated claims in academic workflows",
        "distributed file systems replicate immutable data blocks across rack-aware storage nodes to maintain durability and tolerate simultaneous hardware failures inside modern cloud data centers",
    ),
    (
        "optical character recognition for scanned Vietnamese research papers must preserve tone marks diacritics and tabular boundaries so downstream indexing maintains high recall across historical archives",
        "digitizing photographed Vietnamese scholarly documents requires accurate extraction of accent marks and table structures to ensure subsequent search engines retrieve relevant passages reliably",
        "autonomous underwater vehicles rely on acoustic modems and inertial navigation sensors because radio waves attenuate rapidly beneath the ocean surface during deep bathymetric surveys",
    ),
    (
        "role-based access control enforces tenant isolation by filtering candidate document chunks before vector ranking so revoked users never observe snippets citations or cached answers",
        "permission-aware search applies authorization predicates prior to similarity scoring ensuring that unauthorized members cannot access excerpts references or previously cached responses after revocation",
        "solar photovoltaic inverters employ maximum power point tracking algorithms to harvest optimal electrical energy under fluctuating irradiance and ambient temperature conditions",
    ),
    (
        "structured literature matrices organize objective methodology dataset metrics and limitations across multiple papers while attaching page-level citations to each populated cell for transparent review",
        "comparative review tables synthesize research goals methods experimental settings findings and constraints across selected articles with verifiable source pointers in every entry",
        "ceramic matrix composites resist thermal shock and oxidation at elevated turbine temperatures making them attractive alternatives to conventional nickel-based superalloys",
    ),
    (
        "offline-first annotation synchronization queues local highlights and notes in durable storage then reconciles concurrent edits upon reconnection using deterministic conflict resolution rules",
        "disconnected reading workflows persist user markings locally and merge simultaneous modifications once connectivity returns through explicit versioning and conflict handling policies",
        "urban stormwater wetlands mitigate flash flooding and filter heavy metal runoff by slowing peak discharge through layered gravel beds and native aquatic vegetation",
    ),
]

_VI_BASE_TOPICS: list[tuple[str, str, str]] = [
    (
        "hệ thống hỏi đáp tăng cường truy xuất kết hợp tìm kiếm vector ngữ nghĩa và khớp từ khóa giúp mô hình ngôn ngữ neo câu trả lời vào nguồn tài liệu có thể kiểm chứng và giảm thiểu bịa đặt",
        "kiến trúc rag lai ghép giữa embedding ngữ nghĩa và chỉ mục toàn văn cho phép mô hình tạo sinh bám sát bằng chứng trích dẫn rõ ràng trong quy trình nghiên cứu khoa học",
        "mạng cảm biến nông nghiệp chính xác sử dụng giao thức truyền thông năng lượng thấp để theo dõi độ ẩm đất nhiệt độ và độ dẫn điện theo thời gian thực trên cánh đồng",
    ),
    (
        "nhận dạng ký tự quang học cho tài liệu tiếng việt dạng scan cần bảo toàn đầy đủ dấu thanh ký tự đặc biệt và cấu trúc bảng biểu để các bước lập chỉ mục sau đó đạt độ chính xác cao",
        "việc số hóa bài báo khoa học tiếng việt từ ảnh chụp đòi hỏi trích xuất chính xác dấu câu và bố cục bảng nhằm đảm bảo khả năng tìm kiếm và trích dẫn đáng tin cậy",
        "thuật toán điều khiển tối ưu năng lượng trong hệ thống lưới điện siêu nhỏ giúp cân bằng nguồn điện mặt trời bộ lưu trữ pin và tải tiêu thụ biến thiên theo giờ",
    ),
    (
        "phân quyền truy cập theo vai trò và phạm vi tổ chức bắt buộc lọc tài liệu trước bước xếp hạng vector để người dùng bị thu hồi quyền không bao giờ nhận được đoạn trích hay bộ nhớ đệm cũ",
        "cơ chế tìm kiếm có kiểm soát quyền áp dụng điều kiện ủy quyền ngay trong truy vấn nhằm ngăn chặn rò rỉ nội dung nguồn trích dẫn và kết quả cache sau khi thu hồi quyền",
        "công nghệ in ba chiều vật liệu sinh học cho phép tạo khung mô xốp tương thích với tế bào nhằm hỗ trợ tái tạo xương và sụn trong y học tái sinh hiện đại",
    ),
    (
        "bảng tổng hợp tài liệu nghiên cứu chuẩn hóa năm trường gồm mục tiêu phương pháp tập dữ liệu kết quả và hạn chế đồng thời gắn trích dẫn trang cụ thể vào từng ô dữ liệu",
        "ma trận tổng quan học thuật đối chiếu mục đích cách tiếp cận bối cảnh thực nghiệm đóng góp chính và giới hạn của nhiều bài báo với bằng chứng kiểm chứng ở mỗi mục",
        "hệ thống radar khẩu độ tổng hợp gắn trên vệ tinh cung cấp ảnh địa hình xuyên mây cả ngày lẫn đêm phục vụ giám sát sạt lở và biến đổi đường bờ biển",
    ),
    (
        "đồng bộ chú thích ngoại tuyến lưu trữ cục bộ mọi đánh dấu và ghi chú khi mất mạng rồi hợp nhất các chỉnh sửa đồng thời lúc kết nối lại theo quy tắc xử lý xung đột minh bạch",
        "quy trình đọc tài liệu không cần mạng ghi nhận thay đổi bền vững trên thiết bị và giải quyết va chạm phiên bản tự động khi thiết bị trực tuyến trở lại",
        "phân tích phổ hồng ngoại gần kết hợp học máy hỗ trợ đánh giá nhanh hàm lượng đường và độ chín của trái cây ngay trên dây chuyền phân loại sau thu hoạch",
    ),
]

_FILLER_EN = (
    "In empirical engineering evaluations, repeatable experiments document software versions, "
    "hardware specifications, input dataset construction, random seeds, and explicit error bounds. "
    "Researchers compare baseline methods against candidate architectures under identical resource "
    "budgets so reported latency percentiles and quality metrics remain transparent for peer review. "
)

_FILLER_VI = (
    "Trong các thực nghiệm kỹ thuật phần mềm có thể tái lập, nhóm nghiên cứu cần ghi rõ phiên bản "
    "thư viện, cấu hình phần cứng, cách xây dựng dữ liệu đầu vào, hạt giống ngẫu nhiên và sai số "
    "đo lường. Việc so sánh công bằng dưới cùng điều kiện tài nguyên giúp các chỉ số độ trễ và độ "
    "chính xác minh bạch khi hội đồng phản biện kiểm tra lại. "
)


def _minor_verbatim_edit(text: str, rng: random.Random) -> str:
    """Create a near-verbatim copy by keeping ~90% of words unchanged."""
    words = text.split()
    if len(words) <= 6:
        return text
    idx = rng.randint(2, len(words) - 3)
    edited = list(words)
    edited[idx] = "also" if rng.random() < 0.5 else edited[idx]
    return " ".join(edited)


def build_a06_pairs(seed: int = 42) -> list[dict[str, Any]]:
    """Build 100 labeled paragraph pairs: 35 exact, 35 paraphrase, 30 none."""
    rng = random.Random(seed)
    pairs: list[dict[str, Any]] = []

    all_topics = [(t, "en") for t in _EN_BASE_TOPICS] + [(t, "vi") for t in _VI_BASE_TOPICS]

    # 35 exact / near-verbatim pairs
    for i in range(35):
        (exact_src, _, _), lang = all_topics[i % len(all_topics)]
        suffix = (
            f" experimental cohort {i + 1} recorded stable throughput across repeated trials."
            if lang == "en"
            else f" nhóm thực nghiệm {i + 1} ghi nhận thông lượng ổn định qua nhiều lượt chạy."
        )
        src = exact_src + suffix
        cand = src if i % 2 == 0 else _minor_verbatim_edit(src, rng)
        pairs.append(
            {
                "pair_id": f"pair-exact-{i + 1:03d}",
                "language": lang,
                "label": "exact",
                "is_duplicate": True,
                "text_a": src,
                "text_b": cand,
            }
        )

    # 35 paraphrase / semantic duplicate pairs
    for i in range(35):
        (exact_src, para_src, _), lang = all_topics[i % len(all_topics)]
        suffix_a = (
            f" benchmark run {i + 1} measured end-to-end consistency."
            if lang == "en"
            else f" lượt đo {i + 1} kiểm tra tính nhất quán đầu cuối."
        )
        suffix_b = (
            f" evaluation pass {i + 1} confirmed steady overall behavior."
            if lang == "en"
            else f" chu kỳ đánh giá {i + 1} xác nhận hành vi ổn định tổng thể."
        )
        pairs.append(
            {
                "pair_id": f"pair-para-{i + 1:03d}",
                "language": lang,
                "label": "paraphrase",
                "is_duplicate": True,
                "text_a": exact_src + suffix_a,
                "text_b": para_src + suffix_b,
            }
        )

    # 30 non-duplicate pairs (distinct domain content)
    for i in range(30):
        (exact_src, _, neg_src), lang = all_topics[i % len(all_topics)]
        pairs.append(
            {
                "pair_id": f"pair-none-{i + 1:03d}",
                "language": lang,
                "label": "none",
                "is_duplicate": False,
                "text_a": exact_src,
                "text_b": neg_src,
            }
        )

    return pairs


def build_a06_corpus(corpus_size: int = 200, seed: int = 42) -> list[dict[str, Any]]:
    """Build deterministic corpus documents for local fallback mode (no Postgres)."""
    rng = random.Random(seed)
    all_topics = [(t, "en") for t in _EN_BASE_TOPICS] + [(t, "vi") for t in _VI_BASE_TOPICS]
    docs: list[dict[str, Any]] = []
    for i in range(corpus_size):
        (exact_src, _, neg_src), lang = all_topics[i % len(all_topics)]
        content = exact_src if i < 20 else f"{neg_src} document index {i} variant {rng.randint(1, 9999)}."
        docs.append(
            {
                "chunk_id": f"a06-chunk-{i + 1:05d}",
                "doc_id": f"a06-doc-{i + 1:05d}",
                "page": 1,
                "offset_start": 0,
                "offset_end": len(content),
                "content": content,
                "language": lang,
                "tenant_id": "tenant-a",
                "owner_id": "user-alice",
                "visibility": "tenant",
                "shared_with": [],
                "revoked_at": None,
            }
        )
    # Add 1 private doc belonging to tenant-b for negative ACL verification
    secret_text = _EN_BASE_TOPICS[0][0] + " confidential tenant b benchmark marker xyz987."
    docs.append(
        {
            "chunk_id": "a06-secret-chunk-001",
            "doc_id": "a06-secret-doc-tenant-b",
            "page": 1,
            "offset_start": 0,
            "offset_end": len(secret_text),
            "content": secret_text,
            "language": "en",
            "tenant_id": "tenant-b",
            "owner_id": "user-bob",
            "visibility": "private",
            "shared_with": [],
            "revoked_at": None,
        }
    )
    return docs


def build_a06_drafts(
    corpus_samples: list[dict[str, Any]],
    num_drafts: int = 30,
    target_words: int = 5000,
) -> list[dict[str, Any]]:
    """Build synthetic drafts of ~target_words words with known verbatim injections."""
    drafts: list[dict[str, Any]] = []
    usable = [d for d in corpus_samples if d.get("tenant_id") == "tenant-a"]
    for i in range(num_drafts):
        lang = "en" if i % 2 == 0 else "vi"
        filler = _FILLER_EN if lang == "en" else _FILLER_VI
        parts: list[str] = []
        injected_sources: list[str] = []

        if usable:
            src = usable[i % len(usable)]
            parts.append(src["content"])
            injected_sources.append(src["doc_id"])

        current_words = sum(len(p.split()) for p in parts)
        while current_words < target_words:
            parts.append(filler)
            current_words += len(filler.split())

        text = " ".join(parts)
        words = text.split()[:target_words]
        draft_text = " ".join(words)
        drafts.append(
            {
                "draft_id": f"draft-{i + 1:03d}",
                "language": lang,
                "word_count": len(words),
                "injected_source_doc_ids": injected_sources,
                "text": draft_text,
            }
        )
    return drafts


def build_file_dedup_fixtures() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (existing_records, candidate_checks) covering hash, DOI, fuzzy, and unique cases."""
    base_bytes = b"DocumentAssistant A06 sample PDF bytes v1"
    existing = [
        {
            "doc_id": "lib-001",
            "title": "Permission-Aware Retrieval Augmented Generation for Research Teams",
            "authors": "Alice Nguyen; Bob Tran",
            "year": 2026,
            "doi": "10.1000/da.2026.001",
            "sha256": compute_sha256(base_bytes),
        },
        {
            "doc_id": "lib-002",
            "title": "Vietnamese OCR Benchmarks on Historical Academic Scans",
            "authors": "Nhan Vo; Hieu Tran",
            "year": 2025,
            "doi": "10.5555/vnocr.2025.042",
            "sha256": compute_sha256(b"vn-ocr-paper-bytes"),
        },
    ]
    candidates = [
        {
            "case": "exact_sha256_duplicate",
            "expected_duplicate": True,
            "expected_reason": "sha256_exact",
            "record": {
                "doc_id": "upload-001",
                "title": "Renamed Copy",
                "authors": "",
                "year": 2026,
                "doi": "",
                "sha256": compute_sha256(base_bytes),
            },
        },
        {
            "case": "normalized_doi_duplicate",
            "expected_duplicate": True,
            "expected_reason": "doi_exact",
            "record": {
                "doc_id": "upload-002",
                "title": "Different Subtitle",
                "authors": "Alice Nguyen",
                "year": 2026,
                "doi": "https://doi.org/10.1000/DA.2026.001.",
                "sha256": compute_sha256(b"re-encoded-pdf"),
            },
        },
        {
            "case": "fuzzy_metadata_duplicate",
            "expected_duplicate": True,
            "expected_reason": "metadata_fuzzy",
            "record": {
                "doc_id": "upload-003",
                "title": "Vietnamese OCR Benchmark on Historical Academic Scans",
                "authors": "Nhan Vo",
                "year": 2025,
                "doi": "",
                "sha256": compute_sha256(b"scanned-copy-bytes"),
            },
        },
        {
            "case": "unique_document",
            "expected_duplicate": False,
            "expected_reason": "",
            "record": {
                "doc_id": "upload-004",
                "title": "Distributed Consensus Protocols for Mobile Edge Networks",
                "authors": "Thanh Cong Le",
                "year": 2026,
                "doi": "10.9999/edge.2026.777",
                "sha256": compute_sha256(b"totally-different-paper"),
            },
        },
    ]
    return existing, candidates
