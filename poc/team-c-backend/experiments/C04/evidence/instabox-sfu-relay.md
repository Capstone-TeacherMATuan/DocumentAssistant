# C04 — Instabox SFU qua coturn ngày 23/12/2026

LiveKit 1.9.6 và coturn 4.7.0 chạy trên Instabox. API và PostgreSQL fixture chạy trên Windows trong project Compose thử riêng. Trình duyệt và Electron dùng tunnel SSH loopback, Android AVD dùng thêm ADB reverse. TURN nhận kết nối TCP qua tunnel và chuyển tiếp gói media tới LiveKit bên trong Instabox. Không dùng port public của dashboard cho lượt này. Chỉ dùng tài khoản, dữ liệu và khóa test tạm thời.

## Chẩn đoán

- Lượt kết nối trực tiếp qua ICE TCP qua tunnel mở được phiên signaling trên LiveKit nhưng cả ba client không thiết lập được đường media. Kết quả này thuộc topology thử qua tunnel.
- Sau khi buộc SFU qua coturn, LiveKit ghi nhận cả ba participant active. Android vẫn rời phòng trước khi publish. Probe trực tiếp trong WebView cho thấy camera mở được, còn lấy mic trả `NotReadableError: Could not start audio source` dù quyền Android đã được cấp.
- API SFU có tùy chọn trả ICE credential ngắn hạn cho coturn và route relay bắt buộc. Client video tiếp tục dùng camera nếu thiết bị báo lỗi mở mic. Client voice giữ lỗi mic để người dùng nhận biết.

## Lượt kiểm tra cuối

| Ca | Chrome | Electron | Android WebView | Kết quả |
| --- | --- | --- | --- | --- |
| SFU video, Android dùng camera emulator và mic không mở được | 2 video, 1 audio từ xa | 2 video, 1 audio từ xa | 2 video, 2 audio từ xa | PASS cho video khi Android thiếu mic |
| SFU video, cả ba dùng nguồn synthetic | 2 video, 2 audio từ xa | 2 video, 2 audio từ xa | 2 video, 2 audio từ xa | PASS |
| SFU voice, cả ba dùng nguồn synthetic | 2 audio từ xa | 2 audio từ xa | 2 audio từ xa | PASS |
| Mesh, hai Chrome với Force TURN | Cặp relay/relay, có frame video | — | — | PASS |
| Chat | Nhận tin từ hai app | Gửi tới Chrome | Gửi tới Chrome | PASS |

Môi trường đo dùng Chrome 159, Electron 39.2.7 và Android 14 WebView 159 trên Pixel 8 AVD. Nguồn WebView giả lập là canvas cho video và oscillator cho audio. Các luồng vẫn đi qua WebRTC, coturn và LiveKit. Diagnostic trên Chrome ghi ba participant và cặp ICE `relay/prflx` cho SFU. Các bài HTTP/WS functional cũng PASS. Chưa nghiệm thu truy cập Internet trực tiếp, TURN/TLS public, nhiều mạng độc lập hoặc mic trên thiết bị Android thật.
