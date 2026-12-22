"""Deterministic bilingual VN/EN academic corpus & labeled query generator for A04.

Produces:
- 100 curated gold documents across 20 research topics (bilingual VN/EN)
- (corpus_size - 100) synthetic academic background documents (default total: 20,000)
- 50 labeled queries (25 Vietnamese, 25 English) mixing lexical, semantic, and cross-lingual cases
- 20 recommendation seed documents with topic-level relevance labels
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

# 20 distinct research topics with bilingual curated facts & vocabulary
TOPICS: list[dict[str, Any]] = [
    {
        "id": "rag_citation",
        "en_name": "Retrieval-Augmented Generation with Fine-Grained Citation Grounding",
        "vi_name": "Sinh tăng cường truy xuất (RAG) với trích dẫn chi tiết theo trang",
        "en_terms": ["grounding", "page offset", "hallucination reduction", "refusal policy", "faithfulness"],
        "vi_terms": ["bám sát nguồn", "tọa độ trang", "giảm ảo giác", "từ chối trả lời", "độ trung thực"],
        "code": "RCG-101",
    },
    {
        "id": "vi_ocr",
        "en_name": "Vietnamese Document OCR for Scanned Academic Papers",
        "vi_name": "Nhận dạng ký tự quang học tiếng Việt cho tài liệu học thuật scan",
        "en_terms": ["character error rate", "diacritic restoration", "skew correction", "layout analysis", "table extraction"],
        "vi_terms": ["tỷ lệ lỗi ký tự", "khôi phục dấu tiếng Việt", "chỉnh nghiêng", "phân tích bố cục", "trích xuất bảng"],
        "code": "OCR-204",
    },
    {
        "id": "hybrid_rrf",
        "en_name": "Hybrid Search with Reciprocal Rank Fusion over Dense and Lexical Indexes",
        "vi_name": "Tìm kiếm lai kết hợp Reciprocal Rank Fusion giữa chỉ mục vector và từ khóa",
        "en_terms": ["BM25", "HNSW index", "cosine distance", "rank fusion", "recall@10"],
        "vi_terms": ["từ khóa chính xác", "chỉ mục HNSW", "khoảng cách cosine", "trộn xếp hạng", "độ bao phủ top 10"],
        "code": "HRF-309",
    },
    {
        "id": "multitenant_acl",
        "en_name": "Multi-Tenant Access Control and Permission-Aware RAG Filtering",
        "vi_name": "Kiểm soát truy cập đa người thuê và lọc quyền trước khi truy xuất RAG",
        "en_terms": ["tenant isolation", "RBAC policy", "pre-filtering", "immediate revocation", "cache poisoning"],
        "vi_terms": ["cô lập tenant", "phân quyền RBAC", "lọc trước truy vấn", "thu hồi quyền tức thời", "rò rỉ cache"],
        "code": "ACL-412",
    },
    {
        "id": "pdf_annotation",
        "en_name": "Cross-Platform PDF Annotation Coordinate Fidelity",
        "vi_name": "Đồng bộ tọa độ chú thích PDF chính xác đa nền tảng",
        "en_terms": ["normalized bounding box", "zoom invariance", "rotation matrix", "highlight anchor", "deep link"],
        "vi_terms": ["khung tọa độ chuẩn hóa", "bất biến khi phóng to", "xoay trang", "neo vùng tô sáng", "liên kết sâu"],
        "code": "PDF-515",
    },
    {
        "id": "offline_crdt",
        "en_name": "Offline-First Sync and Conflict Resolution using CRDT Operations",
        "vi_name": "Đồng bộ ngoại tuyến và giải quyết xung đột bằng CRDT",
        "en_terms": ["eventual consistency", "operation log", "idempotent replay", "vector clock", "merge conflict"],
        "vi_terms": ["nhất quán cuối cùng", "nhật ký thao tác", "phát lại lũy đẳng", "đồng hồ vector", "xung đột gộp"],
        "code": "CRD-608",
    },
    {
        "id": "plagiarism_sim",
        "en_name": "Semantic Similarity and Paraphrase Plagiarism Detection",
        "vi_name": "Phát hiện tương đồng ngữ nghĩa và đạo văn diễn đạt lại",
        "en_terms": ["verbatim overlap", "paraphrase detection", "minhash lsh", "cross-encoder", "precision recall"],
        "vi_terms": ["trùng lặp nguyên văn", "diễn đạt lại", "băm minhash", "bộ xếp hạng chéo", "độ chính xác độ phủ"],
        "code": "SIM-702",
    },
    {
        "id": "lit_matrix",
        "en_name": "Automated Literature Review Matrix Extraction",
        "vi_name": "Trích xuất ma trận tổng quan tài liệu nghiên cứu tự động",
        "en_terms": ["structured schema", "methodology field", "dataset comparison", "map-reduce summary", "cell provenance"],
        "vi_terms": ["lược đồ có cấu trúc", "phương pháp nghiên cứu", "so sánh bộ dữ liệu", "tóm tắt chia để trị", "nguồn từng ô"],
        "code": "LMT-811",
    },
    {
        "id": "citation_graph",
        "en_name": "Academic Citation Graph Construction and Co-Citation Ranking",
        "vi_name": "Xây dựng đồ thị trích dẫn học thuật và xếp hạng đồng trích dẫn",
        "en_terms": ["bibliographic coupling", "verified edge", "reference parser", "PageRank", "DOI resolution"],
        "vi_terms": ["liên kết thư mục", "cạnh xác thực", "phân tích tài liệu tham khảo", "xếp hạng ảnh hưởng", "tra cứu DOI"],
        "code": "CGR-905",
    },
    {
        "id": "glossary_mt",
        "en_name": "Glossary-Constrained Academic Machine Translation",
        "vi_name": "Dịch máy học thuật có ràng buộc bảng thuật ngữ chuyên ngành",
        "en_terms": ["terminology consistency", "bilingual glossary", "domain adaptation", "BLEU score", "low latency"],
        "vi_terms": ["nhất quán thuật ngữ", "từ điển song ngữ", "thích ứng miền", "chỉ số BLEU", "độ trễ thấp"],
        "code": "GMT-118",
    },
    {
        "id": "quota_billing",
        "en_name": "Subscription Entitlement and Race-Free AI Quota Metering",
        "vi_name": "Quản lý gói thuê bao và đếm hạn mức AI chống tranh chấp đồng thời",
        "en_terms": ["atomic ledger", "webhook replay", "idempotency key", "seat limit", "storage cap"],
        "vi_terms": ["sổ cái nguyên tử", "chống phát lại webhook", "khóa lũy đẳng", "giới hạn thành viên", "giới hạn dung lượng"],
        "code": "QTB-223",
    },
    {
        "id": "async_dlq",
        "en_name": "Reliable Async Job Queues with Transactional Outbox and DLQ",
        "vi_name": "Hàng đợi tác vụ bất đồng bộ tin cậy với Outbox và DLQ",
        "en_terms": ["advisory lock", "dead letter queue", "exponential backoff", "worker crash", "at-least-once"],
        "vi_terms": ["khóa tư vấn", "hàng đợi thư chết", "lùi mũ", "sự cố worker", "giao ít nhất một lần"],
        "code": "DLQ-334",
    },
    {
        "id": "webrtc_sfu",
        "en_name": "Realtime Collaborative Chat and WebRTC SFU Conferencing",
        "vi_name": "Trò chuyện thời gian thực và hội nghị WebRTC SFU cho nhóm nghiên cứu",
        "en_terms": ["TURN relay", "LiveKit SFU", "cursor reconnect", "bandwidth adaptation", "audio latency"],
        "vi_terms": ["chuyển tiếp TURN", "máy chủ SFU", "kết nối lại theo con trỏ", "thích ứng băng thông", "độ trễ âm thanh"],
        "code": "RTC-447",
    },
    {
        "id": "metadata_ext",
        "en_name": "Bibliographic Metadata Extraction and BibTeX Round-Trip",
        "vi_name": "Trích xuất siêu dữ liệu thư mục và xuất nhập BibTeX/RIS",
        "en_terms": ["arXiv identifier", "APA IEEE Chicago", "author disambiguation", "venue normalization", "missing abstract"],
        "vi_terms": ["mã arXiv", "định dạng trích dẫn", "phân biệt tác giả", "chuẩn hóa hội nghị", "thiếu tóm tắt"],
        "code": "MTD-559",
    },
    {
        "id": "dense_retrieval",
        "en_name": "Multilingual Dense Passage Retrieval for Vietnamese and English",
        "vi_name": "Truy xuất đoạn văn dày đặc đa ngôn ngữ Việt và Anh",
        "en_terms": ["contrastive learning", "bi-encoder", "E5 prefix", "cross-lingual alignment", "mean pooling"],
        "vi_terms": ["học tương phản", "mã hóa kép", "tiền tố E5", "căn chỉnh xuyên ngôn ngữ", "gộp trung bình"],
        "code": "DPR-661",
    },
    {
        "id": "hnsw_tuning",
        "en_name": "Approximate Nearest Neighbor Tuning with HNSW Graphs",
        "vi_name": "Tinh chỉnh tìm kiếm láng giềng gần đúng bằng đồ thị HNSW",
        "en_terms": ["ef_construction", "ef_search", "memory footprint", "build latency", "recall tradeoff"],
        "vi_terms": ["tham số ef_construction", "tham số ef_search", "tiêu thụ bộ nhớ", "thời gian dựng chỉ mục", "đánh đổi độ phủ"],
        "code": "HNS-774",
    },
    {
        "id": "llm_cost",
        "en_name": "Token Budget Optimization and Semantic Caching for LLM Systems",
        "vi_name": "Tối ưu ngân sách token và bộ nhớ đệm ngữ nghĩa cho hệ thống LLM",
        "en_terms": ["TTFT optimization", "context pruning", "prompt compression", "cost per query", "batch inference"],
        "vi_terms": ["tối ưu TTFT", "cắt tỉa ngữ cảnh", "nén câu lệnh", "chi phí mỗi truy vấn", "suy luận theo lô"],
        "code": "CST-882",
    },
    {
        "id": "prompt_defense",
        "en_name": "Prompt Injection Defense and Citation Integrity Verification",
        "vi_name": "Phòng chống tấn công chèn lệnh và xác minh toàn vẹn trích dẫn",
        "en_terms": ["indirect injection", "untrusted document", "instruction hierarchy", "output sanitizer", "audit logging"],
        "vi_terms": ["chèn lệnh gián tiếp", "tài liệu không tin cậy", "phân cấp chỉ thị", "làm sạch đầu ra", "nhật ký kiểm toán"],
        "code": "SEC-990",
    },
    {
        "id": "crawler_cfp",
        "en_name": "Ethical Academic Crawler and Conference CFP Monitoring",
        "vi_name": "Thu thập dữ liệu học thuật tuân thủ và theo dõi hạn nộp CFP",
        "en_terms": ["rate limiting", "robots.txt", "deduplication", "deadline alert", "attribution license"],
        "vi_terms": ["giới hạn tốc độ", "quy tắc thu thập", "khử trùng lặp", "cảnh báo hạn nộp", "giấy phép ghi nguồn"],
        "code": "CRW-104",
    },
    {
        "id": "mfe_desktop",
        "en_name": "Modular Web Micro-Frontend and WinUI 3 Desktop Shell",
        "vi_name": "Kiến trúc Web Micro-Frontend mô-đun và vỏ ứng dụng WinUI 3",
        "en_terms": ["module federation", "fault isolation", "error boundary", "cold start", "file watcher"],
        "vi_terms": ["liên kết mô-đun", "cô lập lỗi", "ranh giới lỗi", "khởi động lạnh", "theo dõi thư mục"],
        "code": "MFE-219",
    },
]

SYN_FILLER_EN = [
    "experimental protocol", "benchmark suite", "empirical evaluation", "scalable storage",
    "distributed service", "latency distribution", "statistical significance", "ablation study",
    "parameter sensitivity", "production deployment", "automated regression", "qualitative feedback",
    "software architecture", "data pipeline", "version control", "reproducibility checklist",
    "academic workflow", "collaborative workspace", "cloud infrastructure", "resource utilization",
    "error handling", "monitoring metrics", "user interface", "mobile platform", "security audit",
]

SYN_FILLER_VI = [
    "quy trình thực nghiệm", "bộ kiểm chuẩn", "đánh giá thực tế", "lưu trữ mở rộng",
    "dịch vụ phân tán", "phân bố độ trễ", "ý nghĩa thống kê", "nghiên cứu loại bỏ",
    "độ nhạy tham số", "triển khai vận hành", "kiểm thử hồi quy", "phản hồi định tính",
    "kiến trúc phần mềm", "đường ống dữ liệu", "quản lý phiên bản", "khả năng tái lập",
    "luồng nghiên cứu", "không gian làm việc nhóm", "hạ tầng đám mây", "mức sử dụng tài nguyên",
    "xử lý ngoại lệ", "chỉ số giám sát", "giao diện người dùng", "nền tảng di động", "kiểm toán bảo mật",
]

VENUES = ["ACL", "EMNLP", "SIGIR", "ICSE", "VLDB", "NeurIPS", "KDD", "ICLR", "IEEE Access", "HCMUS Tech Report"]
FIRST_NAMES = ["Nguyen", "Tran", "Le", "Pham", "Hoang", "Vo", "Dang", "Bui", "Smith", "Johnson", "Lee", "Kim"]
LAST_NAMES = ["Minh", "Hieu", "Nhan", "Thinh", "Cong", "Hau", "Tuan", "An", "David", "Elena", "Marcus", "Sora"]


@dataclass
class GeneratedDataset:
    documents: list[dict[str, Any]]
    chunks: list[dict[str, Any]]
    queries: list[dict[str, Any]]
    seed_docs: list[dict[str, Any]]


def _rand_authors(rng: random.Random) -> str:
    n = rng.randint(1, 3)
    return ", ".join(f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}" for _ in range(n))


def generate_a04_dataset(corpus_size: int = 20000, seed: int = 42) -> GeneratedDataset:
    rng = random.Random(seed)
    documents: list[dict[str, Any]] = []
    chunks: list[dict[str, Any]] = []
    topic_to_gold_docs: dict[str, list[str]] = {t["id"]: [] for t in TOPICS}

    # 1. Generate 100 curated gold documents (5 per topic: 3 EN + 2 VI, or alternating)
    for t_idx, topic in enumerate(TOPICS):
        for k in range(5):
            lang = "vi" if k in (1, 3) else "en"
            doc_id = f"gold-{topic['id']}-{k + 1:02d}"
            topic_to_gold_docs[topic["id"]].append(doc_id)
            code = f"{topic['code']}-V{k + 1}"
            if lang == "vi":
                title = f"{topic['vi_name']} — Nghiên cứu thực nghiệm {k + 1}"
                terms = ", ".join(topic["vi_terms"])
                en_terms = ", ".join(topic["en_terms"][:2])
                content = (
                    f"[{code}] {title}. Bài báo này tập trung giải quyết bài toán {topic['vi_name'].lower()} "
                    f"thông qua các kỹ thuật cốt lõi gồm {terms} (liên quan đến {en_terms}). "
                    f"Kết quả thực nghiệm trên tập dữ liệu học thuật chứng minh độ chính xác và khả năng "
                    f"mở rộng cao hơn phương pháp cơ sở, mã tham chiếu {code}."
                )
            else:
                title = f"{topic['en_name']} — Empirical Study {k + 1}"
                terms = ", ".join(topic["en_terms"])
                vi_terms = ", ".join(topic["vi_terms"][:2])
                content = (
                    f"[{code}] {title}. This paper investigates {topic['en_name'].lower()} "
                    f"using key mechanisms including {terms} (Vietnamese focus: {vi_terms}). "
                    f"Experimental evaluation confirms strong accuracy, predictable latency, and "
                    f"reproducible quality under benchmark reference {code}."
                )

            tenant = "tenant-a" if (t_idx + k) % 3 != 0 else "tenant-b"
            owner = "user-alice" if tenant == "tenant-a" else "user-charlie"
            documents.append({
                "doc_id": doc_id,
                "title": title,
                "authors": _rand_authors(rng),
                "year": rng.randint(2022, 2026),
                "venue": rng.choice(VENUES),
                "language": lang,
                "topic": topic["id"],
                "abstract": content,
                "tenant_id": tenant,
                "owner_id": owner,
                "visibility": "tenant",
                "shared_with": [],
                "revoked_at": None,
                "source_type": "curated_academic",
            })
            chunks.append({
                "chunk_id": f"{doc_id}#p1",
                "doc_id": doc_id,
                "page": k + 1,
                "offset_start": 0,
                "offset_end": len(content),
                "content": content,
                "tenant_id": tenant,
                "owner_id": owner,
                "visibility": "tenant",
                "shared_with": [],
                "revoked_at": None,
            })

    # 2. Generate synthetic background haystack up to corpus_size
    n_bg = max(0, corpus_size - len(documents))
    for i in range(n_bg):
        doc_id = f"syn-{i + 1:06d}"
        lang = "vi" if i % 2 == 0 else "en"
        domain_tag = f"bg-domain-{(i % 50) + 1:02d}"
        if lang == "vi":
            w = rng.sample(SYN_FILLER_VI, 6)
            title = f"Báo cáo kỹ thuật {doc_id}: {w[0]} và {w[1]}"
            content = (
                f"{title}. Nghiên cứu mô tả cách tổ chức {w[2]} kết hợp {w[3]} "
                f"nhằm cải thiện {w[4]} trong bài toán {w[5]} tại mã thử nghiệm BG-{i + 1:06d}."
            )
        else:
            w = rng.sample(SYN_FILLER_EN, 6)
            title = f"Technical Report {doc_id}: {w[0]} and {w[1]}"
            content = (
                f"{title}. This study describes structuring {w[2]} together with {w[3]} "
                f"to improve {w[4]} for {w[5]} scenarios under background id BG-{i + 1:06d}."
            )
        tenant = "tenant-a" if i % 4 != 0 else "tenant-b"
        owner = "user-alice" if tenant == "tenant-a" else "user-charlie"
        documents.append({
            "doc_id": doc_id,
            "title": title,
            "authors": _rand_authors(rng),
            "year": rng.randint(2016, 2026),
            "venue": rng.choice(VENUES),
            "language": lang,
            "topic": domain_tag,
            "abstract": content,
            "tenant_id": tenant,
            "owner_id": owner,
            "visibility": "tenant",
            "shared_with": [],
            "revoked_at": None,
            "source_type": "synthetic",
        })
        chunks.append({
            "chunk_id": f"{doc_id}#p1",
            "doc_id": doc_id,
            "page": 1,
            "offset_start": 0,
            "offset_end": len(content),
            "content": content,
            "tenant_id": tenant,
            "owner_id": owner,
            "visibility": "tenant",
            "shared_with": [],
            "revoked_at": None,
        })

    # 3. Build 50 bilingual queries (25 Vietnamese + 25 English)
    queries: list[dict[str, Any]] = []
    # First 40 queries: 2 per topic (1 VI + 1 EN) -> lexical & semantic
    for idx, topic in enumerate(TOPICS):
        rel = topic_to_gold_docs[topic["id"]]
        queries.append({
            "query_id": f"q-vi-{idx + 1:02d}",
            "lang": "vi",
            "type": "semantic_vi" if idx % 2 == 0 else "lexical_vi",
            "topic": topic["id"],
            "text": (
                f"Phương pháp nào giải quyết {topic['vi_name'].lower()} và {topic['vi_terms'][0]}?"
                if idx % 2 == 0
                else f"{topic['vi_terms'][0]} {topic['vi_terms'][1]} {topic['vi_name']}"
            ),
            "relevant_doc_ids": rel,
        })
        queries.append({
            "query_id": f"q-en-{idx + 1:02d}",
            "lang": "en",
            "type": "semantic_en" if idx % 2 == 0 else "lexical_en",
            "topic": topic["id"],
            "text": (
                f"Which approach addresses {topic['en_name'].lower()} focusing on {topic['en_terms'][0]}?"
                if idx % 2 == 0
                else f"{topic['en_terms'][0]} {topic['en_terms'][1]} {topic['en_name']}"
            ),
            "relevant_doc_ids": rel,
        })

    # Add 10 targeted exact-code & cross-lingual queries (5 VI + 5 EN)
    for j in range(5):
        topic = TOPICS[j]
        rel = topic_to_gold_docs[topic["id"]]
        queries.append({
            "query_id": f"q-vi-xl-{j + 1:02d}",
            "lang": "vi",
            "type": "exact_code_or_crosslingual",
            "topic": topic["id"],
            "text": f"{topic['code']}-V2 {topic['en_terms'][0]} {topic['vi_terms'][2]}",
            "relevant_doc_ids": [rel[1]],
        })
        topic2 = TOPICS[j + 5]
        rel2 = topic_to_gold_docs[topic2["id"]]
        queries.append({
            "query_id": f"q-en-xl-{j + 1:02d}",
            "lang": "en",
            "type": "exact_code_or_crosslingual",
            "topic": topic2["id"],
            "text": f"{topic2['code']}-V1 {topic2['vi_terms'][0]} {topic2['en_terms'][2]}",
            "relevant_doc_ids": [rel2[0]],
        })

    assert len(queries) == 50, f"Expected 50 queries, got {len(queries)}"

    # 4. 20 recommendation seeds (1 per topic; expected neighbors = other 4 docs in same topic)
    seed_docs = [
        {
            "doc_id": topic_to_gold_docs[t["id"]][0],
            "topic": t["id"],
            "relevant_doc_ids": topic_to_gold_docs[t["id"]][1:],
        }
        for t in TOPICS
    ]

    return GeneratedDataset(documents=documents, chunks=chunks, queries=queries, seed_docs=seed_docs)
