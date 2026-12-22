# Ước lượng dung lượng và chi phí C04

Các công thức dưới đây tính theo bitrate trung bình của một người, gồm audio và video. Cộng overhead mạng riêng hoặc dùng bitrate đã đo trên interface. Bỏ qua simulcast, retransmission và media được tắt. Giả sử mỗi người nhận tất cả luồng khác. Dùng GB thập phân.

| Đại lượng | Công thức |
| --- | --- |
| Mesh uplink mỗi client | `(n − 1) × b` Mb/s |
| Mesh qua TURN ingress, và riêng egress | `f × n × (n − 1) × b` Mb/s mỗi chiều, với `f` là tỷ lệ đường media qua relay |
| SFU ingress | `n × b` Mb/s |
| SFU egress | `n × (n − 1) × b` Mb/s |
| Egress tháng | `egress_Mbps × số cuộc đồng thời × giờ tải mỗi tháng × 0,45` GB |
| Lưu file | `file/ngày × MB/file × ngày lưu / 1000` GB, cộng backup, PostgreSQL WAL và overhead |
| Chi phí tháng | `giá VPS + max(0, GB egress − allowance) × đơn giá/GB + backup/lưu trữ` |

Ví dụ giả định 3 người, 0,8 Mb/s/người, 2 cuộc đồng thời trong 20 giờ tải mỗi tháng, 30% đường Mesh qua TURN. Egress Mesh/TURN là khoảng 25,9 GB/tháng, SFU là 86,4 GB/tháng. Với 200 giờ tải, nhân cả hai kết quả với 10. Chưa có bảng giá hoặc giới hạn gói VPS của chủ dự án.

Để đo, chạy `docker stats --no-stream` khi rảnh và mỗi 5 giây khi có cuộc gọi. Thu CPU, RAM và Network I/O; media dùng host networking trên VPS nên đọc thêm counter interface/firewall hoặc metric LiveKit, và trừ baseline. Phép thử trên một máy không xác lập công suất VPS hay chất lượng trên mạng di động.

Trong bảy mẫu Docker Desktop thăm dò, mức cao nhất nhìn thấy là API 38% CPU và 54,52 MiB, PostgreSQL 6,57% và 64,22 MiB, SFU 0,87% và 58,71 MiB, TURN 0,39% và 10,65 MiB. Đây là các cực đại quan sát ở những thời điểm lấy mẫu khác nhau. Network I/O trong log là bộ đếm tích lũy. [Mẫu CPU/RAM và I/O](evidence/container-stats.txt)
