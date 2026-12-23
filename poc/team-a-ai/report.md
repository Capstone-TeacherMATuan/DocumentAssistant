# Technical feasibility report — Team A (AI Research & PoC)

> Ghi chú phạm vi: bản này tổng hợp đầy đủ các mục **Hiếu Trần làm Lead (`A04`, `A02`, `A03`, `A08`)**. Các mục của **Võ Thiện Nhân (`A01`, `A05`, `A06`, `A07`)** sẽ được gộp bổ sung sau khi merge nhánh tương ứng (hiện `A01` đã có trên `origin/poc-team-a-a01`).

## Requirements and scope
- **A04 (P0):** `FR2-D01-09`, `FR2-D04-01..10`, `FR2-D12-18`, `NFR-19`, `SLO-03..05`, `SLO-14`, `SLO-29..30` — Full-text, Vector, Hybrid (RRF) và Recommendation trên 20.000 tài liệu VN/EN.
- **A02 (P0):** `FR2-D05-07..10`, `FR2-D05-20`, `FR2-D12-12`, `FR2-D12-18`, `NFR-15`, `SLO-14..17`, `SLO-25..28` — RAG citation, groundedness, open-page offset và refusal.
- **A03 (P0):** `FR2-D04-11`, `FR2-D05-11`, `FR2-D05-21`, `FR2-D07-03`, `FR2-D07-10`, `FR2-D07-15..17`, `FR2-D07-19`, `NFR-11`, `NFR-14`, `SLO-39` — Permission-aware RAG (2 tenants, 3 users, 36 negative cases).
- **A08 (P1):** `FR2-D05-19..24`, `FR2-D12-09..10` — Advanced RAG / agentic / citation graph (chưa thực nghiệm trong S002).

## Alternatives and selection
- **Chọn cho PoC & MVP:** **PostgreSQL 16 + `pgvector` (HNSW) + `tsvector` (`unaccent`/`simple`) + Hybrid RRF** + embedding local **`intfloat/multilingual-e5-small`** (384-dim). Lý do: đồng bộ PostgreSQL với Team C, gộp chung metadata + ACL + FTS + vector trong 1 DB để pre-filter quyền nguyên tử (A03), chi phí embedding = 0 VND.
- **Chưa chọn ở PoC (mở rộng sau):** Dedicated Vector DB (Qdrant/Milvus) và `cross-encoder` reranker (`bge-reranker-v2-m3`) để kéo `Recall@10` xuyên ngôn ngữ lên `≥ 0.90`.

## Experiment results and evidence links

| PoC | Trạng thái | Kết quả nổi bật | Evidence |
| --- | --- | --- | --- |
| **A04** (P0) | Đã đo 20k docs | `hybrid_rrf`: `Recall@10=0.8560`, `MRR=0.9667`, `warm p95=473.22ms`; `fulltext p95=281.49ms`; `vector_hnsw (ef=1000) p95=115.38ms`; `recommendation`: `Recall@10=0.9500`, `P@4=0.9000`, `p95=247.51ms`. Đã lưu lịch sử HNSW Run 1 (`0.0280`) & Run 2 (`0.0400`). | [experiments/A04/README.md](experiments/A04/README.md), [ADR-A04](experiments/A04/evidence/ADR-A04-retrieval-stack.md) |
| **A02** (P0) | Đã đo local (thiếu LLM API) | `Recall@5=0.9900`, `MRR=0.9567`, `Citation=0.9500`, `Groundedness=0.9500`, `Refusal=1.0000` (`30/30` OOS), `Retrieval p95=55.44ms`. `QA proxy=0.7000` (extractive không LLM). Live LLM `TTFT p95`: **`NOT VERIFIED`**. | [experiments/A02/README.md](experiments/A02/README.md) |
| **A03** (P0) | Đạt PoC local | **`36/36` negative cases PASS (`0` unauthorized canary leaks)**, **`8/8` positive cases PASS**, `53` redacted audit events (khớp fixture 2 tenants / 3 users của `C02`). | [experiments/A03/README.md](experiments/A03/README.md) |
| **A08** (P1) | Chưa thực nghiệm | Dừng ở mức design/ADR & ghi nhận blocker (`LLM_API_KEY` + ưu tiên P0). | [experiments/A08/README.md](experiments/A08/README.md) |

