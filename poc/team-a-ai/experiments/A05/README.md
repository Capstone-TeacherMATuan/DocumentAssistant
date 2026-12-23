# A05 — Structured summary & literature matrix
Priority: P0
Status: Implemented — ready to run benchmark (Actual results not yet measured)

## Owner / reviewer
- Owner (Lead): Võ Thiện Nhân (Team A — `dzqt1`)
- Co-owner: Trần Trung Hiếu (Team A — `hieu-tran-coding`)
- Reviewer: Team B (Nguyễn Gia Thịnh / Nguyễn Hưng Thịnh)

## Requirement IDs and research question
- FR / SLO: `FR2-D05-06`, `FR2-D05-17`, `FR2-D05-18`, `FR2-D06-07`, `SLO-19`, `SLO-22`, `SLO-34`.
- Research question: Pipeline **tóm tắt cấu trúc học thuật + map-reduce tài liệu dài + literature matrix `5 × 5`** có đạt độ chính xác trường `≥ 90%` (kèm trích dẫn kiểm chứng được hoặc gắn `MISSING`), `Summary p95 ≤ 30s/30 trang`, và `Matrix p95 ≤ 120s` hay không?
- Lưu ý phạm vi (`GV-MSG` / `CTX-06`): Literature matrix **bắt buộc**, độ sâu cuối cùng chờ GVHD xác nhận.

## Alternatives / modes
- **`live_llm` *(REST client Gemini / OpenAI, không cần cài thêm SDK)*:** Dùng Structured JSON Output (`temperature = 0.0`) khi có `LLM_API_KEY` trong `poc/team-a-ai/.env` để đo latency/token/cost thật.
- **`extractive_local_baseline` *(mặc định khi chưa có API key, 0 VND)*:** Trích xuất xác định theo cue-phrase song ngữ EN/VI, giữ quote verbatim và verify tọa độ trang; đánh dấu trung thực `NOT VERIFIED` cho SLO latency LLM thật.

## Setup (versions, machine, dataset)
- Shared module: `src/summarizer.py` (tái sử dụng `src/config.py`, `src/rag.py`).
- Dataset (`tests/a05_dataset.py`):
  - **10 bộ matrix × 5 tài liệu × 5 trường** (`objective`, `method`, `dataset`, `results`, `limitations`) = **250 ô gold** song ngữ EN/VI, có chủ ý chèn các trường thiếu (`MISSING`) để kiểm chứng khả năng không bịa nguồn.
  - **1 tài liệu dài 12 chương (> 40.000 ký tự)** để kiểm chứng pipeline **map-reduce** tách chunk và bảo toàn evidence theo từng phần.

## Reproduction commands
Từ thư mục gốc repo:
```powershell
# Tự động chọn live_llm nếu có LLM_API_KEY trong poc/team-a-ai/.env; ngược lại chạy extractive_local_baseline
python poc/team-a-ai/tests/run_a05.py

# Hoặc ép chế độ local baseline (0 VND, không cần API key)
python poc/team-a-ai/tests/run_a05.py --mode extractive_baseline

# Hoặc ép chế độ live LLM thật
python poc/team-a-ai/tests/run_a05.py --mode live_llm
```

## Test cases and acceptance thresholds
- `SLO-34`: Matrix field accuracy `≥ 0.90` (chỉ tính đúng khi khớp giá trị **và** có citation đã verify hoặc gắn đúng `MISSING`)
- `SLO-19`: Summary `p95 ≤ 30s / 30 trang` *(chỉ xác thực ở chế độ `live_llm`)*
- `SLO-22`: Literature matrix `5 × 5` `p95 ≤ 120s` *(chỉ xác thực ở chế độ `live_llm`)*
- Map-reduce tài liệu dài: chia nhiều phần, giữ nguyên evidence gắn theo `section_id` và `page`
- Export CSV/JSON kèm cột trích dẫn (`FR2-D06-07`)

## Actual results (not yet measured)
| Metric | Actual | Threshold | Status |
| --- | :---: | :---: | :---: |
| `SLO-34` Matrix field accuracy (250 cells) | *Chưa đo* | `≥ 0.90` | Pending |
| Verified citation / missing rate | *Chưa đo* | `≥ 0.90` | Pending |
| `SLO-19` Summary p95 / 30 pages | *Chưa đo* | `≤ 30s` | Pending |
| `SLO-22` Matrix 5×5 p95 | *Chưa đo* | `≤ 120s` | Pending |
| Long-doc map-reduce section evidence | *Chưa đo* | Preserved | Pending |

## Raw evidence links
Khi chạy `tests/run_a05.py`, các file sau sẽ được sinh trong `evidence/`:
- `evidence/a05_summary.json`
- `evidence/a05_scoring.json`
- `evidence/a05_metrics.csv`
- `evidence/a05_gold_labels.json`
- `evidence/a05_long_doc_mapreduce.json`
- `evidence/a05_environment.json`
- `evidence/a05_matrix_outputs/matrix-set-01..10.{json,csv}`
- `evidence/a05_summary_outputs/sample_structured_summary_set01.json`

## Limitations / blockers
- Độ sâu cuối cùng của literature matrix đang chờ GVHD xác nhận (`CTX-06` / `R11`).
- Chế độ `extractive_local_baseline` chỉ kiểm tra tính đúng đắn của pipeline/citation/export mà không phản ánh chất lượng diễn đạt tổng hợp hay độ trễ thật của LLM.
- Tài liệu benchmark hiện là synthetic; khi đánh giá final cần bổ sung bài báo thật đã parse từ A01 và 2 người gán nhãn độc lập.

## Decision and estimated effort/cost
- **Estimated cost:** `0.0 USD` ở chế độ `extractive_local_baseline`; chế độ `live_llm` tự ghi nhận token thực tế và ước phí theo bảng giá tham chiếu trong `src/rag.py`.
