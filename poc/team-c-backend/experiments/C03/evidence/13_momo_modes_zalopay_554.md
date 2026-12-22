# MoMo Checkout modes và ZaloPay AppID 554

Các đơn đều được tạo qua API Sandbox thật, giá 199.000 VND. Trang thử dùng URL trả trực tiếp từ API và nằm ngoài repo. Báo cáo không lưu khóa, chữ ký, token checkout hoặc payload gốc.

## MoMo Sandbox

PartnerCode `MOMO`. Bộ thông tin tích hợp được yêu cầu trùng cả ba trường với bộ đã dùng ở lần ATM bị từ chối. Hai file `CollectionLink.js` và `QuickPay.js` trong repo mẫu chính thức cũng dùng cùng bộ. `MoMo.js` dùng `captureWallet`, `CollectionLink.js` dùng `payWithMethod`, và `QuickPay.js` gọi POS với `paymentCode`. [Repo mẫu MoMo](https://github.com/momo-wallet/payment/tree/master/nodejs)

| Mode | Create API | Giao diện kiểm tra từ trang gateway |
| --- | --- | --- |
| `payWithMethod` | `resultCode=0` | Có mục ATM và ví MoMo |
| `payWithATM` | `resultCode=0` | Form ATM, không hiện QR ví |
| `captureWallet` | `resultCode=0` | QR ví |
| `payWithCC` | `resultCode=0` | Form thẻ quốc tế |

Mỗi lần gọi đặt riêng `MOMO_REQUEST_TYPE` và không đổi cấu hình của worker đang chạy. Request thật giữ nguyên mode trong payload và trong chuỗi HMAC. Cả bốn chữ ký khớp khi xác minh lại theo thứ tự `accessKey, amount, extraData, ipnUrl, orderId, orderInfo, partnerCode, redirectUrl, requestId, requestType`. App gửi IPN về route MoMo đã cấp trên VPS. Chưa xác nhận thanh toán hoặc IPN của các đơn này. [Collection Link](https://developers.momo.vn/v3/vi/docs/payment/api/collection-link/) · [MoMo ATM](https://developers.momo.vn/v3/vi/docs/payment/api/atm/onetime/)

## ZaloPay Sandbox

- Mẫu cộng đồng dùng AppID 2554. AppID 554 và bộ Key1/Key2 đi kèm lấy từ tài liệu Sandbox v1 chính thức. Mailbox thêm Key2 cho 554 và giữ các cấu hình cũ. API và pull worker chạy trong stack `c03-zalopay-554` với PostgreSQL, app Mailbox và route riêng, do đó callback 554 không tranh lease với stack 2554 hoặc VNPay. [Tài liệu AppID 554](https://developer.zalopay.vn/en/v1/start/)
- Create Order thật trả `return_code=1`, `sub_return_code=1` và `order_url` trên `qcgateway.zalopay.vn`. Mã đơn `261222_41c23f842d9242a494088f258a5a6c91`. Request gửi `callback_url=https://payment.lethanhcong.click/webhooks/zalopay/488bd26c514141f0bf423023596ed1a9` và `embed_data.redirecturl=http://127.0.0.1:18954/return`.
- Route HTTPS trả 405 cho HEAD qua TLS 1.2, đúng với endpoint nhận POST. Caddy lọc metadata nhạy cảm khỏi log. Tài liệu quy định callback theo Create Order hoặc cấu hình merchant. Việc AppID 554 thực sự gửi callback đến route mới cần xác nhận sau thanh toán. [ZaloPay Create Order](https://docs.zalopay.vn/docs/specs/order-create/)

## Idempotency và trạng thái nghiệm thu

Một lần gọi lại cùng idempotency key cho MoMo `payWithMethod` và một lần cho ZaloPay 554 đều trả đúng payment đã có, `replayed=true`, **0** lần gọi Create mới. Query thật của hai đơn đều trả pending. Hai ca đó chỉ chứng minh idempotency ở bước checkout.

Workbook `General Information.xlsx` yêu cầu sandbox hoặc blocker rõ, kiểm thử replay/tamper, quota đồng thời và ACL nhắc nợ. Sheet `S002-04 SLO` không gán ngưỡng latency callback cho C03. Ca VNPay đã có một mẫu callback thực tế. MoMo và ZaloPay 554 chưa có mẫu thanh toán hoặc callback cho các đơn mới, nên chưa tính latency. Các ca thất bại, hủy, hết hạn, duplicate callback, refund và recovery vẫn cần nghiệm thu bằng kết quả thực tế tương ứng.

## Kết quả lần thao tác tiếp theo ngày 23/12 (giờ Việt Nam)

| Đơn | Bằng chứng Sandbox | PostgreSQL sau đối soát |
| --- | --- | --- |
| ZaloPay 2554 `261223_de9a5f8b132a48519e5939e609943413` | Query thành công, mã giao dịch `261223000000201`, 199.000 VND. Mailbox chưa ghi callback khi kiểm tra | `confirmed`, một dòng doanh thu 199.000 VND, một gói active. Query lặp trả `duplicate` và không tạo thêm dòng doanh thu |
| MoMo `83B65C1828B94A95A28D656E82F32E19`, mode `payWithMethod` | Query trả `1002`, `payType=credit`, «Giao dịch bị từ chối do nhà phát hành tài khoản thanh toán.» Mailbox chưa ghi IPN khi kiểm tra | `failed`, gói chờ chuyển `cancelled`, 0 dòng doanh thu. Query lặp trả `duplicate` |

ZaloPay ghi thời điểm thanh toán 17:12:02.846 UTC và C03 xác nhận 17:14:28.126959 UTC, chênh lệch khoảng 145,281 giây gồm thời gian đến lần đối soát. Không có số đo callback cho hai giao dịch này. Đơn ZaloPay trong bảng là AppID 2554 do script mặc định tạo.

C03 từng chặn đối soát failure của đơn MoMo này vì thời điểm Query sau hạn checkout. C03 nay ghi nhận kết quả Sandbox thất bại cho đơn còn pending và cho phép xử lý lại event thất bại từng bị từ chối vì hạn checkout. Kiểm tra hạn cho thanh toán thành công vẫn áp dụng. Kiểm chứng bằng kết quả Query thật và trạng thái trong PostgreSQL.
