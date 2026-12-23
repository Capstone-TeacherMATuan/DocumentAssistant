# ADR-B05: Citation Formatting and Reference Import/Export Library Selection

## Context
Hệ thống DocumentAssistant yêu cầu hỗ trợ người dùng nhập tài liệu tham khảo từ nhiều nguồn (DOI, arXiv ID, BibTeX, RIS), phát hiện trùng lặp, quản lý trích dẫn và xuất danh mục tài liệu tham khảo theo các chuẩn học thuật phổ biến (APA, IEEE, Chicago) cũng như xuất ngược lại BibTeX/RIS (`FR2-D02-03..06`, `FR2-D06-01..06`). Chỉ tiêu chất lượng `SLO-38` yêu cầu độ chính xác định dạng và bảo toàn dữ liệu khi round-trip đạt ≥ 99%, hỗ trợ tốt ký tự Unicode tiếng Việt và tuân thủ bản quyền (`metadata_only` khi không có quyền lưu full-text).

## Options
1. **Option 1: `@citation-js/core` + plugins (`plugin-bibtex`, `plugin-ris`, `plugin-csl`)**
   - Giấy phép MIT, hỗ trợ đầy đủ hệ sinh thái JavaScript/TypeScript.
   - Tích hợp sẵn parser/serializer cho CSL-JSON, BibTeX, RIS và bộ render chuẩn CSL.
2. **Option 2: `citeproc-js` + các thư viện parser rời**
   - Engine CSL chuẩn xác cao, nhưng phải tự ghép nối và bảo trì riêng các parser cho BibTeX và RIS, tăng độ phức tạp tích hợp.
3. **Option 3: `pybtex` / `pandoc-citeproc` (Python/CLI)**
   - Chỉ chạy được ở phía server hoặc qua subprocess; không thể tái sử dụng trực tiếp trên Web client để preview trích dẫn tức thời.

## Evidence
Kết quả thực nghiệm PoC B05 trên Node.js `v26.15.1` (`win32`, `2026-12-23T11:37:50.760Z`) với bộ 100 references synthetic (gồm Unicode tiếng Việt) và External API thật (`experiments/B05/evidence/b05-results.json`):
- **Bibliography Format (100 refs):**
  - APA: **100%** PASS (`328.35 ms`)
  - IEEE: **100%** PASS (`206.30 ms`)
  - Chicago: **100%** PASS (`164.40 ms`)
- **Round-trip Preservation (100 refs):**
  - BibTeX: **100%** PASS (0 diffs)
  - RIS: **100%** PASS (0 diffs)
- **Resilience & Policy Checks:**
  - Bắt lỗi an toàn với BibTeX sai cú pháp (`brokenBibtexHandled: true`).
  - Phát hiện trùng lặp theo DOI chính xác 3/3 test cases.
  - Tra cứu Crossref DOI (`10.1145/3292500.3330701`) trả về HTTP 200 với chính sách `metadata_only`; tra cứu arXiv (`1706.03762` và `9999.99999`) phân biệt chính xác bài báo tồn tại và không tồn tại.

## Decision
Chọn **Option 1 (`@citation-js/core` + `plugin-bibtex`, `plugin-ris`, `plugin-csl`)** làm thư viện lõi cho phân hệ quản lý trích dẫn và import/export reference của DocumentAssistant.
- Chuẩn hóa định dạng lưu trữ trung gian trong hệ thống theo **CSL-JSON**.
- Tải động các file định nghĩa style `.csl` từ kho chuẩn CSL khi quản trị viên mở rộng thêm chuẩn trích dẫn mới.
- Áp dụng cờ `storagePolicy: metadata_only` đối với mọi tài liệu nhập từ DOI/BibTeX/RIS không có giấy phép Open Access hợp lệ.

## Tradeoffs and risks
- **Tradeoffs:** `@citation-js` phụ thuộc vào chất lượng plugin cộng đồng; một số tag mở rộng không chuẩn trong file RIS cũ có thể bị chuẩn hóa lại khi chuyển sang CSL-JSON.
- **Risks & Mitigations:**
  - *Rate-limit từ Crossref/arXiv API:* Cần cấu hình `User-Agent` kèm email liên hệ (polite pool của Crossref), áp dụng caching (Redis) và retry có backoff ở môi trường production.
  - *Hiệu năng với danh mục cực lớn (>1.000 refs):* Với 100 refs mất ~164–328 ms, nên với danh mục lớn cần xử lý bất đồng bộ (background job) hoặc phân trang khi preview trên Web.

## Status: Proposed