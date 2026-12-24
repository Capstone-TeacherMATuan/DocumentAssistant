# A01 — Ingestion OCR multimodal
Priority: P0
Status: Done — **23/23 tài liệu xử lý thành công (`0` lỗi)**, Latency PASS (`text PDF p95 = 0.2704s/30p`, `scan OCR p95 = 39.5926s/20p`), CER mean **`4.29%`** / p50 **`3.19%`** (**PASS** `≤ 5%`), riêng CER p95 **`10.99%`** bị kéo lên bởi 2 ảnh EN nhiễu (`en4.png`, `en5.png`). Multimodal QA (Gemini): **`4/5` khớp tuyệt đối** (`mm_05` trích đúng đủ 3 số nhưng chưa tự cộng tổng).

## Owner / reviewer
- Owner (Lead): Võ Thiện Nhân (Team A — `dzqt1`)
- Co-owner: Trần Trung Hiếu (Team A — `hieu-tran-coding`)
- Reviewer: Team B (Nguyễn Gia Thịnh / Nguyễn Hưng Thịnh)

## Requirement IDs and research question
- FR / NFR / SLO: `FR2-D02-01..06`, `FR2-D02-12`, `FR2-D03-01..03`, `FR2-D12-01..03`, `NFR-15`, `SLO-01`, `SLO-02`.
- Research question: Pipeline ingestion kết hợp **PyMuPDF (text PDF) + `python-docx` (DOCX) + Tesseract `vie+eng` (scan OCR, 0 VND)** và **Gemini Multimodal (chart/table QA)** có đáp ứng được tốc độ xử lý (`text PDF p95 ≤ 60s / 30 trang`, `scan OCR p95 ≤ 180s / 20 trang`), độ chính xác ký tự (`CER ≤ 5%`), và trích xuất dữ liệu bảng/biểu đồ chính xác hay không?

## Alternatives
- **Local OCR (`tesseract:vie+eng`, 200 DPI) + PyMuPDF + `python-docx` *(đã chạy thực đo)*:** Chi phí API = `$0.00`, tốc độ ổn định, bảo mật dữ liệu nội bộ (không gửi tài liệu lên cloud). Hạn chế trên ảnh scan mờ/bố cục phức tạp tiếng Anh (`en4.png`, `en5.png`).
- **Cloud Multimodal LLM OCR (`gemini` via `google-genai`, tùy chọn `--ocr-engine gemini --run-qa`):** Đã tích hợp sẵn trong `src/gemini_client.py` và `src/ingestion.py`. Trong đợt chạy này, Gemini được dùng để kiểm thử **5 ca Multimodal QA (biểu đồ/bảng)**.

## Setup (versions, machine, dataset)
- OS: `Windows-11-10.0.26300-SP0`, CPU: `16` logical cores, RAM: `31.73 GB`.
- Python: `3.13.14`.
- Timestamp (UTC): `2026-12-23T10:37:57Z`.
- Dependencies (`requirements.txt`): `pymupdf>=1.24.0`, `python-docx>=1.1.0`, `pytesseract>=0.3.13`, `pillow>=10.0.0`, `jiwer>=3.0.0`, `psutil>=6.0.0`, `google-genai>=1.0.0`.
- OCR model: `tesseract:vie+eng` (`200 DPI`).
- Dataset (23 tài liệu + 5 câu hỏi QA đa phương thức):
  - **10 Text PDFs** (`text01.pdf`–`text10.pdf`, 7–29 trang/tệp).
  - **3 DOCX** (`docx1.docx`–`docx3.docx`, 1 trang/tệp).
  - **10 ảnh scan** có ground truth (`en1.png`–`en5.png` tiếng Anh, `vi1.png`–`vi5.png` tiếng Việt, 1 trang/tệp).
  - **5 ca Multimodal QA** (`mm_01`–`mm_05`): đọc giá trị biểu đồ và bảng qua Gemini API.
  
## Reproduction commands
Từ thư mục gốc repo (trên nhánh `poc-team-a-a01` hoặc sau khi merge vào `poc-team-a`):
```powershell
# Chạy ingestion + OCR local (Tesseract vie+eng, 0 VND)
python poc/team-a-ai/tests/run_a01.py --ocr-engine tesseract --dpi 200 --lang vie+eng