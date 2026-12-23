# B02 — PDF annotation
Priority: P0
Status: Completed (Web PoC; Desktop WebView2 & Mobile native screenshots pending)

## Owner / reviewer
- Owner: Nguyễn Gia Thịnh (Team B)
- Co-owner: Nguyễn Hưng Thịnh (Team B)
- Reviewer: Team C

## Requirement IDs and research question
- FR / SLO / Risk: `FR2-D03-01`, `FR2-D03-02`, `FR2-D03-03`, `FR2-D03-04`, `FR2-D05-09`, `FR2-D07-18`; `SLO-07` (≤ 2000 ms, stretch ≤ 1000 ms), `SLO-08` (≤ 100 ms, stretch ≤ 50 ms); `R05`.
- Research question: Định dạng tọa độ chuẩn hóa `[0.0, 1.0]` kết hợp `text_quote` trên nền PDF.js (tái sử dụng cho Web và WinUI 3 WebView2) có bảo toàn độ khớp vị trí qua zoom/rotation, hỗ trợ CRUD chú thích/citation deep jump và đạt `SLO-07`/`SLO-08` không?

## Alternatives
- Coordinate format: Tọa độ pixel tuyệt đối (lệch khi đổi zoom/DPI/rotation) vs **Normalized `[0.0, 1.0]` (top-left, `base_rotation=0`) + `text_quote` fallback** (chọn).
- Rendering engine: **PDF.js 3.11.174** (tái sử dụng chung giữa Web React MFE và Desktop WinUI 3 qua WebView2) vs native renderer riêng trên từng nền tảng.

## Setup (versions, machine, dataset)
- OS: Microsoft Windows 11 (x64, `Win11-10.0.26300`).
- Browser (SLO-07/SLO-08/Fidelity): Microsoft Edge `159.0.0.0` (`Chrome/159.0.0.0`), screen `1536×864`, `devicePixelRatio = 1.25`, timestamp `2026-12-22T16:43:50.288Z` (`23:43:50+07:00`).
- Automated matrix: Playwright headless trên Edge, viewport `1440×960`.
- Engine: PDF.js `3.11.174` (CDN).
- Dataset: 10 PDF hợp pháp (`29.04 MiB`, `161` trang — 3 tệp synthetic + 7 bài báo open-access/arXiv), chi tiết SHA-256 tại `evidence/dataset-manifest.md`.

## Reproduction commands
- Generate synthetic PDFs: `python poc/team-b-cross-platform/tests/b02/generate_b02_pdfs.py`
- Run 10-PDF Playwright matrix: `node poc/team-b-cross-platform/tests/b02/run_10pdf_matrix.mjs`
- Run SLO-07/SLO-08/Fidelity PoC reader: `npx serve poc/team-b-cross-platform/src/b02-pdf-reader -l 3000` (nạp `01_synthetic_20mb_text.pdf`, bấm chạy **SLO-07** và **SLO-08 & Fidelity**, xuất JSON).

## Test cases and acceptance thresholds
- TC01 (10-PDF matrix — 40 checks): Mở PDF, tạo highlight → zoom `150%` + xoay `+90°` → hoàn nguyên `100% / 0°` (`dom_err`, `back_err ≤ 1.5 px`), CRUD ghi chú, Citation Deep Jump (`FR2-D05-09`).
- TC02 (Coordinate Fidelity): Round-trip `4 mức zoom (0.5, 1.0, 1.5, 2.0) × 4 góc xoay (0°, 90°, 180°, 270°) × 100 rects = 1600 checks`, sai số `< 1e-6`, đạt `100%`.
- TC03 (SLO-07): 30 lần mở trang đầu tệp `~19.93 MiB`, `p95 ≤ 2000 ms` (stretch `≤ 1000 ms`).
- TC04 (SLO-08): 100 thao tác tạo chú thích cục bộ + lưu `localStorage`, `p95 ≤ 100 ms` (stretch `≤ 50 ms`).

