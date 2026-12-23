# A06 — Semantic similarity & duplicate detection
Priority: P0
Status: Implemented — ready to run benchmark (Actual results not yet measured)

## Owner / reviewer
- Owner (Lead): Võ Thiện Nhân (Team A — `dzqt1`)
- Co-owner: Trần Trung Hiếu (Team A — `hieu-tran-coding`)
- Reviewer: Team B (Nguyễn Gia Thịnh / Nguyễn Hưng Thịnh)

## Requirement IDs and research question
- FR / NFR / SLO: `FR2-D02-11`, `FR2-D05-15`, `FR2-D05-16`, `FR2-D12-11`, `NFR-15`, `SLO-23`, `SLO-36`, `SLO-37`.
- Research question: Pipeline 3 lớp gồm **(1) dedup file/metadata (SHA-256, DOI, fuzzy title)**, **(2) k-shingle verbatim matching**, và **(3) semantic similarity qua `intfloat/multilingual-e5-small` + `pgvector` HNSW có ACL pre-filter** có đạt `Precision ≥ 90%`, `Recall ≥ 85%`, `p95 ≤ 60s / 5.000 từ`, và `0` rò rỉ chéo tenant hay không?

## Alternatives
- **Local hybrid (verbatim k-shingle + `multilingual-e5-small` 384-dim + `pgvector` HNSW)** *(đã triển khai)*: 0 VND phí API, kiểm soát được ngưỡng theo phiên bản (`SimilarityConfig`), lọc ACL trước truy xuất.
- **Commercial plagiarism API (Turnitin/Copyscape/LLM judge)**: chi phí cao theo từ/trang, có rủi ro gửi tài liệu chưa công bố ra bên thứ ba (`NFR-14`).

## Setup (versions, machine, dataset)
- Shared modules: `src/similarity.py`, `src/embedder.py`, `src/search.py`, `src/db.py`, `src/config.py`.
- Dataset (`tests/a06_dataset.py`):
  - **100 cặp đoạn có nhãn** (`35` exact/near-verbatim, `35` paraphrase VI/EN, `30` non-duplicate).
  - **30 bản thảo** (~`5.000` từ/bản, song ngữ VI/EN) có chèn đoạn mẫu từ corpus để đo tỷ lệ & độ trễ.
  - **4 ca kiểm thử duplicate file** (`sha256_exact`, `doi_exact`, `metadata_fuzzy`, `unique`).
  - **1 tài liệu bí mật `tenant-b`** để kiểm tra âm tính ACL.

## Reproduction commands
Từ thư mục gốc repo:
```powershell
# Chế độ tự động (dùng PostgreSQL pgvector nếu đang chạy và có dữ liệu; ngược lại chạy local fallback)
python poc/team-a-ai/tests/run_a06.py

# Hoặc ép chạy chế độ local (0 cần Docker/PostgreSQL)
python poc/team-a-ai/tests/run_a06.py --mode local --drafts 30 --draft-words 5000

# Hoặc chạy với PostgreSQL pgvector HNSW (sau khi docker compose up và nạp corpus A04)
python poc/team-a-ai/tests/run_a06.py --mode db --drafts 30 --draft-words 5000
```

## Test cases and acceptance thresholds
- `SLO-36`: Similarity precision `≥ 0.90` (`TP / (TP + FP)`) trên 100 cặp đoạn
- `SLO-37`: Similarity recall `≥ 0.85` (`TP / (TP + FN)`) trên 100 cặp đoạn
- `SLO-23`: Latency `p95 ≤ 60s` cho bản thảo `5.000` từ vs corpus `20k` docs (30 bản)
- `FR2-D02-11`: Phân biệt đúng duplicate file (SHA-256 / DOI / fuzzy metadata)
- `FR2-D05-16` / `NFR-15`: Báo cáo hiển thị công thức, tỷ lệ %, đoạn highlight, nguồn trùng, version ngưỡng và disclaimer *"chỉ mang tính tham khảo, không kết luận đạo văn"*
- ACL: `0` rò rỉ tài liệu thuộc tenant khác / tài liệu đã thu hồi quyền

## Actual results (not yet measured)
| Metric | Actual | Threshold | Status |
| --- | :---: | :---: | :---: |
| `SLO-36` Precision (100 pairs) | *Chưa đo* | `≥ 0.90` | Pending |
| `SLO-37` Recall (100 pairs) | *Chưa đo* | `≥ 0.85` | Pending |
| `SLO-23` Draft 5.000w p95 | *Chưa đo* | `≤ 60s` | Pending |
| File dedup accuracy (4 cases) | *Chưa đo* | `4/4` | Pending |
| ACL negative leaks | *Chưa đo* | `0` | Pending |

## Raw evidence links
Khi chạy `tests/run_a06.py`, các file sau sẽ được sinh trong `evidence/`:
- `evidence/a06_summary.json`
- `evidence/a06_environment.json`
- `evidence/a06_pairs_labels.jsonl`
- `evidence/a06_pairs_results.csv`
- `evidence/a06_threshold_sweep.csv`
- `evidence/a06_confusion_matrix.json`
- `evidence/a06_draft_benchmark.csv`
- `evidence/a06_sample_report.json`
- `evidence/a06_file_dedup_results.json`

## Limitations / blockers
- Kết quả similarity **chỉ mang tính tham khảo**, không thay thế đánh giá của con người và không kết luận đạo văn.
- Chế độ `--mode local` dùng corpus synthetic nhỏ trong bộ nhớ để kiểm tra logic; để xác nhận `SLO-23` đúng tải `20k docs`, cần chạy `--mode db` trên PostgreSQL `pgvector` HNSW đã nạp corpus A04.
- Ngưỡng mặc định (`verbatim_containment=0.45`, `semantic=0.86`) cần đối chiếu lại với `a06_threshold_sweep.csv` sau khi chạy thực đo.

## Decision and estimated effort/cost
- **API cost:** `0.0 USD` (chạy 100% local bằng `intfloat/multilingual-e5-small` + PostgreSQL `pgvector`).
- **Quyết định:** Chờ số đo thực tế từ `tests/run_a06.py` trước khi chốt ngưỡng sản xuất và mở PR cho Team B review.
