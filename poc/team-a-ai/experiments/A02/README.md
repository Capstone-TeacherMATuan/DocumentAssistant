# A02 — RAG citation
Priority: P0
Status: Done — Local retrieval/citation/refusal pipeline verified (`extractive_local_baseline`); Live LLM API (`TTFT` / generative QA / actual billing) `NOT VERIFIED (no LLM_API_KEY)`

## Owner / reviewer
- Owner (Lead): Trần Trung Hiếu (Team A — `hieu-tran-coding`)
- Co-owner: Võ Thiện Nhân (Team A)
- Reviewer: Team B (Nguyễn Gia Thịnh / Nguyễn Hưng Thịnh)

## Requirement IDs and research question
- FR / NFR / SLO: `FR2-D05-07..10`, `FR2-D05-20`, `FR2-D12-12`, `FR2-D12-18`, `NFR-15`, `SLO-14..17`, `SLO-25..28`.
- Research question: Pipeline RAG trên **PostgreSQL 16 + `pgvector` + `tsvector` hybrid RRF** có đạt được độ chính xác truy xuất, trích dẫn chính xác `doc_id / page / offset` (`≥ 95%`), độ bám sát nguồn (`groundedness ≥ 95%`), và từ chối ngoài nguồn (`refusal ≥ 95%`) hay không?

## Alternatives / modes
- **`extractive_local_baseline` *(đã chạy thực đo hôm nay)*:** Dùng retrieval hybrid thật trên PostgreSQL `pgvector` + chọn câu trích xuất có kiểm tra ngưỡng `cosine similarity ≥ 0.80` và `lexical overlap ≥ 0.18`. Không tốn phí API.
- **`live_llm` *(sẵn sàng trong `src/rag.py`, chờ API key)*:** Đã viết sẵn REST client cho Gemini (`gemini-2.0-flash`) và OpenAI (`gpt-4o-mini`). Khi điền `LLM_API_KEY` vào `poc/team-a-ai/.env` và chạy lại cùng lệnh, script sẽ tự chuyển sang chế độ đo TTFT/token/cost thật.

## Setup (versions, machine, dataset)
- Runtime: PostgreSQL 16 (`pgvector/pgvector:pg16`, port `5434`), Python `3.14.11` (`E:\venvs\team-a-ai`), `intfloat/multilingual-e5-small` (384-dim, CPU).
- Dataset (`tests/a02_dataset.py`, lưu tại `evidence/a02_questions.jsonl`):
  - **5 tài liệu đa nguồn** (`a02-doc-01`..`a02-doc-05`, song ngữ EN/VI, 4 trang/tài liệu = **20 chunks** có `page`, `offset_start`, `offset_end`).
  - **100 câu hỏi gold trong nguồn** (20 câu/tài liệu, 5 câu/trang).
  - **30 câu hỏi ngoài nguồn** (15 EN + 15 VI) để đo tỷ lệ từ chối (`refusal`).
  - **1 kiểm thử context dài:** gộp toàn bộ 5 tài liệu (`~1.790 tokens` ước lượng).

