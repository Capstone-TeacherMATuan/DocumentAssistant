# Kiến trúc và đường đi dữ liệu

```mermaid
flowchart LR
  W[Web]
  E[Windows Electron]
  M[Flutter Android / iOS]
  P[Caddy HTTPS và WSS]
  A[C04 API + WebSocket]
  D[(PostgreSQL: ACL, message, file)]
  T[coturn]
  S[LiveKit SFU]
  W & E & M --> P
  P --> A
  P --> S
  A --> D
  W & E & M <-. TURN media .-> T
  W & E & M <-. SFU media .-> S
```

```mermaid
sequenceDiagram
  participant A as Sender
  participant S as C04 WebSocket
  participant D as PostgreSQL
  participant B as Recipient
  A->>S: send(room, operation ID)
  S->>D: authorize and insert once
  D-->>S: committed message ID
  S->>B: message with server timestamp
  S-->>A: stored
  B->>S: received(message ID)
  S-->>A: delivered(recipient)
  Note over B,D: On reconnect subscribe(after last message ID)
```

| Kịch bản | Signaling | Media |
| --- | --- | --- |
| P2P local | WSS hoặc WS local tới C04 | A ↔ B qua host candidates |
| STUN-assisted | C04 và truy vấn STUN | A ↔ B trực tiếp nếu ICE chọn được cặp ngoài relay |
| TURN | C04 và xác thực coturn | A → TURN → B, có thể có relay ở cả hai đầu |
| Mesh ba người | C04 | A ↔ B, A ↔ C, B ↔ C |
| SFU ba người | C04 cấp token, LiveKit xử lý signaling SFU | A, B, C mỗi máy publish lên LiveKit và subscribe track còn lại |
