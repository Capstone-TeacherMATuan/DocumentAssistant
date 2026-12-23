# B05 — Import citation export
Priority: P1
Status: Completed (Pending Team C Review)

## Owner / reviewer
- **Owner:** Nguyễn Gia Thịnh (Team B)
- **Co-owner:** Thinh Nguyen (Team B)
- **Reviewer:** Team C (Lê Thành Công, Nguyễn Phúc Hậu)

## Requirement IDs and research question
- **Requirement IDs:** `FR2-D02-03..06` (Import DOI, arXiv ID, BibTeX, RIS; phát hiện trùng lặp), `FR2-D06-01..06` (Quản lý trích dẫn, xuất APA/IEEE/Chicago, xuất BibTeX/RIS), `SLO-38` (≥ 99% format đúng & round-trip giữ đủ trường), `FR2-D02-19` (Browser extension — tùy chọn).
- **Research question:** Thư viện citation nào có thể chạy đồng nhất giữa Backend (Node.js) và Frontend Web, đạt độ chính xác ≥ 99% cho các chuẩn trích dẫn APA/IEEE/Chicago, bảo toàn 100% trường cốt lõi (bao gồm tiếng Việt Unicode) khi round-trip BibTeX/RIS, đồng thời đảm bảo tuân thủ bản quyền khi tra cứu DOI/arXiv?

## Alternatives
1. **`@citation-js/core` (+ `plugin-bibtex`, `plugin-ris`, `plugin-csl`)** — JavaScript/TypeScript, MIT License, chuẩn CSL-JSON, hỗ trợ trực tiếp cả BibTeX/RIS và CSL formatting.
2. **`citeproc-js`** — Thư viện lõi CSL rất mạnh (Zotero sử dụng), nhưng API thấp, không có sẵn parser BibTeX/RIS tích hợp (phải ghép nhiều thư viện rời).
3. **`pybtex` / `pandoc-citeproc`** — Hệ sinh thái Python/CLI, khó dùng chung trực tiếp trên Frontend Web, tăng độ trễ nếu phải gọi subprocess từ backend.

## Setup (versions, machine, dataset)
- **Runtime:** Node.js `v26.15.1`
- **OS / Platform:** Windows (`win32`)
- **Measurement Timestamp:** `2026-12-23T11:37:50.760Z`
- **Libraries:** `@citation-js/core@^0.7.15`, `@citation-js/plugin-bibtex@^0.7.15`, `@citation-js/plugin-csl@^0.7.15`, `@citation-js/plugin-ris@^0.7.15`
- **Dataset (Hợp pháp / Synthetic):**
  - 100 references synthetic chuẩn CSL-JSON (gồm 20% bài báo tiếng Việt có dấu Unicode, nhiều tác giả, DOI, volume/issue/page).
  - 1 chuỗi BibTeX lỗi cú pháp cố ý (kiểm tra error handling).
  - 3 bản ghi test trùng lặp (1 trùng toàn phần, 1 trùng DOI khác tiêu đề, 1 bài mới hoàn toàn).
  - External API thật: Crossref DOI `10.1145/3292500.3330701`, arXiv ID hợp lệ `1706.03762` và arXiv ID không tồn tại `9999.99999`.

## Reproduction commands
```bash
cd poc/team-b-cross-platform/src/b05-import-citation
npm install
npm run run:b05
```
*Ghi chú: Lệnh `npm run run:b05` lần lượt chạy `generate-fixture.mjs` để sinh bộ 100 references và chạy `../../tests/b05/b05-import-citation.test.mjs` để đo hiệu năng, kiểm thử và xuất toàn bộ evidence vào `experiments/B05/evidence/`.*