## Reproduction commands
Từ thư mục gốc repo:
```powershell
cd poc/team-a-ai
docker compose up -d --wait
$env:HF_HOME = "E:\cache\hf"
E:\venvs\team-a-ai\Scripts\python.exe tests/run_a02.py
```
*(Để chạy chế độ LLM thật: sao chép `.env.example` thành `.env`, điền `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, rồi chạy lại đúng lệnh trên.)*

## Test cases and acceptance thresholds
- `Recall@5 ≥ 0.90`, `MRR ≥ 0.80`
- `QA ≥ 90%`, `Citation accuracy ≥ 95%`, `Groundedness ≥ 95%`, `Refusal ≥ 95%`
- `TTFT p95 ≤ 4000 ms` (chỉ áp dụng khi có `live_llm`)

## Actual results (`extractive_local_baseline` — real PostgreSQL retrieval)

| Metric | Actual | Threshold | Status |
| --- | ---: | :---: | :---: |
| `Recall@5` (20-page multi-source corpus) | **`0.9900`** | `≥ 0.90` | **PASS** |
| `MRR` | **`0.9567`** | `≥ 0.80` | **PASS** |
| `Citation accuracy` (`doc_id`, `page`, `offset`) | **`0.9500`** | `≥ 0.95` | **PASS** |
| `Groundedness` (verbatim in retrieved chunk) | **`0.9500`** | `≥ 0.95` | **PASS** |
| `Out-of-scope refusal rate` (30 OOS) | **`1.0000`** (30/30) | `≥ 0.95` | **PASS** |
| `False refusals` (100 in-domain) | `5` | minimize | INFO |
| `Retrieval latency p50 / p95` | `35.63 ms / 55.44 ms` | `≤ 2000 ms` | **PASS** |
| `QA match` *(single-sentence extractive proxy)* | `0.7000` | `≥ 0.90` | **FAIL** *(xem giới hạn)* |
| `Live LLM TTFT p95` | `N/A` | `≤ 4000 ms` | **NOT VERIFIED** *(no `LLM_API_KEY`)* |
| `Long-context total tokens` (all 5 docs) | `~1,790` tokens | fits 128k/1M window | INFO |
| `Total est. tokens` (130 queries) | `86,274` in / `4,252` out | — | INFO |
| `Est. API cost` (`gemini-2.0-flash` rates) | **`$0.010328` USD** | indicative | INFO |

## Raw evidence links
- `evidence/a02_summary.csv`
- `evidence/a02_results.csv`
- `evidence/a02_open_page_demo.json` (demo citation trỏ đúng `doc_id`, `page`, `offset_start`, `offset_end`, `excerpt`)
- `evidence/a02_questions.jsonl`
- `evidence/a02_environment.json`

## Limitations / blockers
- **Chưa có `LLM_API_KEY` tại thời điểm chạy (23/12/2026):** `Live LLM TTFT p95`, chất lượng trả lời tổng hợp (generative QA), và hóa đơn token thực tế được đánh dấu trung thực là **`NOT VERIFIED`**.
- **`QA match = 0.7000` ở chế độ extractive proxy:** do baseline không dùng LLM chỉ chọn **1 câu đơn** có overlap từ vựng cao nhất trong chunk top-1, nên một số câu hỏi có thể khớp đúng trang (`Recall@5 = 0.99`) nhưng chọn nhầm câu bên cạnh hoặc câu bị false-refusal (`5/100`). Cần đo lại bằng LLM thật khi có API key để xác nhận mục tiêu `QA ≥ 90%`.
- **Corpus kiểm chứng gọn (5 docs / 20 trang):** `offset`/`page` là tọa độ chuẩn hóa trong PoC; khi ghép với A01 (OCR PDF scan) cần kiểm chứng thêm sai lệch tọa độ trang/dòng.

## Decision and estimated effort/cost
- **Decision:** **Khả thi có điều kiện** — phần lõi **retrieval + strict citation verification + open-page offset + refusal guard** đã chạy thật và đạt đủ các ngưỡng (`Recall@5 = 0.99`, `MRR = 0.9567`, `Citation = 0.95`, `Groundedness = 0.95`, `Refusal = 1.00`, `p95 = 55.44 ms`). Còn bước xác thực **live LLM API** (`TTFT ≤ 4s`, `QA ≥ 90%`) khi nhóm cấp `LLM_API_KEY`.
- **Estimated API cost:** Với đơn giá tham chiếu `gemini-2.0-flash` (`$0.10/1M` input, `$0.40/1M` output), **130 câu hỏi** tốn khoảng **`$0.0103 USD` (~260 VND)** → rất rẻ cho pilot (~`$0.08 USD / 1.000 queries`).
