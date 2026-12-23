# C04 — Kết quả kiểm thử ngày 23/12/2026

## Chat và cuộc gọi hai người

| Cặp nền tảng | Chat hai chiều | Audio | Video | Môi trường |
| --- | --- | --- | --- | --- |
| Web ↔ Web | PASS | PASS Mesh và SFU | PASS Mesh và SFU | Chrome, C04 local |
| Web ↔ Windows | PASS | PASS SFU | PASS SFU | Chrome và Electron, C04 local |
| Web ↔ Android AVD | PASS | PASS SFU | PASS SFU | Chrome và Android WebView, LiveKit/coturn trên Instabox qua tunnel SSH |

11/11 ca tự động trong bảng đã PASS. Các ca media dùng mic và camera giả lập, truyền qua WebRTC thật. Windows ↔ Android có trao đổi audio/video trong phòng SFU ba người. Ca chat hoặc gọi riêng chỉ có cặp Windows ↔ Android chưa chạy trong lượt này. Bộ HTTP/WebSocket functional cũng PASS. [Log tóm tắt các ca hai người](evidence/pair-recheck.md) · [Kết quả phòng ba người](evidence/instabox-sfu-relay.md)

## Mic thật

| Kiểm tra | Kết quả |
| --- | --- |
| Chrome trên Windows mở mic | PASS. Mic Realtek trả track `live` và được bật. |
| Electron trên Windows mở mic | PASS. Mic Realtek trả track `live` và được bật. |
| Chrome ↔ Electron gọi voice bằng mic thật | PASS cho thu mic và truyền tải. Cả hai đầu có byte RTP audio gửi và nhận tăng qua SFU local. |
| Nghe lời nói và thử tắt mic bằng tai | NOT TESTED. Các lượt tự động chỉ kiểm track và số liệu truyền tải. |
| Mic Android AVD | BLOCKED. WebView báo `NotReadableError: Could not start audio source`. Để sau. |

Các kết quả áp dụng cho máy Windows hiện tại và AVD thử nghiệm. [Số liệu mic thật](evidence/pair-recheck.md) · [Hướng dẫn tự chạy từng ca](TEST_GUIDE.md)
