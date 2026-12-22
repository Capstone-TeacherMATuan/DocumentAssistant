# ADR — C04 realtime và media

## Context

C04 cần đo SLO-09 ở 50 kết nối và 500 tin, giữ lịch sử theo ACL, và thử gọi ba người. B01 và B07 trong checkout đang là template. C02 và C07 cung cấp danh tính và triển khai ở giai đoạn sau.

## Options

| Hướng | Đánh đổi |
| --- | --- |
| WebSocket thuần | Hai chiều trên cùng kết nối, tương thích trình duyệt và WebView. Ứng dụng chịu trách nhiệm ACK, cursor, reconnect và chống trùng. Thư viện ws dùng MIT. [WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API) · [ws](https://github.com/websockets/ws) |
| Socket.IO | Có reconnect, heartbeat và fallback. Tăng giao thức, phụ thuộc client SDK và cần cấu hình theo cụm khi scale. Socket.IO dùng MIT. [Socket.IO](https://socket.io/docs/v4/) |
| SSE + HTTP POST | SSE chỉ truyền từ server xuống client nên cần đường gửi riêng cho chat, ACK và ICE. Hợp cho feed một chiều. [WebRTC backend](https://web.dev/articles/webrtc-infrastructure) |
| P2P/mesh/STUN/TURN | P2P truyền media trực tiếp khi ICE tìm được đường. Mesh gửi mỗi track qua nhiều peer. STUN hỗ trợ tìm địa chỉ; TURN tạo relay, tăng băng thông VPS và thêm đường đi. coturn dùng BSD-3-Clause. [WebRTC protocols](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API/Protocols) · [coturn](https://github.com/coturn/coturn) |
| SFU/MCU | SFU chuyển tiếp track với một uplink chính mỗi publisher, đổi lại cần egress server theo số người nhận. MCU phối trộn/transcode phía server nên tăng CPU và giảm khả năng điều khiển track riêng. [LiveKit SFU](https://docs.livekit.io/reference/internals/livekit-sfu/) |
| LiveKit | SDK và quyền theo room dựng nhanh, self-host Apache-2.0. Chế độ TURN tích hợp có thể dùng nếu có bố trí TLS/port phù hợp. [LiveKit](https://github.com/livekit/livekit) · [Triển khai](https://docs.livekit.io/transport/self-hosting/deployment/) |
| mediasoup | SFU linh hoạt và ISC. Cần tự dựng signaling, room lifecycle và chính sách cấp quyền. [mediasoup](https://mediasoup.org/documentation/overview/) · [Mã nguồn](https://github.com/versatica/mediasoup) |
| Janus | VideoRoom và hệ plugin phù hợp nhiều giao thức. Thêm cấu hình gateway và xác thực plugin. Server dùng GPL-3.0. [VideoRoom](https://janus.conf.meetecho.com/docs/videoroom.html) · [Mã nguồn](https://github.com/meetecho/janus-gateway) |
| HTML + Electron + Flutter shell | Chia sẻ client, kiểm tra trong Windows Electron và trong app Flutter riêng. Android WebView và iOS WKWebView có khác biệt về permission, codec và vòng đời. Electron MIT, Flutter BSD. [Electron](https://www.electronjs.org/docs/latest/tutorial/security/) · [Flutter WebView](https://pub.dev/packages/webview_flutter) |
| Flutter/SDK media native toàn bộ hoặc React Native | Media/permission native kiểm soát được sâu hơn. Cần duy trì client Web/Desktop riêng hoặc xác minh kỹ từng plugin. [LiveKit SDK](https://github.com/livekit) |
| PostgreSQL và file | Ghi lịch sử, khóa duy nhất và ACL trong một nguồn dữ liệu. File tối đa 5 MiB lưu bytea để thực nghiệm không phụ thuộc object store. Object storage riêng phù hợp khi cần retention, scan, file lớn và giảm tải backup DB. [PostgreSQL binary data](https://www.postgresql.org/docs/current/datatype-binary.html) |

## Decision

Node/Express, ws, PostgreSQL, LiveKit, coturn và Caddy. Backend đơn tiến trình tuần tự hóa subscribe và ghi theo phòng, rồi phát sau khi DB ghi thành công. Replay dùng cursor DB và khóa idempotency theo phòng, người gửi, mã thao tác. ACK của người nhận tách với ACK đã ghi. Không dùng Redis trong PoC. Khi tăng replica, cần cơ chế phát bền vững và thứ tự nhất quán xuyên tiến trình.

Chat và signaling chia sẻ WS nhưng media đi theo ICE. Peer mới chủ động offer tới peer đã ở trong phòng, track audio/video bật tắt tại chỗ. Đổi loại cuộc gọi thì rời và vào lại. Coturn cấp quyền ngắn hạn cho Mesh bằng REST credentials; SFU cấp access token LiveKit bằng SDK server. Coturn không tham gia phiên SFU hiện tại. Caddy kết thúc HTTPS/WSS, không chuyển tiếp UDP media.

## Evidence

[Ma trận](acceptance.md), [mô hình chi phí](cost.md) và số liệu thô trong [evidence](evidence/).

## Tradeoffs and risks

Token C02 chỉ là fixture bí mật, ACL tài liệu dùng room gắn tài liệu giả lập. Cần thay bằng danh tính và ACL tài liệu thực, rate limit, quản lý vòng đời file và quét nội dung khi đưa ra ngoài PoC. Trình duyệt giữ pending queue trong phiên trang. Reload hoàn toàn bỏ thao tác chưa ACK; tin đã ghi có thể tải lại. Token SFU giới hạn thời gian gia nhập; phiên đang kết nối cần chính sách thu hồi phía C02/LiveKit. Không đo media ngoài mạng local trước khi có VPS và thiết bị.

## Status: Proposed
