# A04 — Hybrid search & recommendation
Priority: P0
Status: Done (measured on 20,000 docs; MRR & Latency PASS, Recall@10 = 0.8560 vs 0.9000 target documented honestly)

## Owner / reviewer
- Owner (Lead): Trần Trung Hiếu (Team A — `hieu-tran-coding`)
- Co-owner: Võ Thiện Nhân (Team A)
- Reviewer: Team B (Nguyễn Gia Thịnh / Nguyễn Hưng Thịnh)

## Requirement IDs and research question
- FR / NFR / SLO: `FR2-D01-09`, `FR2-D04-01..10`, `FR2-D12-18`, `NFR-19`, `SLO-03`, `SLO-04`, `SLO-05`, `SLO-14`, `SLO-29`, `SLO-30`.
- Research question: Trên corpus **20.000 tài liệu song ngữ Việt/Anh**, **PostgreSQL 16 + `pgvector` (HNSW) + `tsvector` (`unaccent` + `simple`)** kết hợp **Reciprocal Rank Fusion (RRF)** có đáp ứng được chất lượng (`Recall@10 ≥ 0.90`, `MRR ≥ 0.80`) và độ trễ (`fulltext p95 ≤ 1s`, `semantic/recommend p95 ≤ 2s`) với chi phí API = 0 VND cho indexing hay không?

## Alternatives
- **Selected for PoC:** PostgreSQL 16 (`pgvector/pgvector:pg16`) + `unaccent`/`simple` `tsvector` GIN + `HNSW` cosine index + local multilingual embedding (`intfloat/multilingual-e5-small`, 384-dim). Lý do: khớp stack PostgreSQL của Team C, gộp chung lưu trữ metadata + ACL (A03) + FTS + vector trong 1 engine, không tốn phí API embedding.
- **Not selected in PoC (future option):** Dedicated Vector DB (Qdrant/Milvus) hoặc OpenSearch + cross-encoder reranker (`bge-reranker-v2-m3`) — giữ làm phương án mở rộng nếu quy mô vượt pilot hoặc cần đẩy cross-lingual `Recall@10 ≥ 0.90`.

## Setup (versions, machine, dataset)
- OS: Windows 10 Pro (Build 19045), CPU: AMD Ryzen 5 5625U (12 logical cores), RAM: 8 GB (WSL2 Docker VM ~3.5 GB).
- Runtime: Docker `29.10.2` (Linux containers, `E:\Docker\Docker`), Python `3.14.11` (`E:\venvs\team-a-ai`), `torch 2.16.0`, `sentence-transformers 6.3.0`, `psycopg 3.3.10`, `pgvector 0.5.1`.
- Database: `pgvector/pgvector:pg16` (`vector 1.0.0`, `unaccent 1.1`, `pg_trgm 1.6`), port `5434`.
- Embedding model: `intfloat/multilingual-e5-small` (384-dim, CPU, `passage:` / `query:` prefix, local cache `E:\cache\hf`).
- Dataset (`seed=42`, xem `evidence/dataset_manifest.json`):
  - **20.000 tài liệu / 20.000 chunks** (10.000 VI, 10.000 EN): gồm **100 bài `curated_academic`** (20 chủ đề × 5 bài song ngữ) + **19.900 bài `synthetic`** làm nền nhiễu.
  - **50 truy vấn có nhãn** (25 VI, 25 EN): trộn `lexical`, `semantic`, `exact_code_or_crosslingual`.
  - **20 seed documents** cho bài toán recommendation (mỗi seed có 4 bài cùng chủ đề làm nhãn đúng).

## Reproduction commands
Từ thư mục gốc repo:
```powershell
# 1. Khởi động PostgreSQL 16 + pgvector
cd poc/team-a-ai
docker compose up -d --wait

# 2. Chạy benchmark 1 lệnh (tự sinh dataset, encode/cache embedding, ingest, đo cold/warm & recommendation, xuất CSV/JSON)
$env:HF_HOME = "E:\cache\hf"
E:\venvs\team-a-ai\Scripts\python.exe tests/run_a04.py --corpus-size 20000 --ef-search 1000
```
*(Nếu đã nạp DB và muốn đo lại không ingest lại, thêm `--skip-ingest`; muốn dựng lại HNSW sau bulk load, thêm `--rebuild-hnsw`.)*

## Test cases and acceptance thresholds
- `fulltext`: `Recall@10 ≥ 0.90`, `MRR ≥ 0.80`, `p95 ≤ 1000 ms`.
- `vector_hnsw` / `vector_exact`: `Recall@10 ≥ 0.90`, `MRR ≥ 0.80`, `p95 ≤ 2000 ms`.
- `hybrid_rrf` (`candidate_k=80, rrf_k=60`): `Recall@10 ≥ 0.90`, `MRR ≥ 0.80`, `p95 ≤ 2000 ms`.
- `recommendation` (20 seed docs, top-10): `p95 ≤ 2000 ms`.

## Actual results (Run 3 — final, `m=32, ef_construction=128, ef_search=1000`)
- Chi phí chuẩn bị dữ liệu: Load model `22.34s` (cold) / Encode 20.000 docs trên CPU: **`566.44s`** (cached `0.115s` khi chạy lại) / Ingest 20.000 docs + index: **`33.71s`** / Rebuild HNSW (`m=32, ef_construction=128`): **`15.54s`** (`41 MB`).