## Actual results
- **TC01 — 10-PDF Matrix (`b02_10pdf_test_log.csv`):** **40/40 checks PASS (100%)** (`open_ok` 10/10, `highlight_zoom_rot_ok` 10/10, `note_crud_ok` 10/10, `citation_jump_ok` 10/10). Sai số DOM cực đại: `dom_err = 0.000 px`, `back_err = 0.000 px` trên cả 10 tệp (bao gồm `02_synthetic_rotated90.pdf` có `/Rotate = 90°` và `03_synthetic_scan_no_ocr.pdf`).
- **TC02 — Coordinate Fidelity (`b02_evidence_20mb.json`):** **1600/1600 PASS (100%)**, `tolerance = 1e-6`, `0` lỗi.
- **TC03 — SLO-07 (`n=30`, `19.93 MiB`, in-memory `ArrayBuffer`):** `mean = 83.16 ms` | `p50 = 82.55 ms` | **`p95 = 86.60 ms`** | `min = 81.10 ms` | `max = 98.30 ms` (Run #13) | `std = 3.17 ms` → **PASS** cả Baseline (`≤ 2000 ms`, chiếm 4.33%) và Stretch (`≤ 1000 ms`, chiếm 8.66%).
- **TC04 — SLO-08 (`n=100`, local + `localStorage`):** `mean = 0.55 ms` | `p50 = 0.60 ms` | **`p95 = 1.10 ms`** | `min = 0.00 ms` | `max = 1.40 ms` | `std = 0.31 ms` → **PASS** cả Baseline (`≤ 100 ms`, chiếm 1.10%) và Stretch (`≤ 50 ms`, chiếm 2.20%).
  - *Ghi chú xu hướng:* độ trễ tăng tuyến tính từ `0.164 ms` (ops 1–25) lên `0.892 ms` (ops 76–100) do chi phí `innerHTML = ''` và `JSON.stringify` toàn mảng ở bản PoC.

## Raw evidence links
- `../../src/contracts/annotation.schema.json`
- `evidence/dataset-manifest.md`
- `evidence/b02_10pdf_test_log.csv`
- `evidence/b02_evidence_20mb.json`
- Ảnh kiểm tra trực quan: `tests/b02/auto_screenshots/`.

## Limitations / blockers
- **Điều kiện đo `SLO-07`:** Đọc `ArrayBuffer` trực tiếp từ RAM (loại trừ thời gian tải mạng/đĩa lạnh). Ở môi trường thực tế (tải 20 MiB từ S3/MinIO), cần đo lại end-to-end hoặc áp dụng PDF linearized / range request.
- **Tối ưu `SLO-08` khi dữ liệu lớn:** `localStorage` + re-render toàn bộ DOM có xu hướng $O(N)$; khi triển khai sản phẩm cần chuyển sang cập nhật DOM từng phần và **IndexedDB / SQLite** (giải quyết cùng `B03`/`B04`).
- **Tài liệu scan & tiếng Việt (`R05`):** `03_synthetic_scan_no_ocr.pdf` không có lớp văn bản nên chỉ tạo được `area` box; chưa kiểm thử PDF tiếng Việt không DOI và PDF scan chụp thực tế — cần phối hợp pipeline OCR từ Team A (`A01`).
- **Độ phủ nền tảng:** Đã kiểm chứng trên Web (Edge 159 / Playwright). Chưa có ảnh/video chụp thực tế trên **Desktop WinUI 3 WebView2** và **Mobile Android/iOS native reader** (phối hợp `B07`, lưu ý blocker thiếu macOS/Xcode cho iOS ở `R02`).
- **Lưu ý dữ liệu thử nghiệm:** Tệp `01_synthetic_20mb_text.pdf` dùng ảnh RGB ngẫu nhiên để đạt đúng dung lượng ~20 MiB; kết quả parse/render của tài liệu học thuật 20 MiB thực tế có nhiều font/vector phức tạp có thể cao hơn số đo này.

## Decision and estimated effort/cost
- Decision: **Đạt tính khả thi cho Web & kiến trúc tọa độ dùng chung** — chốt sử dụng **`normalized_top_left_v1` + `text_quote` fallback** (`annotation.schema.json`) kết hợp **PDF.js** (dùng chung Web + WinUI 3 WebView2). Cần bổ sung incremental render + IndexedDB/SQLite và kiểm thử tích hợp OCR (`A01`), range request mạng trước khi chốt bản sản phẩm.
- Effort / Cost: 0 VND bản quyền thư viện (PDF.js Apache-2.0, Playwright Apache-2.0).