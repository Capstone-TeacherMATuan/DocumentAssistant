# Technical feasibility report — Team A (AI Research & PoC)

> Ghi chú phạm vi: bản này tổng hợp đầy đủ các mục `A01` đến `A06` và `A08`, chưa có báo cáo cho `A07`.

## Requirements and scope
- **A04 (P0):** `FR2-D01-09`, `FR2-D04-01..10`, `FR2-D12-18`, `NFR-19`, `SLO-03..05`, `SLO-14`, `SLO-29..30` — Full-text, Vector, Hybrid (RRF) và Recommendation trên 20.000 tài liệu VN/EN.
- **A02 (P0):** `FR2-D05-07..10`, `FR2-D05-20`, `FR2-D12-12`, `FR2-D12-18`, `NFR-15`, `SLO-14..17`, `SLO-25..28` — RAG citation, groundedness, open-page offset và refusal.
- **A03 (P0):** `FR2-D04-11`, `FR2-D05-11`, `FR2-D05-21`, `FR2-D07-03`, `FR2-D07-10`, `FR2-D07-15..17`, `FR2-D07-19`, `NFR-11`, `NFR-14`, `SLO-39` — Permission-aware RAG (2 tenants, 3 users, 36 negative cases).
- **A08 (P1):** `FR2-D05-19..24`, `FR2-D12-09..10` — Advanced RAG / agentic / citation graph (chưa thực nghiệm trong S002).
- **A01 (P0):** `FR2-D02-01`, `FR2-D02-02`, `FR2-D02-07`, `FR2-D02-15`, `FR2-D02-16`, `FR2-D02-19`, `FR2-D02-21`, `FR2-D02-22` - Ingestion, OCR và multimodal 
- **A05 (P0):** `FR2-D05-06`, `FR2-D05-17`, `FR2-D05-18`, `FR2-D06-07` - Tóm tắt và tạo literature matrix
- **A06 (P0):** `FR2-D02-11`, `FR2-D05-15`, `FR2-D05-16`, `FR2-D12-11` - Kiểm tra similarity và duplicate
- **A07 (P1):** `FR2-D02-03`, `FR2-D02-04`, `FR2-D02-12`, `FR2-D05-01..05`, `FR2-D05-12..14`, `FR2-D09-06`, `FR2-D12-05..07` - Trích xuất metadata, glossary và phân loại tài liệu (chưa thực nghiệm trong S002)

## Alternatives and selection
- **Chọn cho PoC & MVP:** 
    + **Ingestion / OCR (A01)**: Chọn mô hình hybrid — `PyMuPDF` + `python-docx` + `Tesseract` `vie+eng` (local, $0.00), chỉ gọi Gemini Multimodal cho bảng/biểu đồ.
    + **Lưu trữ& Retrival (A02-A04)**: **PostgreSQL 16 + `pgvector` (HNSW) + `tsvector` (`unaccent`/`simple`) + Hybrid RRF** + embedding local **`intfloat/multilingual-e5-small`** (384-dim). Lý do: đồng bộ PostgreSQL với Team C, gộp chung metadata + ACL + FTS + vector trong 1 DB để pre-filter quyền nguyên tử (A03), chi phí embedding = 0 VND. 
    + **Summary / Matrix (A05)**: **Gemini REST** (`gemini-3.5-flash-lite`) + Structured JSON Output + verbatim citation verify + `map_reduce_hierarchical` (có fallback `extractive_local_baseline`).
    + **Similarity / Dedup (A06)**: Chọn chạy local (SHA-256 / DOI / fuzzy title + k-shingle verbatim + multilingual-e5-small cosine, semantic_threshold = 0.86 để giữ FP = 0).
- **Chưa chọn ở PoC (mở rộng sau):** 
    + Dedicated Vector DB (Qdrant/Milvus) và `cross-encoder` reranker (`bge-reranker-v2-m3`) để kéo `Recall@10` xuyên ngôn ngữ lên `≥ 0.90`.
    + **Ingestion / OCR (A01)**: Fallback OCR sang sử dụng Gemini Multimodal cho ảnh scan khó đọc để kéo `CER <= 5%`