| Phase | Method | Recall@10 | MRR | p50 (ms) | p95 (ms) | MRR ≥ 0.80 | Latency SLO | Recall ≥ 0.90 |
| --- | --- | ---: | ---: | ---: | ---: | :---: | :---: | :---: |
| cold | `fulltext` | `0.7880` | `1.0000` | `269.01` | `488.92` | PASS | PASS (≤1000ms) | FAIL (-0.112) |
| cold | `vector_hnsw` | `0.8200` | `0.9267` | `131.92` | `195.45` | PASS | PASS (≤2000ms) | FAIL (-0.080) |
| cold | `vector_exact` | `0.8200` | `0.9267` | `151.52` | `220.38` | PASS | PASS (≤2000ms) | FAIL (-0.080) |
| cold | **`hybrid_rrf`** | **`0.8560`** | **`0.9667`** | `330.92` | `458.54` | **PASS** | **PASS (≤2000ms)** | FAIL (-0.044) |
| warm | `fulltext` | `0.7880` | `1.0000` | `176.36` | `281.49` | PASS | PASS (≤1000ms) | FAIL (-0.112) |
| warm | `vector_hnsw` | `0.8200` | `0.9267` | `104.88` | **`115.38`** | PASS | PASS (≤2000ms) | FAIL (-0.080) |
| warm | `vector_exact` | `0.8200` | `0.9267` | `137.44` | `170.51` | PASS | PASS (≤2000ms) | FAIL (-0.080) |
| warm | **`hybrid_rrf`** | **`0.8560`** | **`0.9667`** | `356.03` | `473.22` | **PASS** | **PASS (≤2000ms)** | FAIL (-0.044) |
| warm | **`recommendation`** | **`0.9500`** | `P@4=0.9000` | `219.15` | **`247.51`** | — | **PASS (≤2000ms)** | — |

### HNSW Tuning Finding (bảo toàn đầy đủ log 3 lần chạy)
| Run | HNSW Config | `vector_hnsw` Recall@10 | `vector_hnsw` MRR | Warm p95 (ms) | Ghi chú |
| --- | --- | ---: | ---: | ---: | --- |
| Run 1 (`evidence/run1_hnsw_unbuilt/`) | `m=16, ef_construction=64, ef_search=64` (tạo index trước ingest) | `0.0280` | `0.0400` | `10.76` | **FAIL** — HNSW bỏ sót cụm `gold` do 19.900 vector nền `syn-*` phân bố dày đặc (`cos ~0.85–0.89`) |
| Run 2 (`evidence/run2_hnsw_ef200/`) | `m=32, ef_construction=128, ef_search=200` (rebuild sau ingest) | `0.0400` | `0.0400` | `12.29` | **FAIL** — tự truy vấn `gold-rag_citation-02` vẫn bị kẹt trong cụm `syn-*` |
| Run 3 (final) | `m=32, ef_construction=128, ef_search=1000` | **`0.8200`** | **`0.9267`** | **`115.38`** | **Khớp 100% `vector_exact` (`0.8200 / 0.9267`) và nhanh hơn 32% ở warm p95** |

## Raw evidence links
- `evidence/a04_summary.csv`
- `evidence/a04_per_query.csv`
- `evidence/a04_recommendation.csv`
- `evidence/a04_environment.json`
- `evidence/dataset_manifest.json`
- `evidence/queries_a04.jsonl`
- `evidence/ADR-A04-retrieval-stack.md`
- `evidence/run1_hnsw_unbuilt/` (lịch sử Run 1)
- `evidence/run2_hnsw_ef200/` (lịch sử Run 2)

## Limitations / blockers
- **Recall@10 của `hybrid_rrf` đạt `0.8560` (thấp hơn mục tiêu `0.9000` khoảng `0.044`):** nguyên nhân chính là các truy vấn đơn ngữ (ví dụ câu VI) lấy tốt 2 tài liệu VI ở top đầu nhưng bỏ sót 1–2 tài liệu EN cùng chủ đề do độ lệch cosine xuyên ngôn ngữ của `multilingual-e5-small` và PoC chưa có bước rerank.
- **Dữ liệu synthetic nền mật độ cao:** 19.900 bài nền sinh từ template tạo ra hiệu ứng *hubness* trong không gian embedding; trên dữ liệu học thuật thực tế phân tán hơn, `ef_search` có thể thấp hơn nhưng cần kiểm chứng lại bằng corpus thật (`NOT VERIFIED` trên tải 100k docs / 50 concurrent).
- **Encoding trên CPU:** mất `566.44s` cho 20k đoạn ngắn (`~35 docs/s`); khi triển khai thật cần worker GPU hoặc batch API.

## Decision and estimated effort/cost
- **Decision:** **Khả thi có điều kiện** — chọn **PostgreSQL 16 + `pgvector` (`HNSW` có tinh chỉnh `ef_search`) + `tsvector` (`unaccent`/`simple`) + Hybrid RRF** làm stack tìm kiếm chuẩn cho DocumentAssistant (xem `evidence/ADR-A04-retrieval-stack.md`). Ở giai đoạn triển khai, bổ sung **reranker** (`cross-encoder`) hoặc nâng model lên `BAAI/bge-m3` để đẩy `Recall@10 ≥ 0.90` trên truy vấn xuyên ngôn ngữ.
- **Effort / Cost:** 0 VND chi phí API embedding/hạ tầng local (dùng model local + Docker PostgreSQL). Thời gian triển khai PoC thực tế: ~0.5 ngày. Dự toán production (minh họa): cùng cụm PostgreSQL với Team C (không cần trả phí thêm Vector DB riêng ở quy mô ≤ 100k docs).
