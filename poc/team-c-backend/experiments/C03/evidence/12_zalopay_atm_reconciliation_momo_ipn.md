# ZaloPay ATM Sandbox và kiểm tra MoMo ATM ngày 22/12/2026

Đối chiếu từ SQLite và log trên VPS, API Sandbox của từng cổng và PostgreSQL C03. Báo cáo bỏ credentials, payload gốc, MAC, chữ ký và thông tin thẻ.

## ZaloPay

| Hạng mục | Kết quả |
| --- | --- |
| Đơn ZaloPay | `261222_e77f9e46cefc4f52ab29fa0e6e06435e` |
| Query Order Sandbox | `return_code=1`, `sub_return_code=1`, «Giao dịch thành công», 199.000 VND, `zp_trans_id=261222000002778` |
| Ownership Mailbox | Đúng app `documentassistant-c03`, đúng route ZaloPay và chế độ `pull`. Key2 local và VPS khớp khi đối chiếu cấu hình mà không xuất giá trị |
| Callback Mailbox | 0 event lúc 16:47:26 UTC. Chưa có payload callback để xác minh MAC, đo latency hoặc kiểm tra pull/ACK |
| Xác nhận C03 | API đối soát gọi Query Order thật. PostgreSQL ghi `pending → confirmed`, event `applied`. Digest lưu trong DB khớp nguồn Query Order |
| Doanh thu và gói | Một dòng doanh thu 199.000 VND và một gói `base_standard` active |
| Thời gian | ZaloPay `server_time` 16:43:19.826 UTC. C03 `confirmed_at` 16:46:06.586643 UTC. Chênh lệch **166,761 giây**, gồm thời gian đợi đến lượt đối soát và sai lệch đồng hồ giữa hệ thống |

VPS trả 405 qua HTTPS cho kiểm tra HEAD trên route POST của ZaloPay. Phép kiểm tra kết nối không tạo callback. Access log Caddy đã ghi mã HTTP và thời gian, bỏ metadata request và response headers. Chưa xác định lý do ZaloPay không xuất hiện trong log ứng dụng hoặc SQLite trước thời điểm kiểm tra. Bước phân định là xem callback log của đơn trong Sandbox Merchant Portal và dùng chức năng resend nếu có. [Tài liệu Callback](https://docs.zalopay.vn/vi/docs/developer-tools/knowledge-base/callback/)

## MoMo

| Hạng mục | Kết quả |
| --- | --- |
| Đơn ATM | `4C8DA75DC401434286263AB405E39F33`. Container dùng `payWithATM`, payload create và chữ ký đã kiểm tra từ request thật. Pay URL mới hiển thị form thẻ. Đơn cũ `B702A4866DD84C63B6BB20E3F196BCAD` được tạo khi cấu hình còn là `captureWallet` |
| Merchant và IPN | PartnerCode, AccessKey, SecretKey và route local khớp cấu hình VPS khi đối chiếu mà không xuất giá trị. HTTPS route nhận kiểm tra HEAD và trả 405 |
| Lỗi phía trình duyệt | Người dùng thấy thông báo từ chối của nhà phát hành, tương ứng mã `1002` trong tài liệu MoMo. Chưa có IPN để xác nhận mã của lần thử |
| Trạng thái API | MoMo Query trả `resultCode=1000`, «Giao dịch đã được khởi tạo, chờ người dùng xác nhận thanh toán.», `transId=0`. C03 vẫn `pending`, chưa ghi doanh thu hoặc kích hoạt gói |
| Callback Mailbox | 0 event lúc 16:47:26 UTC. Chưa có mã và thông điệp IPN thực tế |

Tài liệu MoMo chỉ liệt kê một thẻ ATM cho ca thành công, là thẻ đã thử. Các thẻ còn lại được công bố cho ca bị khóa, thiếu tiền hoặc vượt hạn mức. Cần MoMo xác nhận thẻ ATM Sandbox đang hoạt động cho merchant trước khi báo PASS. [Thẻ ATM kiểm thử](https://developers.momo.vn/v3/vi/docs/payment/onboarding/test-instructions/) · [Mã kết quả MoMo](https://developers.momo.vn/v3/vi/docs/payment/api/result-handling/resultcode/)
