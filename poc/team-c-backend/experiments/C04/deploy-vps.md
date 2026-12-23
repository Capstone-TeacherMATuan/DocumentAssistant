# Triển khai C04 trên VPS Linux

Chủ VPS thực hiện các bước dưới đây. C04 dùng dữ liệu synthetic và bốn token fixture. Thay C02 trước khi nhận dữ liệu người dùng thật.

## Chuẩn bị

- Điểm bắt đầu để đo là 2–4 vCPU, 4–8 GiB RAM, 20 GiB trống và cổng mạng từ 100 Mb/s. Đây là cấu hình thử nghiệm, không phải công suất đã xác minh. Tính egress theo [mô hình chi phí](cost.md).
- Chuẩn bị repo đã review ở VPS. Từ máy quản trị, đăng nhập bằng `ssh <SSH_USER>@<PUBLIC_IPV4>`. Trên VPS chạy `docker version`, `docker compose version`, `docker compose ls` và `sudo ss -lntup`.
- Tạo bản ghi A trực tiếp đến IPv4 công khai cho `chat.example.com`, `sfu.example.com`, `turn.example.com`. Cấu hình mẫu dùng IPv4. Tắt proxy CDN trên TURN và định tuyến media trực tiếp. Kiểm tra DNS với `getent ahostsv4 chat.example.com sfu.example.com turn.example.com`.
- Kiểm tra cổng 80/443 đang được dùng bởi dịch vụ nào. Nếu đã có reverse proxy, thêm hai virtual host C04 vào proxy đó và nối C04 bằng mạng Docker phù hợp. Đừng khởi tạo proxy C04 mặc định trên cổng đang phục vụ dịch vụ khác.

## Firewall và TLS

Giữ quyền SSH đang dùng. Áp các rule tương ứng ở firewall VPS và firewall của nhà cung cấp. Không mở TCP 5432, 8080 hay 7880 ra Internet. Caddy dùng TCP 7880 trên host gateway; nếu firewall chặn qua bridge, cho phép riêng subnet bridge của C04 đi tới 7880. Kiểm tra lại cổng từ bên ngoài vì Docker published ports có thể đi qua quy tắc chuyển tiếp riêng.

```bash
sudo ufw allow 80,443/tcp
sudo ufw allow 3478/tcp
sudo ufw allow 3478/udp
sudo ufw allow 5349/tcp
sudo ufw allow 5349/udp
sudo ufw allow 17881/tcp
sudo ufw allow 17882/udp
sudo ufw allow 49180:49260/udp
sudo ufw status numbered
```

Caddy lấy chứng chỉ cho chat và SFU. coturn đọc riêng `fullchain.pem` và `privkey.pem` của TURN từ `C04_TLS_DIR`. Nếu 80 đang trống, chạy `sudo certbot certonly --standalone -d turn.example.com` trước khi khởi động Caddy. Nếu không, dùng ACME DNS-01 hoặc quy trình chứng chỉ hiện có. Sao chép hai file từ thư mục live của certbot tới thư mục cấu hình với quyền chỉ user coturn được đọc private key. Kiểm tra UID bằng `docker run --rm --entrypoint id coturn/coturn:4.7.0`. Khi gia hạn, sao chép bản mới và `docker compose --env-file .env.vps -f compose.vps.yml restart turn`. Dùng DNS-01 để gia hạn mà không tranh cổng 80 hoặc lên lịch bảo trì proxy C04.

## Cấu hình và chạy

Từ gốc repo:

```bash
cd poc/team-c-backend/experiments/C04
umask 077
cp .env.example .env.vps
chmod 600 .env.vps
openssl rand -hex 32
```

Dùng đầu ra mới cho từng biến `C04_DB_PASSWORD`, `C04_SFU_SECRET`, `C04_TURN_SECRET`, `C04_ALICE`, `C04_BOB`, `C04_CAROL`, `C04_OUTSIDER`. Dùng hex cho mật khẩu DB để URL kết nối hợp lệ. Điền domain, email TLS và IPv4. Trên VPS IP công khai gắn vào interface, đặt `C04_TURN_RELAY_IP=<PUBLIC_IPV4>` và `C04_TURN_EXTERNAL_IP=<PUBLIC_IPV4>`. Sau NAT, đặt relay IP là IPv4 private của interface và external IP là `<PUBLIC_IPV4>/<PRIVATE_IPV4>`. Forward cùng số cổng từ firewall tới VPS, gồm cả toàn bộ dải relay UDP. Đổi dải relay thì cập nhật cả env và firewall.

