# VNPay NCB Sandbox — IPN thực tế ngày 22/12/2026

Người dùng hoàn tất thanh toán bằng thẻ NCB Sandbox. Bằng chứng lấy từ SQLite và log dịch vụ trên VPS qua SSH, cùng PostgreSQL và log pull worker của stack `c03-sandbox`. Các truy vấn kiểm tra chỉ đọc dữ liệu. Merchant ID, thông tin thẻ, mã ngân hàng, chữ ký, payload gốc và credentials không được xuất vào báo cáo.

| Trường đối chiếu | Giá trị |
| --- | --- |
| `vnp_TxnRef` | `CD084F70B2E24187BEA57640AD726AD4` |
| `vnp_TransactionNo` | `15777699` |
| Số tiền | `vnp_Amount=19900000`, tương ứng **199.000 VND**, khớp ownership Mailbox và xác nhận PostgreSQL |
| Kết quả VNPay trong IPN | `vnp_ResponseCode=00`, `vnp_TransactionStatus=00` |
| Chữ ký IPN | Xác minh lại thành công từ payload đã lưu trên VPS. PostgreSQL ghi `signature_valid=true`, `signature_verified=true` |
| Phản hồi IPN của Mailbox | Nhánh `stored` trả HTTP 200 với `RspCode=00`. Audit xác nhận nhánh `stored`. VPS tắt access log HTTP nên không có bản ghi độc lập của phản hồi gốc trên đường truyền |
| Mailbox event và ownership | Event `05da9a6a80014acca385d56970d26c62`, route `056f01d020374cc1bcfe8f9468703bc9`, app `documentassistant-c03`, chế độ `pull` |
| Xử lý C03 | Digest payload gốc trong Mailbox khớp digest của event PostgreSQL. Event có `outcome=applied` |
| ACK | SQLite ghi `status=delivered`, `attempts=1` và mốc ACK. Pull worker ghi `{"processed": 1, "errors": 0}` lúc `11:18:11.000096Z` |
| Thanh toán C03 | `pending → confirmed` cho payment `cd084f70-b2e2-4187-bea5-7640ad726ad4`. Một bản ghi doanh thu và một subscription active gắn với payment |

## Thời gian

| Mốc | UTC |
| --- | --- |
| VNPay ghi `vnp_PayDate` | 11:18:04 |
| Mailbox lưu IPN | 11:18:07.303480 |
| Mailbox cấp lease cho pull worker | 11:18:10.450387 |
| C03 ghi `confirmed_at` | 11:18:10.583106 |
| Mailbox ghi ACK | 11:18:11.015492 |

- Mailbox lưu → cấp lease **3.147 giây** và lưu → ACK **3.712 giây**, cùng đồng hồ VPS.
- Mailbox lưu → C03 ghi xác nhận **khoảng 3.280 giây**, theo đồng hồ VPS và PostgreSQL local.
- VNPay ghi thời điểm thanh toán → C03 ghi xác nhận **khoảng 6.583 giây** và → Mailbox ACK **khoảng 7.015 giây**. Mốc VNPay có độ phân giải một giây và các mốc đến từ nhiều hệ thống.

Workbook `General Information.xlsx`, sheet `S002-02 PoC` dòng C03 và sheet `S002-04 SLO` không quy định ngưỡng latency IPN cho C03. Các số trên là quan sát của một giao dịch sandbox. Không tính p95 hoặc kết luận đạt SLO latency từ mẫu này.

IPN đã xác nhận giao dịch, nên không cần gọi Query Transaction API cho ca này. Quy ước mã IPN được đối chiếu với [tài liệu VNPay PAY](https://sandbox.vnpayment.vn/apis/docs/thanh-toan-pay/pay.html).
