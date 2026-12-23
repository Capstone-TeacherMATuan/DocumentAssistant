# C04 — Evidence kiểm tra hai người ngày 23/12/2026

## HTTP, WebSocket và media

| Tên ca | Kết quả quan sát |
| --- | --- |
| `node --test poc/team-c-backend/tests/c04/functional.mjs` | PASS với API, PostgreSQL và WebSocket local |
| `web-chat-two` | PASS, hai chiều |
| `windows-electron-chat` | PASS, hai chiều giữa Chrome và Electron |
| `direct-p2p-voice` | PASS, hai Chrome có track audio và ICE host |
| `direct-p2p-video` | PASS, hai Chrome có hình và ICE host |
| `web-sfu-voice-two` | PASS, hai participant có audio từ xa |
| `web-sfu-video-two` | PASS, hai participant có hình từ xa |
| `web-desktop-sfu-voice-two` | PASS, mỗi đầu có một audio track từ xa |
| `web-desktop-sfu-video-two` | PASS, mỗi đầu có một video và một audio track từ xa |
| `android-webview-chat` | PASS, hai chiều giữa Chrome và Android WebView |
| `web-android-sfu-voice-two` | PASS, mỗi đầu có một audio track từ xa qua Instabox |
| `web-android-sfu-video-two` | PASS, mỗi đầu có một video và một audio track từ xa qua Instabox |

Các ca media chạy bằng `tests/c04/media.mjs` với danh sách tên qua `C04_MEDIA_ONLY`. Web và Electron dùng nguồn media giả lập. Android dùng nguồn giả lập trong WebView, ADB reverse và tunnel SSH tới LiveKit/coturn. [Môi trường Instabox](instabox-sfu-relay.md)

## Mic vật lý và cuộc gọi SFU local

Chrome và Electron đều mở được `Default - Microphone Array (Realtek(R) Audio)` qua `getUserMedia`. Hai track trả về có `readyState=live`, `enabled=true` và `muted=false`. Sau đó Chrome và Electron vào cùng phòng SFU local bằng `Join voice` với nguồn mặc định, không bật cờ fake media. Kết quả sau khi cả hai đầu đã có số liệu inbound, đo qua hai mẫu cách nhau khoảng 2 giây:

| Client | Participant trong phòng | Tăng byte audio gửi | Tăng byte audio nhận |
| --- | ---: | ---: | ---: |
| Chrome | 2 | 5.744 | 10.339 |
| Electron | 2 | 10.339 | 5.744 |

Chỉ thu số đếm WebRTC, không lưu bản ghi âm. Playback được giảm âm lượng trong probe, nên lượt này không đánh giá độ rõ của lời nói.
