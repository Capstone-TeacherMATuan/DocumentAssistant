# B06 — Desktop watcher & notification
Priority: P1
Status: Completed (Pending Team C Review)

## Owner / reviewer
- **Owner (Lead):** Nguyễn Gia Thịnh (Team B)
- **Co-owner:** Nguyễn Hưng Thịnh (Team B)
- **Reviewer:** Team C

## Requirement IDs and research question
- **Requirement IDs:** `FR2-D02-13` (Kéo thả tệp trên Windows), `FR2-D02-14` (Theo dõi thư mục tự động nhập tài liệu trên Windows), `FR2-D08-15` ( Thông báo hệ điều hành Windows), `NFR-05` (Ứng dụng Desktop Windows 10 1809+ / Windows 11 sử dụng native APIs).
- **Liên kết ADR:** Kế thừa quyết định chọn **WinUI 3 (C# / .NET)** từ **B01** và logic chống trùng lặp bằng hash từ **B05** (`FR2-D02-11`).
- **Research question:** `FileSystemWatcher` (.NET) kết hợp debounce (500ms), kiểm tra file lock và SHA-256 hash có xử lý tin cậy 20 sự kiện tệp phức tạp (ghi chậm, đổi tên từ tệp tải dở, trùng nội dung, tạo hàng loạt) mà không import trùng hoặc đọc tệp lỗi hay không? Windows Toast Notification có hoạt động ổn định qua WinRT API hay không?

## Alternatives
1. **Native .NET `FileSystemWatcher` + Debounce (500ms) + File-Lock Check + SHA-256 Dedup + WinRT Toast Notification (Selected):** Tích hợp trực tiếp vào ứng dụng WinUI 3 (B01), không cần tiến trình phụ, tiêu thụ tài nguyên thấp, hỗ trợ đầy đủ sự kiện `Created`, `Changed`, `Renamed`.
2. **Polling định kỳ (`PeriodicTimer` quét thư mục):** Đơn giản hơn nhưng gây tốn I/O đĩa khi thư mục lớn và độ trễ phát hiện tệp cao.
3. **Sidecar Node.js (`chokidar`):** Tăng dung lượng gói cài đặt, tốn thêm RAM và phức tạp hóa giao tiếp IPC so với dùng trực tiếp .NET native trong WinUI 3.

## Setup (versions, machine, dataset)
- **OS:** Microsoft Windows NT 10.0.26300.0 (Windows 11 x64)
- **Runtime:** .NET `8.0.34`
- **Measurement Timestamp:** `2026-12-23T12:50:29.4982916Z`
- **Dataset (Synthetic 20 file events):**
  - 2 tệp ghi chậm (slow write nhiều chunk trong 1.2s, giữ exclusive lock)
  - 3 tệp tải trình duyệt đổi tên (`.crdownload` → `.pdf`)
  - 5 tệp khác tên nhưng trùng nội dung (duplicate SHA-256)
  - 8 tệp hợp lệ tạo đồng thời (burst `.pdf` và `.docx`)
  - 2 tệp không thuộc định dạng hỗ trợ (`.tmp`, `.txt`)

## Reproduction commands
```powershell
cd poc/team-b-cross-platform/src/b06-desktop-watcher
dotnet run
```
*Ghi chú: Lệnh `dotnet run` tự động khởi tạo thư mục tạm, chạy `FileSystemWatcher`, giả lập 20 sự kiện tệp, gửi Windows Toast Notification, xuất raw evidence vào `experiments/B06/evidence/` và tự dọn thư mục tạm sau khi hoàn tất.*

## Test cases and acceptance thresholds
| Test Case | Mô tả | Ngưỡng đạt (Acceptance Threshold) |
| :--- | :--- | :--- |
| **TC-01** | Import tệp hợp lệ (2 slow write + 3 rename + 8 burst) | Import chính xác **13/13** tệp, mỗi tệp đúng 1 lần, không đọc tệp đang ghi dở |
| **TC-02** | Chặn tệp trùng nội dung (5 tệp khác tên, cùng nội dung) | Chặn chính xác **5/5** tệp bằng SHA-256 hash |
| **TC-03** | Bỏ qua tệp không thuộc định dạng hỗ trợ (`.crdownload`, `.tmp`, `.txt`) | Bỏ qua toàn bộ sự kiện, không đưa vào hàng đợi import |
| **TC-04** | Gửi thông báo hệ điều hành Windows (WinRT Toast) | Gửi thành công (`windowsToastSent: true`) |

## Actual results
| Metric | Target | Actual | Status |
| :--- | :---: | :---: | :---: |
| **Valid Files Imported (Slow + Rename + Burst)** | 13 | **13** | **PASS** |
| **Duplicates Blocked (SHA-256)** | 5 | **5** | **PASS** |
| **Ignored Non-Target Events** | Ignored | **10 events ignored** | **PASS** |
| **Windows Native Toast Notification** | `true` | **`true`** | **PASS** |

*Ghi chú từ log (`b06-results.json`):* Ở tệp `slow-paper-1.pdf`, sự kiện `Created` ban đầu bị khóa (`TIMEOUT_LOCKED`) do tệp đang được ghi chậm; sau đó cơ chế debounce và sự kiện `Changed` đã tự động thử lại khi tệp mở khóa và import thành công đúng 1 lần (`hash: 00CD3BDE194B`).

## Raw evidence links
- Full JSON Results & Event Logs: `poc/team-b-cross-platform/experiments/B06/evidence/b06-results.json`
- Summary CSV: `poc/team-b-cross-platform/experiments/B06/evidence/b06-summary.csv`
- Standardized Metrics CSV: `poc/team-b-cross-platform/experiments/B06/evidence/metrics-b06.csv`
- ADR: `poc/team-b-cross-platform/experiments/B06/ADR-B06-desktop-watcher.md`

## Limitations / blockers
- **Drag-and-Drop (`FR2-D02-13`):** Đã xác nhận khả thi qua API WinUI 3 (`AllowDrop="True"` + `e.DataView.GetStorageItemsAsync()` đẩy vào cùng pipeline `ScheduleProcess`), chưa dựng giao diện kéo-thả riêng trong PoC CLI này.
- **Windows 10 1809+:** Chưa có máy vật lý Windows 10 1809 để chạy kiểm chứng trực tiếp (mới kiểm chứng trên Windows 11 `10.0.26300`).
- **Notification khi app đóng hoàn toàn:** Để nhận Windows Toast khi app chạy nền/đóng, bản production cần đóng gói MSIX (AppUserModelID hợp lệ) và tích hợp với dịch vụ thông báo từ Team C (`C05`).

## Decision and estimated effort/cost
- **Decision:** Chốt sử dụng .NET `FileSystemWatcher` (debounce 500ms + file-lock retry + SHA-256 dedup) và WinRT Toast Notification tích hợp trực tiếp vào ứng dụng WinUI 3.
- **Estimated Cost:** **$0** (sử dụng hoàn toàn API native của .NET / Windows App SDK).
- **Estimated Effort (Production):** **2–3 person-days** để tích hợp hoàn chỉnh vào UI WinUI 3 (cấu hình thư mục theo dõi, kéo-thả, trạng thái từng tệp và kết nối ingestion API `C01`).