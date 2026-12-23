# Bàn giao PoC C04

Codex triển khai trực tiếp trên nhánh `poc-team-c`. Phạm vi thay đổi nằm trong C04. Link nguồn chính thức, lựa chọn và giới hạn nằm trong [ADR](adr.md) và [ma trận nghiệm thu](acceptance.md).

## Kết quả đã đo

- Functional test chạy qua API/WS và PostgreSQL thật, gồm kiểm tra cross-tenant, xác nhận người nhận, idempotency, lịch sử sau reconnect, ACL và giới hạn file. [Log](evidence/functional.txt)
- Chrome và Electron 39.2.7 trên Windows đã gửi chat. Video hai người chạy direct bằng host ICE, Mesh ba người chạy audio và video, ba người qua LiveKit nhận video, và hai người gọi được với TURN relay-only local. Nguồn media là synthetic. [Mẫu getStats](evidence/media.txt)
- Probe STUN public thu được `srflx`. TURN local cấp relay với credential hợp lệ, từ chối credential sai/hết hạn. LiveKit từ chối token giả/hết hạn. Đây là thử nghiệm local; NAT và fallback qua nhiều mạng cần kiểm chứng riêng.
- SLO-09 chạy 50 client, 500 tin trong một phòng và nhận đủ 24.500 lượt phát tới recipient. Lượt đầu đạt stretch với p95 6,01 ms. Lượt chạy đồng thời với emulator và Android build ghi p95 2.133,17 ms, vượt ngưỡng. Lượt cuối sau khi dừng emulator đạt stretch với p50 4,35 ms, p95 5,78 ms và p99 9,81 ms. Độ trễ dùng đồng hồ monotonic chung đo tới client nhận. Receipt round trip báo riêng với p95 9,54 ms ở lượt cuối. [Stdout lượt đầu](evidence/benchmark-initial.txt) · [Lượt tranh tài nguyên](evidence/benchmark-contended.txt) · [Lượt chạy cuối](evidence/benchmark.txt)
- Cấu hình Compose VPS parse thành công với biến mẫu và Caddy xác nhận cấu hình hợp lệ. LiveKit/coturn đã chạy trên Instabox, phần media được kiểm tra qua tunnel riêng. Chưa nghiệm thu stack public HTTPS/WSS. [Instabox](evidence/instabox-sfu-relay.md)
- APK debug Android build thành công bằng JDK 21, đã cài lên Pixel 8 AVD Android 14 và gửi chat từ app Flutter tới Chrome. [Build](evidence/android-build.txt) · [Runtime](evidence/android-emulator.txt)

## Mẫu media

Các mẫu dưới đây lấy chênh lệch byte payload RTP ở một client trong hai snapshot. Các khoảng lấy mẫu dài khoảng 1,3–5,4 giây. Độ phân giải video mục tiêu 640×360, 15 fps; SFU có lớp bitrate khác nhau. Không so bitrate với số byte trên card mạng như cùng một đại lượng.

| Kịch bản local | Uplink / downlink payload tại client đo | RTT tối đa của cặp ICE ở mẫu cuối |
| --- | --- | --- |
| Direct video | 174 / 179 kbit/s | 1 ms |
| Mesh voice ba người | 40 / 45 kbit/s | 1 ms |
| Mesh video ba người | 398 / 420 kbit/s | 1 ms |
| TURN relay-only video | 174 / 177 kbit/s | 6 ms |
| SFU video ba người | 364 / 381 kbit/s | 3 ms |

[Mẫu tổng hợp](evidence/media-summary.json) · [CPU, RAM, Network I/O của container](evidence/container-stats.txt) · [Giả định chi phí](cost.md)

## Phạm vi còn thiếu

- Mobile iOS chưa build trên macOS/Xcode. Camera và gọi trên thiết bị mobile thật cần kiểm tra tiếp.
- Mixed SFU audio/video đã PASS với Chrome, Electron và Android AVD khi ép relay qua coturn trên Instabox và dùng nguồn synthetic. Lượt Android dùng camera emulator đã nhận và gửi hình dù WebView báo lỗi mở mic. Mic thật và ICE trực tiếp của Android chưa xác minh. [Instabox](evidence/instabox-sfu-relay.md) · [Kết quả loopback cũ](evidence/android-recheck.txt) · [Kết quả LAN cũ](evidence/android-lan.txt)
- Chưa thử từ hai mạng độc lập, NAT public, fallback trực tiếp sang relay, TURN/TLS public hoặc tải VPS. Chủ VPS cần cấp DNS, chứng chỉ, quyền triển khai và thực hiện [runbook](deploy-vps.md).
- Identity fixture và document membership seed thay C02. Tách release an toàn, tỷ lệ giới hạn API và lưu trữ thật là bước tiếp theo trước khi nhận người dùng thật.
