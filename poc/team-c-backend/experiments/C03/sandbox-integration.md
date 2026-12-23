# C03 Sandbox và Webhook Mailbox

Mailbox độc lập ở `C:\Users\ACER\Desktop\Capstone\WebhookMailbox`. VPS chạy Compose tại `/opt/webhook-mailbox`, SQLite WAL trên volume riêng và HTTPS Caddy. C03 chạy tại `http://127.0.0.1:18083`. Worker local pull qua HTTPS và ACK sau khi xử lý.

| Provider | Callback public |
| --- | --- |
| VNPay, IPN đã đăng ký | `https://payment.lethanhcong.click/vnpay/ipn` |
| VNPay alias | `https://payment.lethanhcong.click/webhooks/vnpay` |
| MoMo IPN | `https://payment.lethanhcong.click/webhooks/momo/3fe287f5fef34ae28e5890151fc23b40` |
| ZaloPay callback | `https://payment.lethanhcong.click/webhooks/zalopay/9ca833ed06f04ec5b8ecaa1b32e57f90` |

VNPay tra ownership theo merchant và `vnp_TxnRef`. MoMo và ZaloPay nhận URL theo đơn. Return URL local điều hướng sang trang thành công, thất bại hoặc chờ xác minh. Trang kết quả dùng trạng thái C03 đã ghi. Nếu đơn còn pending, trình duyệt phải gửi dữ liệu có chữ ký hợp lệ để C03 tra cứu trực tiếp ở provider cho mục đích hiển thị. Redirect không ghi trạng thái, doanh thu hoặc quyền gói. C03 cập nhật thanh toán qua IPN hoặc API đối soát đã xác thực, sau khi đối chiếu mã đơn, merchant, amount, currency và mã giao dịch.

## Chạy và thử giao dịch

Khi tiếp tục kiểm thử, chạy PowerShell từ thư mục gốc DocumentAssistant và khởi động stack nếu đang tắt. Tạm dừng thử mới cho MoMo đến khi hỗ trợ Sandbox doanh nghiệp được mở lại và nhóm có tài khoản phù hợp. [Phản hồi MoMo](evidence/17_momo_sandbox_support_suspended.md)

```powershell
$p = 'poc/team-c-backend/experiments/C03'
$stack = @('-p','c03-sandbox','--env-file',"$p/.env",'-f',"$p/docker-compose.yml",'-f',"$p/compose.sandbox.yml")
docker compose @stack --profile pull up -d --build --wait api pull
$cli = "$p/scripts/sandbox_checkout.py"
```

```powershell
# Chỉ chạy sau khi MoMo hỗ trợ lại và đã có tài khoản test phù hợp
python $cli --provider momo --method wallet --amount 199000
python $cli --provider zalopay --method atm --amount 199000 --case success
python $cli --provider zalopay --method atm --amount 199000 --case failure
python $cli --provider vnpay --method atm --amount 199000 --case success
python $cli --provider vnpay --method atm --amount 199000 --case failure
python $cli --provider vnpay --method atm --amount 199000 --case cancel
python $cli --status '<payment_id>'
```

Chạy từng lệnh tạo đơn khi sẵn sàng thanh toán. CLI mở trình duyệt và in URL, payment ID, mã đơn phía cổng và thời hạn theo giờ Việt Nam. Mỗi lần chạy tạo một tổ chức thử và mã đơn mới. Số tiền tùy chọn chỉ áp dụng bên trong CLI Sandbox. Gói và giá trên HTTP API C03 giữ nguyên. Giá trị `--case` dùng để ghi nhãn lần chạy, còn thẻ test quyết định kết quả. Thêm `--no-browser` nếu chỉ cần URL.

Lệnh `--status` đối soát qua API provider, in trạng thái PostgreSQL, số dòng doanh thu và số tiền, subscription, mã giao dịch do provider cấp nếu có, và event Mailbox của đúng đơn. Trường `acked` là thời điểm Mailbox nhận ACK. Lưu bản chụp tại `%TEMP%\c03-sandbox\status-<payment_id>.json`. Có thể chạy lại lệnh để xem trạng thái mới. `pending` vẫn là đang xác minh. Với lần thử thẻ ZaloPay bị từ chối nhưng đơn còn có thể thanh toán lại, CLI phân biệt `attempt_failed` với trạng thái đơn PostgreSQL.

| Ca | Thẻ Sandbox | Thông tin |
| --- | --- | --- |
| MoMo ATM, tạm dừng | 9704 0000 0000 0018 | NGUYEN VAN A, 03/07 |
| MoMo Visa, tạm dừng | 4111 1111 1111 1111 | NGUYEN VAN A, 05/26, CVC 111. Hạn thử công bố đã qua |
| ZaloPay ATM thành công | 9704540000000062 | NGUYEN VAN A, ngày phát hành 10/18 |
| ZaloPay ATM hết tiền | 9704540000000047 | NGUYEN VAN A, ngày phát hành 10/18 |
| VNPay NCB thành công | 9704198526191432198 | NGUYEN VAN A, ngày phát hành 07/15, OTP 123456 |
| VNPay NCB thiếu số dư | 9704195798459170488 | NGUYEN VAN A, ngày phát hành 07/15 |
| VNPay hủy | Không cần nhập thẻ | Chọn ATM/tài khoản ngân hàng, chọn NCB rồi bấm Hủy thanh toán trên gateway |

