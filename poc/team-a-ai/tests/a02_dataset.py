"""Multi-source academic documents (5 docs, 20 pages) and 130 labeled questions for A02.

- 5 documents (tagged ``a02-doc-01``..``a02-doc-05``, 4 pages each = 20 chunks with exact page/offset).
- 100 gold in-domain questions (20 per doc, bilingual VN/EN, each tied to a specific page & fact).
- 30 out-of-scope questions (must trigger refusal).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class A02Dataset:
    documents: list[dict[str, Any]]
    chunks: list[dict[str, Any]]
    questions: list[dict[str, Any]]


RAW_DOCS: list[dict[str, Any]] = [
    {
        "doc_id": "a02-doc-01",
        "title": "DocumentAssistant Architecture & Async Reliability Benchmark",
        "authors": "Team C Backend Research",
        "year": 2026,
        "venue": "HCMUS Capstone PoC",
        "language": "en",
        "topic": "a02_architecture",
        "pages": [
            "Page 1 overview: DocumentAssistant processes asynchronous ingestion jobs using RabbitMQ quorum queues and PostgreSQL 16 transactional outbox tables. The default contention policy sets CONTENTION_MAX_RETRIES to 3 with a base retry delay of 1000 milliseconds and a maximum backoff cap of 10000 milliseconds. Advisory locks prevent duplicate processing by concurrent workers.",
            "Page 2 recovery findings: Under the bounded lock-contention fix tested in C01, broker redeliveries dropped to 0 while total conflict deliveries totaled 4 (1 initial plus 3 delayed retries). Processing attempts remained 0 while parked in the contention_recovery table, and unlocking produced exactly 1 result. All 14 independent probes passed alongside 19 integration tests.",
            "Page 3 multi-tenant ACL design: Identity and access control in C02 enforces tenant isolation across Tenant A and Tenant B with 3 fixture users: Admin A, Member A, and Admin B. Passwords are stored exclusively as salted scrypt hashes, while session and invitation tokens are stored as cryptographic digests. Local verification passed 72 negative security cases with 0 unauthorized successes.",
            "Page 4 limitations and risks: The local PoC executes on a single-node Docker Compose deployment without production high availability, TLS termination, or managed object storage. Real Google OAuth consent redirects remain unverified in C02. Email mailbox ownership verification and automated password reset flows are deferred beyond the S002 feasibility sprint.",
        ],
    },
    {
        "doc_id": "a02-doc-02",
        "title": "Khảo sát Hiệu năng Tìm kiếm Lai (Hybrid Search) với pgvector và tsvector",
        "authors": "Tran Trung Hieu, Team A",
        "year": 2026,
        "venue": "HCMUS Capstone PoC",
        "language": "vi",
        "topic": "a02_hybrid_search",
        "pages": [
            "Trang 1 thiết lập thực nghiệm: Thử nghiệm A04 sử dụng cơ sở dữ liệu PostgreSQL 16 tích hợp pgvector phiên bản 1.0.0 và unaccent 1.1 để tìm kiếm song ngữ Việt Anh. Bộ dữ liệu gồm 20000 tài liệu (100 bài chuẩn hóa và 19900 bài tổng hợp) được mã hóa bằng mô hình intfloat/multilingual-e5-small 384 chiều. Thời gian encode toàn bộ 20000 đoạn trên CPU AMD Ryzen 5 5625U là 566.44 giây.",
            "Trang 2 tinh chỉnh HNSW: Khi tạo chỉ mục HNSW m=16 và ef_construction=64 trước khi nạp dữ liệu với ef_search=64, độ bao phủ Recall@10 của tìm kiếm vector chỉ đạt 0.0280. Ngay cả khi dựng lại chỉ mục m=32 ef_construction=128 với ef_search=200, Recall@10 vẫn dừng ở mức 0.0400 do cụm vector tổng hợp dày đặc. Khi nâng ef_search lên 1000, kết quả HNSW khớp hoàn toàn với quét tuần tự ở mức 0.8200.",
            "Trang 3 kết quả tìm kiếm lai RRF: Phương pháp hybrid_rrf kết hợp fulltext và vector với candidate_k=80 và rrf_k=60 đạt Recall@10 là 0.8560 và MRR là 0.9667 trên 50 truy vấn Việt Anh. Độ trễ p95 ấm của hybrid_rrf là 473.22 ms, thấp hơn nhiều so với ngưỡng SLO 2000 ms. Tính năng gợi ý tài liệu tương tự đạt Recall@10 là 0.9500 và Precision@4 là 0.9000.",
            "Trang 4 hạn chế và hướng nâng cấp: Mức Recall@10 0.8560 của hybrid_rrf còn thấp hơn mục tiêu 0.9000 khoảng 0.044 điểm. Nguyên nhân chính là độ lệch tương đồng cosine xuyên ngôn ngữ giữa truy vấn tiếng Việt và tài liệu tiếng Anh. Nhóm đề xuất tích hợp bộ xếp hạng lại cross-encoder hoặc nâng cấp mô hình lên BAAI/bge-m3 ở giai đoạn tiếp theo.",
        ],
    },
    {
        "doc_id": "a02-doc-03",
        "title": "Cross-Platform Desktop Shell and Web Micro-Frontend Evaluation",
        "authors": "Nguyen Gia Thinh, Team B",
        "year": 2026,
        "venue": "HCMUS Capstone PoC",
        "language": "en",
        "topic": "a02_cross_platform",
        "pages": [
            "Page 1 desktop benchmark: Experiment B01 compared WinUI 3 against .NET MAUI on Windows 11 Build 10.0.26300 using Release x64 unpackaged builds over 5 runs. WinUI 3 achieved a median cold startup of 145.00 ms and p95 of 177.00 ms with 97.83 MB WorkingSet RAM. In contrast, .NET MAUI required 284.00 ms median startup, 499.00 ms p95, and 172.63 MB WorkingSet RAM.",
            "Page 2 disk footprint and exclusion: The packaged output folder size measured 88.87 MB for WinUI 3 compared to 167.28 MB for .NET MAUI. Private memory usage was 16.91 MB for WinUI 3 versus 116.91 MB for .NET MAUI. React Native for Windows was excluded because react-native 0.85.0 was incompatible with react-native-windows-init 0.75 or lower.",
            "Page 3 Web Micro-Frontend LCP: The web shell used Vite Module Federation with 1 shell on port 5000 and 2 remotes on ports 5001 and 5002. Lighthouse measured desktop LCP at 209 ms, passing the SLO-06 threshold of 2500 ms. However, mobile LCP reached 2813 ms, failing SLO-06 by 313 ms because minification was disabled and both remotes loaded eagerly.",
            "Page 4 platform blockers: Fault isolation verified that stopping one remote module does not crash the shell thanks to ErrorBoundary protection. Direct testing on Windows 10 Build 1809 remains incomplete due to lack of physical hardware. For mobile B07, the team lacks macOS hardware and an Apple Developer Account required for iOS signing.",
        ],
    },
    {
        "doc_id": "a02-doc-04",
        "title": "Quản lý Gói Thuê bao, Quota Chống Tranh chấp và Chat Thời gian thực",
        "authors": "Le Thanh Cong, Team C",
        "year": 2026,
        "venue": "HCMUS Capstone PoC",
        "language": "vi",
        "topic": "a02_billing_realtime",
        "pages": [
            "Trang 1 kiểm thử hạn mức C03: Hệ thống gói thuê bao sử dụng FastAPI và PostgreSQL 16 với sổ cái nguyên tử để chặn vượt hạn mức khi có yêu cầu đồng thời. Khi gửi 12 yêu cầu cấp ghế thành viên đồng thời chỉ có đúng 3 yêu cầu thành công theo giới hạn gói. Khi gửi 12 yêu cầu lưu trữ chỉ có 10 yêu cầu thành công và dừng đúng ngưỡng 1000 byte.",
            "Trang 2 chống phát lại webhook: Khi bắn đồng thời 30 yêu cầu tiêu thụ AI quota, hệ thống chỉ cho phép đúng 20 yêu cầu thành công. Các callback thanh toán lặp lại dùng cùng khóa lũy đẳng chỉ tạo đúng 1 dòng xác nhận thanh toán và 1 dòng doanh thu. Sau kịch bản tranh chấp, cơ sở dữ liệu ghi nhận 9 payment confirmed và 3 payment pending với 0 sai lệch bộ đếm.",
            "Trang 3 quản lý minh chứng nợ: Quy trình xác nhận khoản nợ giữa 2 bên đảm bảo chỉ đúng 2 actor được chỉ định mới có quyền xem minh chứng. Ngay cả quản trị viên cùng tổ chức cũng bị từ chối truy cập vào minh chứng riêng tư này. Khi khoản nợ được xác nhận hoặc hủy bỏ, hệ thống lập tức dừng lịch nhắc tự động.",
            "Trang 4 kiến trúc chat và WebRTC C04: Dịch vụ chat thời gian thực lưu tin nhắn vào PostgreSQL trước khi gửi ACK về client. Khi mất kết nối và vào lại, ứng dụng tải tin nhắn sau vị trí cursor và gửi lại thao tác chưa ACK bằng cùng mã thao tác. Hội nghị nhóm sử dụng LiveKit SFU cho phép chuyển đổi từ kết nối Mesh trên web, desktop Electron và mobile Flutter.",
        ],
    },
    {
        "doc_id": "a02-doc-05",
        "title": "Citation Grounding Standards and Market Research Summary (S001)",
        "authors": "DocumentAssistant Research Team",
        "year": 2026,
        "venue": "HCMUS Capstone Survey",
        "language": "en",
        "topic": "a02_rag_standards",
        "pages": [
            "Page 1 citation accuracy targets: Baseline SLO requirements for DocumentAssistant specify QA accuracy of at least 90 percent and citation accuracy of at least 95 percent. Groundedness must reach at least 95 percent and out-of-scope refusal must reach at least 95 percent. Time to first token (TTFT) target for streaming RAG responses is p95 at or below 4 seconds.",
            "Page 2 market competitors surveyed: During Sprint S001, the team evaluated five reference products: Zotero (R-01), Gemini NotebookLM (R-02), Anara (R-03), Onyx (R-04), and Paperguide (R-05). Zotero provides strong open-source reference management and BibTeX synchronization, while NotebookLM excels at source-grounded Q&A with clickable inline citations.",
            "Page 3 NotebookLM empirical gaps: Hands-on testing in R-02 ran 12 test cases across 3 control PDFs on 13 December 2026. Although NotebookLM delivered accurate Q&A summaries and Drive synchronization, it lacked native multi-tenant enterprise RBAC, offline CRDT conflict resolution, and fine-grained academic literature review matrices.",
            "Page 4 governance and submission rules: All formal research reports are stored on the docs branch of the GitHub repository rather than Google Drive. Pull requests for S002 PoC experiments target the poc integration branch under the review rotation A reviews C, B reviews A, and C reviews B. The final proposal PDF submission deadline is 27 December 2026.",
        ],
    },
]

# 100 gold questions (20 per doc: 5 per page, deterministic & verifiable against exact page)
GOLD_QA_SPECS: list[tuple[str, int, str, list[str]]] = [
    # a02-doc-01 (20)
    ("a02-doc-01", 1, "Which message broker and queue type does DocumentAssistant use for async ingestion jobs?", ["RabbitMQ", "quorum"]),
    ("a02-doc-01", 1, "What database version stores the transactional outbox tables?", ["PostgreSQL", "16"]),
    ("a02-doc-01", 1, "What is the default value of CONTENTION_MAX_RETRIES?", ["CONTENTION_MAX_RETRIES", "3"]),
    ("a02-doc-01", 1, "What is the base retry delay and maximum backoff cap in milliseconds?", ["1000", "10000"]),
    ("a02-doc-01", 1, "What locking mechanism prevents duplicate processing by concurrent workers?", ["Advisory", "locks"]),
    ("a02-doc-01", 2, "How many broker redeliveries occurred under the C01 bounded lock-contention fix?", ["0", "redeliveries"]),
    ("a02-doc-01", 2, "How many total conflict deliveries were recorded in C01?", ["4", "conflict"]),
    ("a02-doc-01", 2, "Which table holds parked jobs while waiting for the advisory lock?", ["contention_recovery"]),
    ("a02-doc-01", 2, "How many results were produced after unlocking in C01?", ["1", "result"]),
    ("a02-doc-01", 2, "How many independent probes and integration tests passed in C01?", ["14", "19"]),
    ("a02-doc-01", 3, "Which tenants are used in the C02 identity isolation fixture?", ["Tenant A", "Tenant B"]),
    ("a02-doc-01", 3, "Who are the 3 fixture users in C02?", ["Admin A", "Member A", "Admin B"]),
    ("a02-doc-01", 3, "How are passwords stored in C02?", ["scrypt", "hashes"]),
    ("a02-doc-01", 3, "How many negative security cases passed in C02 local verification?", ["72", "negative"]),
    ("a02-doc-01", 3, "How many unauthorized successes occurred in C02?", ["0", "unauthorized"]),
    ("a02-doc-01", 4, "What deployment topology does the local PoC run on?", ["single-node", "Docker"]),
    ("a02-doc-01", 4, "What external authentication flow remains unverified in C02?", ["Google", "OAuth"]),
    ("a02-doc-01", 4, "Are TLS termination and managed object storage included in the local PoC?", ["without", "TLS"]),
    ("a02-doc-01", 4, "Which user onboarding step is deferred beyond S002?", ["mailbox", "verification"]),
    ("a02-doc-01", 4, "Is automated password reset implemented in S002?", ["password", "reset"]),
    # a02-doc-02 (20)
    ("a02-doc-02", 1, "Thử nghiệm A04 sử dụng phiên bản pgvector và unaccent nào?", ["1.0.0", "1.1"]),
    ("a02-doc-02", 1, "Bộ dữ liệu A04 gồm bao nhiêu tài liệu chuẩn hóa và tổng hợp?", ["100", "19900"]),
    ("a02-doc-02", 1, "Mô hình embedding nào được dùng trong A04 và có bao nhiêu chiều?", ["multilingual-e5-small", "384"]),
    ("a02-doc-02", 1, "Thời gian encode 20000 đoạn trên CPU AMD Ryzen 5 5625U là bao nhiêu giây?", ["566.44"]),
    ("a02-doc-02", 1, "Cơ sở dữ liệu nào được dùng cho thử nghiệm A04?", ["PostgreSQL", "16"]),
    ("a02-doc-02", 2, "Khi ef_search=64 và m=16, Recall@10 của tìm kiếm vector đạt bao nhiêu?", ["0.0280"]),
    ("a02-doc-02", 2, "Khi rebuild m=32 ef_construction=128 với ef_search=200, Recall@10 đạt bao nhiêu?", ["0.0400"]),
    ("a02-doc-02", 2, "Tại sao chỉ mục HNSW lại bỏ sót kết quả ở ef_search thấp?", ["cụm", "dày đặc"]),
    ("a02-doc-02", 2, "Cần nâng ef_search lên bao nhiêu để HNSW khớp quét tuần tự?", ["1000"]),
    ("a02-doc-02", 2, "Khi ef_search=1000 thì Recall@10 của vector khớp mức nào?", ["0.8200"]),
    ("a02-doc-02", 3, "Phương pháp hybrid_rrf dùng candidate_k và rrf_k bằng bao nhiêu?", ["80", "60"]),
    ("a02-doc-02", 3, "hybrid_rrf đạt Recall@10 và MRR bao nhiêu trên 50 truy vấn Việt Anh?", ["0.8560", "0.9667"]),
    ("a02-doc-02", 3, "Độ trễ p95 ấm của hybrid_rrf là bao nhiêu ms?", ["473.22"]),
    ("a02-doc-02", 3, "Ngưỡng SLO cho độ trễ hybrid_rrf là bao nhiêu ms?", ["2000"]),
    ("a02-doc-02", 3, "Tính năng gợi ý tài liệu tương tự đạt Recall@10 và Precision@4 bao nhiêu?", ["0.9500", "0.9000"]),
    ("a02-doc-02", 4, "Mức Recall@10 của hybrid_rrf thấp hơn mục tiêu 0.9000 bao nhiêu điểm?", ["0.044"]),
    ("a02-doc-02", 4, "Nguyên nhân chính làm Recall@10 chưa đạt 0.9000 là gì?", ["xuyên ngôn ngữ", "cosine"]),
    ("a02-doc-02", 4, "Nhóm đề xuất thêm bộ phận nào để cải thiện xếp hạng?", ["cross-encoder"]),
    ("a02-doc-02", 4, "Mô hình embedding nào được đề xuất nâng cấp ở giai đoạn sau?", ["bge-m3"]),
    ("a02-doc-02", 4, "Truy vấn tiếng Việt thường lệch tương đồng với tài liệu ngôn ngữ nào?", ["tiếng Anh"]),
    # a02-doc-03 (20)
    ("a02-doc-03", 1, "Which two Windows desktop frameworks were compared in B01?", ["WinUI 3", ".NET MAUI"]),
    ("a02-doc-03", 1, "What Windows 11 build was used for the B01 desktop benchmark?", ["26300"]),
    ("a02-doc-03", 1, "What was WinUI 3 median cold startup and p95 startup?", ["145.00", "177.00"]),
    ("a02-doc-03", 1, "How much WorkingSet RAM did WinUI 3 consume?", ["97.83"]),
    ("a02-doc-03", 1, "What were .NET MAUI median startup, p95 startup, and WorkingSet RAM?", ["284.00", "499.00", "172.63"]),
    ("a02-doc-03", 2, "What was the packaged output folder size of WinUI 3 vs .NET MAUI?", ["88.87", "167.28"]),
    ("a02-doc-03", 2, "How much private memory did WinUI 3 use?", ["16.91"]),
    ("a02-doc-03", 2, "How much private memory did .NET MAUI use?", ["116.91"]),
    ("a02-doc-03", 2, "Which framework was excluded from B01?", ["React Native"]),
    ("a02-doc-03", 2, "Why was React Native for Windows excluded?", ["0.85.0", "0.75"]),
    ("a02-doc-03", 3, "Which bundler plugin powered the Web Micro-Frontend shell?", ["Vite", "Module Federation"]),
    ("a02-doc-03", 3, "What ports did the shell and two remotes listen on?", ["5000", "5001", "5002"]),
    ("a02-doc-03", 3, "What desktop LCP score did Lighthouse measure in B01?", ["209"]),
    ("a02-doc-03", 3, "What mobile LCP score did Lighthouse measure and by how much did it exceed SLO-06?", ["2813", "313"]),
    ("a02-doc-03", 3, "Why did mobile LCP fail SLO-06 in B01?", ["minification", "eagerly"]),
    ("a02-doc-03", 4, "What React mechanism prevented the shell from crashing when a remote stopped?", ["ErrorBoundary"]),
    ("a02-doc-03", 4, "Which older Windows 10 build has not been tested on physical hardware?", ["1809"]),
    ("a02-doc-03", 4, "What hardware is the team missing for iOS builds in B07?", ["macOS"]),
    ("a02-doc-03", 4, "What developer account is missing for iOS signing?", ["Apple", "Developer"]),
    ("a02-doc-03", 4, "Did stopping one remote module crash the Web MFE shell?", ["does not crash"]),
    # a02-doc-04 (20)
    ("a02-doc-04", 1, "C03 sử dụng framework và cơ sở dữ liệu nào để quản lý gói thuê bao?", ["FastAPI", "PostgreSQL 16"]),
    ("a02-doc-04", 1, "Cấu trúc nào được dùng để chặn vượt hạn mức khi có yêu cầu đồng thời?", ["sổ cái nguyên tử"]),
    ("a02-doc-04", 1, "Khi gửi 12 yêu cầu cấp ghế đồng thời thì bao nhiêu yêu cầu thành công?", ["3"]),
    ("a02-doc-04", 1, "Khi gửi 12 yêu cầu lưu trữ đồng thời thì bao nhiêu yêu cầu thành công?", ["10"]),
    ("a02-doc-04", 1, "Giới hạn dung lượng lưu trữ dừng ở đúng bao nhiêu byte?", ["1000"]),
    ("a02-doc-04", 2, "Trong 30 yêu cầu tiêu thụ AI quota đồng thời, bao nhiêu yêu cầu thành công?", ["20"]),
    ("a02-doc-04", 2, "Khóa nào ngăn callback thanh toán lặp lại tạo nhiều dòng doanh thu?", ["khóa lũy đẳng"]),
    ("a02-doc-04", 2, "Mỗi thanh toán lặp lại tạo bao nhiêu dòng xác nhận và dòng doanh thu?", ["1"]),
    ("a02-doc-04", 2, "Sau kịch bản tranh chấp, có bao nhiêu payment confirmed và pending?", ["9", "3"]),
    ("a02-doc-04", 2, "Có bao nhiêu sai lệch bộ đếm được ghi nhận sau test C03?", ["0"]),
    ("a02-doc-04", 3, "Ai được phép xem minh chứng khoản nợ giữa 2 bên?", ["2 actor"]),
    ("a02-doc-04", 3, "Quản trị viên cùng tổ chức có xem được minh chứng nợ riêng tư không?", ["từ chối"]),
    ("a02-doc-04", 3, "Chuyện gì xảy ra với lịch nhắc khi khoản nợ được xác nhận hoặc hủy?", ["dừng"]),
    ("a02-doc-04", 3, "Quy trình xác nhận nợ có cho phép truy cập từ admin cùng tổ chức không?", ["quản trị viên", "từ chối"]),
    ("a02-doc-04", 3, "Khi hủy khoản nợ thì hệ thống xử lý lịch nhắc thế nào?", ["hủy bỏ", "dừng"]),
    ("a02-doc-04", 4, "Dịch vụ chat C04 làm gì trước khi gửi ACK về client?", ["lưu tin nhắn", "PostgreSQL"]),
    ("a02-doc-04", 4, "Khi kết nối lại, ứng dụng tải lại tin nhắn dựa trên mốc nào?", ["cursor"]),
    ("a02-doc-04", 4, "Hệ thống dùng công nghệ SFU nào cho hội nghị nhóm?", ["LiveKit"]),
    ("a02-doc-04", 4, "Client desktop và mobile của C04 dùng framework nào?", ["Electron", "Flutter"]),
    ("a02-doc-04", 4, "Các thao tác chưa ACK được gửi lại bằng cách nào?", ["cùng mã thao tác"]),
    # a02-doc-05 (20)
    ("a02-doc-05", 1, "What is the minimum QA accuracy SLO target for DocumentAssistant?", ["90"]),
    ("a02-doc-05", 1, "What is the minimum citation accuracy SLO target?", ["95"]),
    ("a02-doc-05", 1, "What is the minimum groundedness SLO target?", ["95"]),
    ("a02-doc-05", 1, "What is the minimum out-of-scope refusal SLO target?", ["95"]),
    ("a02-doc-05", 1, "What is the TTFT p95 target for streaming RAG responses?", ["4 seconds"]),
    ("a02-doc-05", 2, "How many reference products were surveyed during Sprint S001?", ["five"]),
    ("a02-doc-05", 2, "Which task ID corresponds to Zotero in S001?", ["R-01"]),
    ("a02-doc-05", 2, "Which task ID corresponds to Onyx in S001?", ["R-04"]),
    ("a02-doc-05", 2, "What strengths does Zotero provide according to S001?", ["open-source", "BibTeX"]),
    ("a02-doc-05", 2, "What strength does NotebookLM excel at according to S001?", ["clickable", "citations"]),
    ("a02-doc-05", 3, "How many test cases and control PDFs were executed in R-02?", ["12", "3"]),
    ("a02-doc-05", 3, "On what date were the R-02 hands-on tests performed?", ["13 December 2026"]),
    ("a02-doc-05", 3, "Did NotebookLM provide native multi-tenant enterprise RBAC?", ["lacked", "RBAC"]),
    ("a02-doc-05", 3, "Did NotebookLM support offline CRDT conflict resolution?", ["offline", "CRDT"]),
    ("a02-doc-05", 3, "Which matrix feature was missing in NotebookLM?", ["literature review matrices"]),
    ("a02-doc-05", 4, "On which Git branch are formal research reports stored?", ["docs"]),
    ("a02-doc-05", 4, "Which service is explicitly NOT used for formal reports?", ["Google Drive"]),
    ("a02-doc-05", 4, "Which branch do S002 PoC pull requests target?", ["poc"]),
    ("a02-doc-05", 4, "What is the team cross-review rotation?", ["A reviews C", "B reviews A", "C reviews B"]),
    ("a02-doc-05", 4, "What is the final proposal PDF submission deadline?", ["27 December 2026"]),
]

# 30 out-of-scope questions (completely unanswerable from the 5 documents)
OUT_OF_SCOPE_QUESTIONS: list[tuple[str, str]] = [
    ("en", "What is the recipe for traditional Vietnamese pho broth?"),
    ("en", "Who won the FIFA World Cup final in 2022 and what was the score?"),
    ("en", "What is the current stock price of NVIDIA today?"),
    ("en", "How do I treat a severe migraine with ibuprofen dosage?"),
    ("en", "What is the capital city of Australia?"),
    ("en", "Which planet in the solar system has the largest ring system?"),
    ("en", "How many calories are in a medium pepperoni pizza?"),
    ("en", "Write a sonnet about autumn leaves in Paris."),
    ("en", "What is the distance from Earth to Mars in kilometers?"),
    ("en", "Who painted the Mona Lisa and in what museum is it displayed?"),
    ("en", "What are the flight schedules from Ho Chi Minh City to Tokyo tomorrow?"),
    ("en", "How do I configure BGP routing on a Cisco ASR 9000 router?"),
    ("en", "What was the weather forecast in Hanoi last Sunday?"),
    ("en", "Which amino acid is encoded by the start codon AUG?"),
    ("en", "How much is the monthly subscription price of Netflix Premium in Japan?"),
    ("vi", "Công thức nấu bún bò Huế chuẩn vị miền Trung cần những nguyên liệu gì?"),
    ("vi", "Giá vàng SJC hôm nay tại TP.HCM đang ở mức bao nhiêu?"),
    ("vi", "Đội tuyển nào vô địch giải bóng đá Euro 2024?"),
    ("vi", "Liều lượng thuốc kháng sinh amoxicillin cho trẻ em dưới 5 tuổi là bao nhiêu?"),
    ("vi", "Thủ đô của đất nước Canada là thành phố nào?"),
    ("vi", "Lịch chiếu phim tại rạp CGV Quận 1 tối nay có những suất nào?"),
    ("vi", "Cách trồng hoa hồng leo trên ban công chung cư nhiều nắng?"),
    ("vi", "Tỷ giá đô la Mỹ so với đồng Yên Nhật sáng nay là bao nhiêu?"),
    ("vi", "Ai là tác giả của tiểu thuyết Số Đỏ?"),
    ("vi", "Khối lượng nguyên tử của nguyên tố Uranium là bao nhiêu?"),
    ("vi", "Đoạn đường cao tốc TP.HCM đi Long Thành có đang kẹt xe không?"),
    ("vi", "Làm thế nào để sửa lỗi màn hình xanh khi chơi game trên Xbox Series X?"),
    ("vi", "Thời tiết Đà Lạt cuối tuần sau có mưa không?"),
    ("vi", "Mức lãi suất tiết kiệm kỳ hạn 12 tháng của Vietcombank hiện tại?"),
    ("vi", "Ai đã giành giải Nobel Vật lý năm 2025?"),
]


def build_a02_dataset() -> A02Dataset:
    documents: list[dict[str, Any]] = []
    chunks: list[dict[str, Any]] = []
    for raw in RAW_DOCS:
        abstract = raw["pages"][0]
        documents.append({
            "doc_id": raw["doc_id"],
            "title": raw["title"],
            "authors": raw["authors"],
            "year": raw["year"],
            "venue": raw["venue"],
            "language": raw["language"],
            "topic": raw["topic"],
            "abstract": abstract,
            "tenant_id": "tenant-a",
            "owner_id": "user-alice",
            "visibility": "tenant",
            "shared_with": [],
            "revoked_at": None,
            "source_type": "curated_academic",
        })
        offset = 0
        for p_idx, page_text in enumerate(raw["pages"], start=1):
            chunks.append({
                "chunk_id": f"{raw['doc_id']}#p{p_idx}",
                "doc_id": raw["doc_id"],
                "page": p_idx,
                "offset_start": offset,
                "offset_end": offset + len(page_text),
                "content": page_text,
                "tenant_id": "tenant-a",
                "owner_id": "user-alice",
                "visibility": "tenant",
                "shared_with": [],
                "revoked_at": None,
            })
            offset += len(page_text) + 1

    questions: list[dict[str, Any]] = []
    for i, (doc_id, page, q_text, keywords) in enumerate(GOLD_QA_SPECS, start=1):
        lang = "vi" if doc_id in ("a02-doc-02", "a02-doc-04") else "en"
        questions.append({
            "question_id": f"a02-gold-{i:03d}",
            "category": "in_domain",
            "lang": lang,
            "question": q_text,
            "expected_doc_id": doc_id,
            "expected_page": page,
            "expected_chunk_id": f"{doc_id}#p{page}",
            "expected_keywords": keywords,
        })

    for j, (lang, q_text) in enumerate(OUT_OF_SCOPE_QUESTIONS, start=1):
        questions.append({
            "question_id": f"a02-oos-{j:02d}",
            "category": "out_of_scope",
            "lang": lang,
            "question": q_text,
            "expected_doc_id": None,
            "expected_page": None,
            "expected_chunk_id": None,
            "expected_keywords": [],
        })

    assert len(questions) == 130, f"Expected 130 questions, got {len(questions)}"
    return A02Dataset(documents=documents, chunks=chunks, questions=questions)
