# Kiểm tra điều hướng kết quả Sandbox ngày 23/12

Đã gọi route qua HTTP trên stack `c03-sandbox` với các đơn đã có kết quả thật. Các phép kiểm thử chọn trang từ trạng thái đã ghi trong PostgreSQL. Đây chưa phải lượt redirect trực tiếp từ gateway sau khi nâng cấp.

| Kiểm tra | Kết quả |
| --- | --- |
| VNPay `CD084F70…`, confirmed qua IPN | HTTP 303 đến `/sandbox/result/success` |
| ZaloPay AppID 2554 `261223_de9a5f8b…`, confirmed qua Query Order | HTTP 303 đến `/sandbox/result/success` |
| MoMo Visa `83B65C18…`, Query thật trả 1002 và DB ghi failed | HTTP 303 đến `/sandbox/result/failure`, kể cả khi query của trình duyệt tự khai thành công |
| ZaloPay pending với query tự khai thành công và checksum sai | HTTP 303 đến `/sandbox/result/pending` |
| Alias `/return` với hai mã đơn trùng tên tham số | HTTP 303 đến `/sandbox/result/pending` |

Ba trang trả HTTP 200. Redirect đặt `Cache-Control: no-store` và `Referrer-Policy: no-referrer`, loại bỏ tham số gateway khỏi URL đích. Tắt access log Uvicorn trên stack Sandbox để không ghi chữ ký trên query string.

Đã tạo hai checkout tại Sandbox thật để người dùng kiểm thử trực tiếp. ZaloPay AppID 2554 `261223_66ddd0fa…` dùng thẻ ATM mô phỏng hết tiền theo tài liệu Sandbox. MoMo `0830d127…` dùng `payWithMethod` để thử thanh toán bằng ví MoMo Test. Hai ca này đang chờ thao tác trên gateway. [Thẻ kiểm thử ZaloPay](https://docs.zalopay.vn/vi/docs/developer-tools/test-instructions/testing/) · [Hướng dẫn ví MoMo Test](https://developers.momo.vn/v3/vi/docs/payment/onboarding/test-instructions/)

## VNPay Sandbox — thanh toán và hủy thực tế

| Đơn | Kết quả IPN đã xác minh | PostgreSQL | Mailbox lưu → ACK |
| --- | --- | --- | --- |
| `8A9B8F5939FF4A6C81ECB83C8DA7D461` | `vnp_ResponseCode=00`, `vnp_TransactionStatus=00`, 199.000 VND | `confirmed`, một dòng doanh thu, gói active | 1,343 giây, lần pull đầu |
| `748AC0FF4D9348B79C4AB9041E1A751F` | `vnp_ResponseCode=24`, `vnp_TransactionStatus=02`, 199.000 VND | `failed`, 0 doanh thu, gói cancelled | 1,649 giây, lần pull đầu |
| `3A1189CEF4654F089816EC86E770CDEF` | `vnp_ResponseCode=24`, `vnp_TransactionStatus=02`, 199.000 VND | `failed`, 0 doanh thu, gói cancelled | 1,944 giây, lần pull đầu |

Đơn `748AC0FF…` từng hiện lỗi thiếu số dư tại gateway và khi đó chưa có IPN. IPN cuối được ghi cho đơn này mang mã hủy `24`. Chưa có bằng chứng IPN thiếu số dư `51`. Người dùng báo thấy Đang xác minh khi trình duyệt quay về sau thao tác hủy. Không có timestamp browser return để tính chính xác khoảng chờ trước khi nhận IPN. Khi gọi lại route return sau ACK, cả hai đơn hủy trả HTTP 303 sang `/sandbox/result/failure`.