## Test cases and acceptance thresholds
| Test Case | Mô tả | Ngưỡng đạt (Acceptance Threshold) |
| :--- | :--- | :--- |
| **TC-01** | Xuất danh mục trích dẫn theo chuẩn APA, IEEE, Chicago (100 refs) | **SLO-38:** ≥ 99% format hợp lệ, chứa đủ năm & tiêu đề/tác giả |
| **TC-02** | Round-trip `CSL-JSON -> BibTeX -> CSL-JSON` (100 refs) | **SLO-38:** ≥ 99% giữ nguyên `title`, `author`, `year`, `DOI`, Unicode |
| **TC-03** | Round-trip `CSL-JSON -> RIS -> CSL-JSON` (100 refs) | **SLO-38:** ≥ 99% giữ nguyên `title`, `author`, `year`, `DOI`, Unicode |
| **TC-04** | Xử lý lỗi khi import chuỗi BibTeX hỏng cú pháp | Bắt được ngoại lệ an toàn, không crash tiến trình |
| **TC-05** | Phát hiện trùng lặp theo DOI (case-insensitive) | Phát hiện đúng 2 bản ghi trùng và 1 bản ghi mới |
| **TC-06** | Tra cứu DOI (Crossref) & arXiv API + chính sách bản quyền | HTTP 200; phân biệt ID hợp lệ/không hợp lệ; gán `metadata_only` nếu không có quyền full-text |

## Actual results
| Metric | Target | Actual | Duration (ms) | Status |
| :--- | :---: | :---: | :---: | :---: |
| **APA Format Accuracy** (100 refs) | ≥ 99% | **100%** (100/100) | 328.35 | **PASS** |
| **IEEE Format Accuracy** (100 refs) | ≥ 99% | **100%** (100/100) | 206.30 | **PASS** |
| **Chicago Format Accuracy** (100 refs) | ≥ 99% | **100%** (100/100) | 164.40 | **PASS** |
| **BibTeX Round-trip** (100 refs) | ≥ 99% | **100%** (100/100, 0 diffs) | N/A | **PASS** |
| **RIS Round-trip** (100 refs) | ≥ 99% | **100%** (100/100, 0 diffs) | N/A | **PASS** |

- **Error handling (`brokenBibtexHandled`):** `true` (PASS).
- **Duplicate detection:** `ref-001` (`true`), `dup-doi` (`true`), `unique-new` (`false`) (PASS).
- **External lookups:**
  - Crossref DOI `10.1145/3292500.3330701`: HTTP `200`, title `"Optuna"`, year `2019`, `storagePolicy: "metadata_only"` (PASS).
  - arXiv `1706.03762`: HTTP `200`, `found: true`; arXiv `9999.99999`: HTTP `200`, `found: false` (PASS).

## Raw evidence links
- Summary CSV: `evidence/b05-summary.csv`
- Full JSON Results: `evidence/b05-results.json`
- Synthetic Dataset (100 refs): `evidence/references-100.json`
- Exported Bibliography Samples: `evidence/export-apa.txt`, `evidence/export-ieee.txt`, `evidence/export-chicago.txt`
- ADR: `ADR-B05-citation-library.md`

## Limitations / blockers
- **Bản quyền toàn văn (DOI):** API Crossref chỉ cung cấp metadata; hệ thống bắt buộc áp dụng chế độ `metadata_only` cho các tài liệu không có giấy phép Open Access hợp lệ để tuân thủ bản quyền.
- **Trường mở rộng của RIS:** Một số tag không chuẩn của định dạng RIS có thể bị chuẩn hóa khi chuyển về CSL-JSON; các trường cốt lõi (`title`, `author`, `year`, `DOI`, Unicode tiếng Việt) được bảo toàn 100%.
- **Trích xuất PDF/DOCX:** Việc trích xuất metadata từ file nhị phân PDF/DOCX thuộc phạm vi phối hợp với Team A (GROBID / AI pipeline), không đo trùng lặp trong PoC B05.
- **Browser Extension (`FR2-D02-19`):** Là yêu cầu Tùy chọn (Optional), chưa triển khai trong phạm vi PoC S002.

## Decision and estimated effort/cost
- **Decision:** Chốt sử dụng **`@citation-js/core`** kèm các plugin (`bibtex`, `ris`, `csl`) làm engine chuẩn cho tính năng Import/Export và định dạng trích dẫn của hệ thống.
- **Estimated Cost:** **$0** (MIT License, không phát sinh phí bản quyền; Crossref và arXiv API miễn phí với User-Agent hợp lệ).
- **Estimated Effort (Production):** **2–3 person-days** để tích hợp vào Backend service (NestJS/Node.js), xây dựng UI chọn style CSL động và xử lý batch import/deduplication.