## Experiment results and evidence links
| PoC | Trạng thái | Kết quả nổi bật | Evidence |
| --- | --- | --- | --- |
| **A04** (P0) | Đã đo 20k docs | `hybrid_rrf`: `Recall@10=0.8560`, `MRR=0.9667`, `warm p95=473.22ms`; `fulltext p95=281.49ms`; `vector_hnsw (ef=1000) p95=115.38ms`; `recommendation`: `Recall@10=0.9500`, `P@4=0.9000`, `p95=247.51ms`. Đã lưu lịch sử HNSW Run 1 (`0.0280`) & Run 2 (`0.0400`). | [experiments/A04/README.md](experiments/A04/README.md), [ADR-A04](experiments/A04/evidence/ADR-A04-retrieval-stack.md) |
| **A02** (P0) | Đã đo local (thiếu LLM API) | `Recall@5=0.9900`, `MRR=0.9567`, `Citation=0.9500`, `Groundedness=0.9500`, `Refusal=1.0000` (`30/30` OOS), `Retrieval p95=55.44ms`. `QA proxy=0.7000` (extractive không LLM). Live LLM `TTFT p95`: **`NOT VERIFIED`**. | [experiments/A02/README.md](experiments/A02/README.md) |
| **A03** (P0) | Đạt PoC local | **`36/36` negative cases PASS (`0` unauthorized canary leaks)**, **`8/8` positive cases PASS**, `53` redacted audit events (khớp fixture 2 tenants / 3 users của `C02`). | [experiments/A03/README.md](experiments/A03/README.md) |
| **A08** (P1) | Chưa thực nghiệm | Dừng ở mức design/ADR & ghi nhận blocker (`LLM_API_KEY` + ưu tiên P0). | [experiments/A08/README.md](experiments/A08/README.md) |
| **A01** (P0) | Đã chạy và đo trên 23 docs, 5 câu hỏi với ảnh/bảng | Text `p95 = 0.2704s/30p`, Scan OCR `p95 = 39.5926s/20p`, CER `mean 4.286%` / `p50 3.19%` / `p95 10.9885%`; Multimodal QA `4/5` (`47.96 VND`) | [experiments/A01/README.md](experiments/A01/README.md) |
| **A05** (P0) | Đã đo bằng LLM API | Field accuracy `0.96`, Summary `p95 = 14.7951s/30p`, Matrix 5×5 `p95 = 7.3976s` | [experiments/A05/README.md](experiments/A05/README.md) |
| **A06** (P0) | Đã đo local | Precision `1.0`, recall `0.9571`, Draft 5.000w `p95 = 3.4902s`, File dedup accuracy `4/4`, ACL negative leaks `0` | [experiments/A06/README.md](experiments/A06/README.md) |

## Limitations and risks
- **A01:** CER p95 = 10.99% do 2 ảnh EN nhiễu (en4, en5); cần tiền xử lý ảnh + fallback VLM. Ca mm_05 cho thấy phép tính toán số liệu nên xử lý thủ công thay vì giao hoàn toàn cho LLM.
- **A04:** `Recall@10 = 0.8560` thấp hơn mục tiêu `0.9000` khoảng `0.044` do lệch cosine xuyên ngôn ngữ VI↔EN và chưa có reranker. Chỉ mục HNSW cần tinh chỉnh `ef_search` (giá trị thấp `64`/`200` sụt recall mạnh trên nền vector tổng hợp dày đặc). Encode CPU mất `566.44s` cho 20k đoạn ngắn. Chưa đo tải `50 concurrent` (phối hợp C07).
- **A02:** Chưa có `LLM_API_KEY` tại thời điểm chạy → `Live LLM TTFT p95`, generative `QA ≥ 90%`, và hóa đơn token thực tế được đánh dấu **`NOT VERIFIED`**. Chế độ `extractive_local_baseline` có `5/100` false refusal.
- **A03:** Chưa gọi trực tiếp HTTP service `C02` của Team C (mới khớp fixture model). `AclVersionStore` & `ScopedRagCache` chạy in-memory (production cần Redis). Chưa bật PostgreSQL RLS.
- **A05:** Độ sâu literature matrix chờ GVHD xác nhận (CTX-06 / R11); benchmark dùng dữ liệu synthetic sạch, cần thử thêm PDF thật từ A01.
- **A06:** SLO-23 mới đo trên 201 docs local, chưa xác thực tải 20k docs trên PostgreSQL HNSW (--mode db). Kết quả chỉ mang tính tham khảo, không kết luận đạo văn.
- **A08:** Chưa triển khai thực nghiệm P1 do ưu tiên hoàn tất P0 trong S002 và thiếu `LLM_API_KEY`.