VNPay `--method atm` mở gateway hiện có. Chọn ATM/tài khoản ngân hàng và NCB ngay tại đó. Nhãn `--case` không quyết định kết quả và được lưu theo `payment_id` cho lệnh `--status`. Không đóng tab để thay cho thao tác hủy trên gateway. VNPay công bố mã `51` cho thiếu số dư và `24` cho người dùng hủy. [Thẻ Sandbox VNPay](https://sandbox.vnpayment.vn/apis/vnpay-demo/) · [Mã kết quả VNPay](https://sandbox.vnpayment.vn/apis/docs/bang-ma-loi/)

Để quan sát browser return đến sớm, ghi nhận trang đích ngay khi quay về C03, rồi mới chạy `--status`. Nếu đã có IPN hợp lệ hoặc QueryDr đã xác minh được kết quả, trang đích phản ánh kết quả đó. Nếu chưa có căn cứ xác minh, trang hiển thị Đang xác minh. Lần gọi status có thể tự đối soát qua QueryDr và cung cấp thời điểm nhận IPN, ACK, chữ ký của event đã xử lý, doanh thu và subscription. Với thất bại hoặc hủy đã xác nhận, C03 ghi `failed`, subscription `cancelled` và 0 doanh thu. Nếu VNPay không gửi IPN thì báo cáo chưa có event Mailbox cho đơn đó.

AppID ZaloPay đang dùng là 2554. Stack thử 554 đã dừng và giữ lại dữ liệu. AppID, Key1, Key2 và callback được lấy từ environment. Khi nhận AppID riêng, cấp route tương ứng trong Mailbox, cập nhật `ZALOPAY_APP_ID`, `ZALOPAY_KEY1`, `ZALOPAY_KEY2`, `ZALOPAY_CALLBACK_URL` và `MAILBOX_ZALOPAY_ROUTE_ID`, rồi recreate API và pull. Callback 2554 vẫn chờ xác minh. [Thẻ MoMo](https://developers.momo.vn/v3/vi/docs/payment/onboarding/test-instructions/) · [Thẻ ZaloPay](https://docs.zalopay.vn/vi/docs/developer-tools/test-instructions/testing/)

Với push, cấu hình `MAILBOX_DELIVERY_MODE=push` và đăng ký backend HTTPS được allowlist ở `POST /integrations/mailbox`. Với refund sandbox, bật `C03_ENABLE_SANDBOX_REFUND=1` sau khi đã có giao dịch sandbox confirmed. `POST /payments/{payment_id}/sandbox-refunds` nhận `amount_minor`, `reason` và `idempotency_key`. Timeout giữ reservation để tránh gửi lại. MoMo/ZaloPay dùng `POST /payments/{payment_id}/sandbox-refunds/{refund_id}/reconcile` trước khi ghi giảm doanh thu. VNPay PAY cần đối chiếu hoàn tiền trên Merchant Portal.

## Kết quả chốt ngày 23/12/2026

| Hạng mục | Trạng thái |
| --- | --- |
| VNPay | **PASS** checkout, success NCB và hai ca hủy qua IPN thật. Từ chối cuối do ngân hàng còn **BLOCKED**. [Success](evidence/11_vnpay_ncb_live_ipn.md) · [Hủy và redirect](evidence/14_sandbox_result_redirect.md) |
| MoMo | **PASS** checkout bốn mode và ca Visa failed qua Query. Success qua ví, IPN thật và latency đang **BLOCKED**. Tạm dừng ATM/Visa. [Evidence](evidence/13_momo_modes_zalopay_554.md) |
| ZaloPay 2554 | **PASS** thanh toán và đối soát, trang Thành công, Thất bại với đơn hết hạn và Đang xác minh. Người thử xác nhận tự redirect ở lượt mới nhất. Các thẻ dành cho ca failure đã thử lại hiện success. Callback thật đang **BLOCKED** chờ AppID riêng. [Trace và Query](evidence/15_zalopay_2554_card_and_return.md) · [Bổ sung](evidence/16_sandbox_closeout_2026-12-23.md) |

[Ma trận kỳ vọng, kết quả thực tế và SLO](TEST_RESULTS.md) · [Blocker và kế hoạch tiếp tục](KNOWN_ISSUES.md)

Credentials chuyển từ ba probe sang `.env` local đã ignore. Audit exact match không tìm thấy secret từ probe trong index hoặc Git history reachable. Callback raw lưu trong SQLite để xác minh lại, cần hạn chế truy cập và đặt retention trước khi dùng dữ liệu thật. Checkout latency đo đăng ký ownership và tạo checkout. Health latency đo HTTPS từ máy Windows, chưa đại diện latency IPN.