## Limitations and risks
- **A04:** `Recall@10 = 0.8560` thấp hơn mục tiêu `0.9000` khoảng `0.044` do lệch cosine xuyên ngôn ngữ VI↔EN và chưa có reranker. Chỉ mục HNSW cần tinh chỉnh `ef_search` (giá trị thấp `64`/`200` sụt recall mạnh trên nền vector tổng hợp dày đặc). Encode CPU mất `566.44s` cho 20k đoạn ngắn. Chưa đo tải `50 concurrent` (phối hợp C07).
- **A02:** Chưa có `LLM_API_KEY` tại thời điểm chạy → `Live LLM TTFT p95`, generative `QA ≥ 90%`, và hóa đơn token thực tế được đánh dấu **`NOT VERIFIED`**. Chế độ `extractive_local_baseline` có `5/100` false refusal.
- **A03:** Chưa gọi trực tiếp HTTP service `C02` của Team C (mới khớp fixture model). `AclVersionStore` & `ScopedRagCache` chạy in-memory (production cần Redis). Chưa bật PostgreSQL RLS.
- **A08:** Chưa triển khai thực nghiệm P1 do ưu tiên hoàn tất P0 trong S002 và thiếu `LLM_API_KEY`.

## Proposed architecture
- Một lõi **PostgreSQL 16 + `pgvector` + `tsvector`** dùng chung bảng `documents` và `chunks` (kèm cột `tenant_id`, `owner_id`, `visibility`, `shared_with`, `revoked_at`).
- Mọi truy vấn RAG/search/recommendation áp dụng **ACL pre-filtering trong SQL** kết hợp **`ScopedRagCache`** theo `(tenant_id, user_id, acl_version, workspace_id)` và **short-TTL HMAC Signed URL** có live DB re-check.
- Pipeline trích dẫn bắt buộc định dạng `[chunk_id|page=P]` và kiểm tra hậu kiểm (`verify_citations`) cùng **dual refusal guard**.

## Effort and cost
- **Chi phí thực tế trong PoC:** **0 VND** (model embedding local `intfloat/multilingual-e5-small` + Docker PostgreSQL local).
- **Chi phí LLM API ước tính (tham chiếu `gemini-2.0-flash`: `$0.10/1M` in, `$0.40/1M` out):** `130` câu hỏi A02 (`86,274` prompt / `4,252` completion tokens) ≈ **`$0.010328 USD`** (~260 VND; tương đương `~$0.08 USD / 1,000 queries`).
- **Effort bổ sung sau S002 (ước tính):** 2–3 engineer-days để ghép HTTP `C02` + Redis cho A03; 1–2 engineer-days tích hợp reranker & benchmark `live_llm` A02 khi có API key; GPU worker nếu ingest hàng loạt.

## Feasibility decision per requirement
- **A04 (Hybrid search & recommendation):** **Khả thi có điều kiện (~85–90%)** — MRR, Recommendation và Latency đều Đạt; cần thêm reranker/`bge-m3` để vượt `Recall@10 ≥ 0.90` xuyên ngôn ngữ.
- **A02 (RAG citation):** **Khả thi có điều kiện (~75–80% phần local)** — Retrieval, Citation, Groundedness và Refusal đều Đạt; chờ xác thực `live_llm` (`TTFT`, `QA ≥ 90%`).
- **A03 (Permission-aware RAG):** **Khả thi (~90%)** — `0` leak trên 36 ca phủ định; còn bước tích hợp HTTP live với `C02` và chuyển cache sang Redis.
- **A08 (Advanced RAG / citation graph):** **Chưa kiểm chứng (`NOT VERIFIED`)** — P1 dự phòng, chuyển sang giai đoạn sau S002.

## References
- `experiments/A04/evidence/ADR-A04-retrieval-stack.md`
- `experiments/A04/evidence/a04_summary.csv`, `experiments/A02/evidence/a02_summary.csv`, `experiments/A03/evidence/a03_summary.json`
- Team C C02 model: branch `poc-team-c-c02` (`docs/C02-ACL-MATRIX.md`)