```bash
docker compose --env-file .env.vps -f compose.vps.yml config --quiet
docker compose --env-file .env.vps -f compose.vps.yml up -d --build --wait
docker compose --env-file .env.vps -f compose.vps.yml ps
curl --fail https://chat.example.com/healthz
openssl s_client -connect turn.example.com:5349 -servername turn.example.com </dev/null
docker compose --env-file .env.vps -f compose.vps.yml logs --tail 100 api sfu turn proxy
```

Kiểm tra log để bảo vệ token và SDP. Từ web, mở HTTPS và nhập token fixture. Desktop dùng `C04_ENDPOINT=https://chat.example.com`. Android/iOS nhập địa chỉ đó trong app. SFU dùng `wss://sfu.example.com` do backend trả. Mặc định, coturn phục vụ Mesh và LiveKit dùng UDP 17882 hoặc TCP 17881. Khi cần bắt buộc SFU đi qua coturn, đặt `C04_SFU_FORCE_TURN=1` rồi recreate API. Khi đó TURN phải nhận được kết nối từ client và chuyển tiếp được tới địa chỉ ICE do LiveKit quảng bá. Với mạng chỉ mở 443, cần cấu hình TURN/TLS tương ứng trên một listener hoặc load balancer thích hợp. [Cổng LiveKit](https://docs.livekit.io/transport/self-hosting/ports-firewall/) · [Triển khai LiveKit](https://docs.livekit.io/transport/self-hosting/deployment/)

## Kiểm chứng từ mạng khác

1. Dùng Web và Desktop qua Wi-Fi, cài app Android/iOS theo [README](README.md), đặt ít nhất một máy dùng dữ liệu di động. Mở cùng phòng `Team A` bằng ba token khác nhau. Gửi tin, chụp ảnh và tải file. Dùng token outsider thử đọc file và join. Kết nối lại sau khi mất mạng và kiểm tra tin bỏ lỡ.
2. Chạy Mesh audio rồi video. Thu Diagnostics trên từng máy sau 30 giây. Ghi kiểu ICE candidate được chọn. Candidate `srflx` cho biết địa chỉ phản xạ được thu thập; chỉ gọi là STUN-assisted direct khi cặp đã chọn không qua relay và đường liên mạng hoạt động.
3. Rời phòng, bật Force TURN rồi vào lại. Cặp đã chọn phải có candidate relay; xác nhận audio/video nhận được trên hai đầu. Thử TURN UDP và TCP/TLS riêng bằng cách giữ một URL tương ứng trong stack thử nghiệm. Đổi secret/timestamp trên credential thử nghiệm phải không cấp relay.
4. Chạy SFU với cùng ba người, cùng thiết bị và thời lượng. Lưu Diagnostics, `docker stats --no-stream` của C04 và số byte card mạng trước/sau. RTT là khứ hồi.
5. Tạo 50 token fixture chỉ khi cần benchmark và thêm vào env VPS. Dùng danh sách đó ở máy chạy script rồi xóa biến và recreate API sau phép đo:

```bash
python3 -c 'import secrets; print("C04_BENCH_TOKENS="+",".join(secrets.token_hex(24) for _ in range(50)))' >> .env.vps
docker compose --env-file .env.vps -f compose.vps.yml up -d api
```

Trên máy đo, dùng shell riêng. Tải danh sách token qua kênh quản trị riêng và nạp thành biến môi trường `C04_BENCH_TOKENS`. Từ gốc repo chạy `npm ci --prefix poc/team-c-backend/src/c04` rồi `C04_ENDPOINT=https://chat.example.com C04_BENCH_ROOM=bench node poc/team-c-backend/tests/c04/benchmark.mjs`. Không đưa danh sách token vào log hoặc Git. Chạy xong bỏ biến thử tải trên VPS và recreate API. Kiểm tra nghiệm thu public theo [ma trận](acceptance.md).

## Khắc phục và rollback

- WSS lỗi: kiểm tra DNS, Chứng chỉ, virtual host Caddy và proxy upstream. Nếu phòng chuyển được tín hiệu nhưng không có media, kiểm tra firewall UDP, IP quảng bá và cặp ICE.
- TURN có candidate nhưng không có media: kiểm tra dải relay có forward cùng số cổng, NAT hairpin và địa chỉ relay được quảng bá. Kiểm tra chứng chỉ TURN và giờ hệ thống nếu chỉ TLS hoặc credential hết hạn gặp lỗi.
- Nếu cần rollback, lưu log và backup bằng `docker compose --env-file .env.vps -f compose.vps.yml exec -T db pg_dump -U c04 -d c04 > c04-backup.sql`. Chạy `docker compose --env-file .env.vps -f compose.vps.yml down` để tắt C04 và giữ volume. Dùng cấu hình/image C04 đã lưu để chạy lại. Không dùng `down -v` khi còn cần dữ liệu.
