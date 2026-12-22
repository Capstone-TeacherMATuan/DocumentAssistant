# ADR: B01 — Lựa chọn Framework cho Desktop Windows & Kiến trúc Web Micro-frontend

## Context
Dự án DocumentAssistant yêu cầu xây dựng ứng dụng đa nền tảng gồm:
- **Desktop Windows (NFR-05):** Hỗ trợ Windows 10 (1809+) và Windows 11, dùng chung API với Web/Mobile, truy cập Native API cho File Watcher, Drag-and-Drop và Windows Toast Notification (B06). Đề bài gốc gợi ý WinUI 3 (Windows App SDK, C#/.NET), cho phép đề xuất framework khác nếu có bằng chứng thuyết phục (CTX-03).
- **Web Micro-frontend (NFR-02, NFR-04, NFR-17, SLO-06):** Kiến trúc tối thiểu 1 Host Shell + 2 Remote Modules độc lập, hỗ trợ đa màn hình, i18n Việt/Anh và mục tiêu Web LCP p75 ≤ 2500ms.

## Options
**A. Desktop Windows:**
1. **WinUI 3 (Windows App SDK, C#/.NET):** Đúng gợi ý gốc, gọi trực tiếp Windows/WinRT API, tối ưu hiệu năng cho Windows.
2. **.NET MAUI (Windows target):** Vẫn dùng lõi WinUI 3 trên Windows nhưng thêm lớp trừu tượng đa nền tảng (hỗ trợ Android/iOS).
3. **React Native for Windows (đã loại trừ sớm):** Không triển khai benchmark do bất tương thích phiên bản CLI mới (`react-native@0.85.0` vs `react-native-windows-init <= 0.75`) và tăng chi phí cấu hình C++ Native Module.

**B. Web Micro-frontend:**
1. **Vite + `@originjs/vite-plugin-federation`:** Build nhanh, hỗ trợ chia sẻ React singleton và cô lập lỗi từng remote qua `ErrorBoundary`.

## Evidence
1. **Desktop Windows Benchmark (n = 5 runs, Release x64 Unpackaged, Windows 11 Build 10.0.26300):**
   Raw log: `experiments/B01/evidence/b01_desktop_metrics.csv`
   - **WinUI 3:** Startup p50 = **145.00 ms** (p95 = **177.00 ms**, mean = 156.40 ms, std = 16.46 ms); WorkingSet RAM mean = **97.83 MB**; Private Memory mean = **16.91 MB**; Build folder size = **88.87 MB**.
   - **.NET MAUI:** Startup p50 = **284.00 ms** (p95 = **499.00 ms**, mean = 344.20 ms, std = 111.77 ms); WorkingSet RAM mean = **172.63 MB**; Private Memory mean = **116.91 MB**; Build folder size = **167.28 MB**.

2. **Web Micro-frontend Benchmark (Lighthouse CLI, 1 Shell + 2 Remote Modules):**
   Raw log: `experiments/B01/evidence/b01_lcp_desktop.json`, `experiments/B01/evidence/b01_lcp_mobile.json`
   - **Desktop LCP:** **209 ms** — **PASS** mục tiêu SLO-06 (≤ 2500 ms), dư địa rất lớn (~91.6% dưới ngưỡng).
   - **Mobile LCP:** **2813 ms** — **FAIL** mục tiêu SLO-06 (≤ 2500 ms), vượt ngưỡng **313 ms** (+12.5%) trong điều kiện giả lập mạng chậm/CPU throttle của Lighthouse Mobile do tải song song 2 tệp `remoteEntry.js` không nén (`minify: false`) và chưa lazy-load theo route.

## Decision
1. **Desktop Windows:** Chọn **WinUI 3 (Windows App SDK, C#/.NET)** làm framework chính thức.
   - Đáp ứng trực tiếp yêu cầu gốc của GVHD (GV-27, NFR-05).
   - Hiệu năng vượt trội hoàn toàn so với .NET MAUI trên Windows: khởi động nhanh hơn 2.20× (mean) / 2.82× (p95), bộ nhớ riêng (PrivateMem) nhẹ hơn 6.91× và dung lượng đóng gói nhỏ hơn 1.88×.
   - Truy cập trực tiếp `FileSystemWatcher`, `AppNotificationManager` và Drag-Drop cho PoC B06.
2. **Web Micro-frontend:** Chấp nhận **Vite + Module Federation** cho kiến trúc 1 Shell + 2 Remote Modules (đạt cô lập lỗi qua `ErrorBoundary`, responsive và i18n VI/EN). Với Mobile LCP đang vượt 313 ms, cần áp dụng các tối ưu bắt buộc ở giai đoạn phát triển chính thức (bật `minify: true`, nén gzip/brotli, `preload`/route-based code splitting).

## Tradeoffs and risks
- **Tradeoff Desktop:** WinUI 3 chỉ chạy trên Windows, không chia sẻ trực tiếp giao diện sang Android/iOS (Mobile tách riêng ở B07). Để đồng nhất hiển thị PDF & tọa độ chú thích với Web (B02), Desktop dùng chung `annotation.schema.json`.
- **Risk Mobile LCP (SLO-06):** Cấu hình PoC đang chạy ở chế độ preview cục bộ (`minify: false` trên remote modules) và tải cả 2 remote cùng lúc tại trang chủ nên Mobile LCP bị đẩy lên 2813 ms.
- **Blocker môi trường:** Chưa có máy thật chạy Windows 10 1809 để kiểm chứng trực tiếp (mới đo trên Windows 11 Build 10.0.26300); thiếu macOS / Apple Developer Account cho nhánh build iOS (R02).

## Status: Proposed