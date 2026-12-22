# ZaloPay 2554 — thẻ hết tiền và browser return

Kiểm tra ngày 23/12/2026 theo giờ Việt Nam. Chỉ dùng lại các đơn Sandbox đã tồn tại. Người thử báo đơn gắn nhãn failure dùng thẻ ATM đuôi 0047, nhưng Gateway hiển thị thanh toán thành công. C03 không lưu số thẻ nên không thể xác nhận số thẻ độc lập với lời báo của người thử.

## Query Order và PostgreSQL

| Đơn | Query Order Sandbox | PostgreSQL sau đối soát |
| --- | --- | --- |
| 261223_45b7e2429b0c447daa299b8694a85745, nhãn success | return_code=1, sub_return_code=1, zp_trans_id=261223000000203, 199.000 VND | confirmed, một dòng doanh thu 199.000 VND, gói active |
| 261223_e538fa7529324869bcb56a79289d787e, nhãn failure | return_code=1, sub_return_code=1, zp_trans_id=261223000000204, 199.000 VND | confirmed, một dòng doanh thu 199.000 VND, gói active |
| 261223_66ddd0fa35d14c5fbd324a53fe5b10c8, đơn cũ đối chứng | return_code=2, sub_return_code=-54, hết hạn | expired, 0 doanh thu, gói chờ cancelled |

Hai đơn gần nhất trước đối soát là pending, chưa có doanh thu và gói còn chờ. Dùng CLI `--status` để đối soát bằng Query Order thật. Nhãn ca thử không tham gia xác định trạng thái.

## Create Order và điều hướng

- Cấu hình đang chạy là AppID 2554 và `ZALOPAY_REDIRECT_URL=http://127.0.0.1:18083/sandbox/return`. CLI ATM truyền `ZALOPAY_PREFERRED_PAYMENT_METHOD=domestic_card` cho process tạo đơn. Adapter đặt `bank_code=""` và gửi `embed_data` chứa `redirecturl` cùng `preferred_payment_method=["domestic_card"]`. Không có bản ghi raw Create Order của hai đơn cũ để đối chiếu độc lập từng byte. [Tài liệu Create Order](https://docs.zalopay.vn/vi/docs/specs/order-create/)
- Mở lại **checkout đã thanh toán** của đơn `e538fa75…` bằng trình duyệt thử. Trace thực tế ghi Gateway điều hướng đến `http://127.0.0.1:18083/sandbox/return` với `apptransid` đúng đơn, `status=1` và các trường theo đặc tả redirect, gồm `checksum`. C03 trả **HTTP 303** đến `/sandbox/result/success`, trang đích trả **HTTP 200**. Evidence không chứa giá trị chữ ký hay token checkout. [Đặc tả redirect](https://docs.zalopay.vn/vi/docs/guides/payment-acceptance/payment-gateway/intro/)
- Người dùng báo lần đầu phải reload Gateway mới thấy nút Về ngay hoặc được chuyển tự động. Trace trên kiểm chứng lượt mở lại và cho thấy route C03 trả phản hồi bình thường khi browser đã gọi đến. Chưa có trace trước lúc reload để chốt nguyên nhân nội bộ của Gateway. Browser redirect chỉ hiển thị kết quả. Callback được hoãn theo phạm vi lần kiểm tra.
- Gọi route return bằng mã của các đơn thật và chỉ cung cấp mã đơn. Trước đối soát, route trả **303 → pending**. Sau đối soát, hai đơn thanh toán trả **303 → success** và đơn hết hạn trả **303 → failure**. Cả ba trang đích trả **200**. Ca hết hạn là đối chứng cho trang lỗi. Kết quả từ chối thẻ khi còn hạn vẫn cần một giao dịch Sandbox trả lỗi.

Tài liệu ZaloPay còn liệt kê thẻ bị mất hoặc đánh cắp đuôi **0013** và các thẻ hết tiền đuôi **0011**, **0045**. Chưa kiểm chứng hành vi thực tế của những thẻ thay thế trong lượt này. [Thẻ ATM kiểm thử](https://docs.zalopay.vn/vi/docs/developer-tools/test-instructions/testing/)
