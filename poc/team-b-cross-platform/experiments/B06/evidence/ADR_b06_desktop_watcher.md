# ADR-B06: Desktop File Watcher & Windows Native Notification

## Context
Ứng dụng Desktop Windows (đã chọn **WinUI 3 / C# .NET** tại B01) phải hỗ trợ theo dõi thư mục tự động nhập tài liệu mới (`FR2-D02-14`), kéo thả nhiều tệp từ Windows Explorer (`FR2-D02-13`) và hiển thị thông báo hệ điều hành Windows (`FR2-D08-15`, `NFR-05`). Thách thức chính của file watcher trên Windows là tránh đọc tệp đang ghi dở (từ trình duyệt hoặc copy tệp lớn), tránh kích hoạt trùng lặp nhiều sự kiện `Created`/`Changed` liên tiếp, và chống import trùng nội dung.

## Options
1. **Option 1: .NET `FileSystemWatcher` + Debounce (500ms) + File-Lock Check + SHA-256 Dedup + WinRT Toast Notification**
   - Native 100% trong hệ sinh thái .NET/WinUI 3, phản hồi tức thời, không phát sinh dependency bên ngoài hay chi phí bản quyền.
   - Cần xử lý cẩn thận buffer overflow khi có hàng trăm tệp đồng thời và cần đóng gói MSIX cho Toast Notification ở bản production.
2. **Option 2: Polling thư mục theo chu kỳ (`PeriodicTimer`)**
   - Không lo mất sự kiện OS nhưng độ trễ cao và tốn I/O đĩa khi quét thư mục lớn.
3. **Option 3: Sidecar Node.js (`chokidar`)**
   - Tăng dung lượng cài đặt, tốn thêm RAM và phức tạp hóa giao tiếp IPC với ứng dụng WinUI 3.

## Evidence
Kết quả thực nghiệm PoC B06 trên Windows 11 (`Microsoft Windows NT 10.0.26300.0`, .NET `8.0.34`, `2026-12-23T12:50:29.4982916Z`) với 20 sự kiện tệp giả lập (`experiments/B06/evidence/b06-results.json`):
- **Valid Files Imported:** **13/13** tệp hợp lệ (2 slow write, 3 rename `.crdownload` → `.pdf`, 8 burst `.pdf`/`.docx`) được import chính xác 1 lần duy nhất (**100% PASS**).
- **Duplicate Blocking:** **5/5** tệp trùng nội dung (khác tên) bị chặn chính xác bằng SHA-256 hash (**100% PASS**).
- **Ignored Non-Target Events:** **10 sự kiện** từ tệp không thuộc định dạng hỗ trợ (`.crdownload`, `.tmp`, `.txt`) bị bỏ qua an toàn.
- **Windows Native Toast Notification:** Gửi thành công (`windowsToastSent: true`).

## Decision
Chọn **Option 1**: Sử dụng .NET `FileSystemWatcher` kết hợp cửa sổ debounce 500ms, kiểm tra mở khóa tệp (`FileShare.None`) và kiểm tra trùng lặp SHA-256 hash (đồng bộ với `FR2-D02-11` / B05), dùng chung pipeline xử lý cho cả sự kiện kéo-thả (`AllowDrop`) của WinUI 3, và sử dụng WinRT `ToastNotificationManager` cho thông báo Windows.

## Tradeoffs and risks
- **Buffer overflow của `FileSystemWatcher`:** Nếu người dùng copy cùng lúc hàng trăm tệp vào thư mục, cần tăng `InternalBufferSize` (ví dụ 64 KB) và bổ sung một lượt quét đồng bộ dự phòng khi khởi động ứng dụng.
- **Đóng gói MSIX & Windows 10 1809+:** Toast Notification bản production cần AppUserModelID hợp lệ (qua gói MSIX); cần kiểm thử bổ sung trên máy Windows 10 1809+ ở giai đoạn phát triển.

## Status: Proposed
*(Chờ review chéo từ Team C để chuyển sang `Accepted`)*