## Proposed architecture
- Một lõi **PostgreSQL 16 + `pgvector` + `tsvector`** dùng chung bảng `documents` và `chunks` (kèm cột `tenant_id`, `owner_id`, `visibility`, `shared_with`, `revoked_at`).
- Mọi truy vấn RAG/search/recommendation áp dụng **ACL pre-filtering trong SQL** kết hợp **`ScopedRagCache`** theo `(tenant_id, user_id, acl_version, workspace_id)` và **short-TTL HMAC Signed URL** có live DB re-check.
- Pipeline trích dẫn bắt buộc định dạng `[chunk_id|page=P]` và kiểm tra hậu kiểm (`verify_citations`) cùng **dual refusal guard**.
- Tiếp nhận & trích xuất văn bản: Trích xuất nội dung tài liệu bằng `PyMuPDF`, `python-docx`, OCR bằng `Tesseract vie+eng` có tiền xử lý ảnh, fallback sử dụng VLM khi ảnh scan có độ tin cậy thấp.
- Chống trùng lặp file: Trước khi nạp vào cơ sở dữ liệu, tài liệu đi qua bước kiểm tra trùng lặp theo `SHA-256`, `DOI` và độ tương đồng tiêu đề (`fuzzy title`).

## Effort and cost
- **Chi phí thực tế trong PoC:** **A02-A04, A08**: **0 VND** (model embedding local `intfloat/multilingual-e5-small` + Docker PostgreSQL local). **A01**: **47.96 VND** (cho 5 câu multimodal QA), **A05**: **422.61 VND** (10 matrix 5x5)
- **Chi phí LLM API ước tính (tham chiếu `gemini-2.0-flash`: `$0.10/1M` in, `$0.40/1M` out):** `130` câu hỏi A02 (`86,274` prompt / `4,252` completion tokens) ≈ **`$0.010328 USD`** (~260 VND; tương đương `~$0.08 USD / 1,000 queries`).
- **Effort bổ sung sau S002 (ước tính):** 2–3 engineer-days để ghép HTTP `C02` + Redis cho A03; 1–2 engineer-days tích hợp reranker & benchmark `live_llm` A02 khi có API key; GPU worker nếu ingest hàng loạt;

## Feasibility decision per requirement
- **A04 (Hybrid search & recommendation):** **Khả thi có điều kiện (~85–90%)** — MRR, Recommendation và Latency đều Đạt; cần thêm reranker/`bge-m3` để vượt `Recall@10 ≥ 0.90` xuyên ngôn ngữ.
- **A02 (RAG citation):** **Khả thi có điều kiện (~75–80% phần local)** — Retrieval, Citation, Groundedness và Refusal đều Đạt; chờ xác thực `live_llm` (`TTFT`, `QA ≥ 90%`).
- **A03 (Permission-aware RAG):** **Khả thi (~90%)** — `0` leak trên 36 ca phủ định; còn bước tích hợp HTTP live với `C02` và chuyển cache sang Redis.
- **A08 (Advanced RAG / citation graph):** **Chưa kiểm chứng (`NOT VERIFIED`)** — P1 dự phòng, chuyển sang giai đoạn sau S002.
- **A01**: **Khả thi có điều kiện (~85–90%)** — Đạt tốc độ và VI CER (`≤ 4.75%`); thêm tiền xử lý ảnh/VLM fallback để kéo CER `p95 ≤ 5%`.
- **A05**: **Khả thi (~90%)** — Đã đạt SLO với chi phí tương đối thấp (khoảng `422.61 VND` cho benchmark); chờ thử lại trên PDF thật.
- **A06**: **Khả thi có điều kiện (~70-75%)**: Đạt toàn bộ SLO trên local 201 docs ($0.00); cần đo lại --mode db trên corpus 20k docs và trên tài liệu thật.

## References
- `experiments/A04/evidence/ADR-A04-retrieval-stack.md`
- `experiments/A04/evidence/a04_summary.csv`, `experiments/A02/evidence/a02_summary.csv`, `experiments/A03/evidence/a03_summary.json`
- Team C C02 model: branch `poc-team-c-c02` (`docs/C02-ACL-MATRIX.md`)
