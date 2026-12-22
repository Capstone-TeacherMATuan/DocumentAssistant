# C03 Sandbox và Webhook Mailbox

Mailbox độc lập ở `C:\Users\ACER\Desktop\Capstone\WebhookMailbox`. VPS chạy Compose tại `/opt/webhook-mailbox`, SQLite WAL trên volume riêng và HTTPS Caddy. C03 chạy tại `http://127.0.0.1:18083`. Worker local pull qua HTTPS và ACK sau khi xử lý.

| Provider | Callback public |
| --- | --- |
| VNPay, IPN đã đăng ký | `https://payment.lethanhcong.click/vnpay/ipn` |
| VNPay alias | `https://payment.lethanhcong.click/webhooks/vnpay` |
| MoMo IPN | `https://payment.lethanhcong.click/webhooks/momo/3fe287f5fef34ae28e5890151fc23b40` |
| ZaloPay callback | `https://payment.lethanhcong.click/webhooks/zalopay/9ca833ed06f04ec5b8ecaa1b32e57f90` |

VNPay tra ownership theo merchant và `vnp_TxnRef`. MoMo và ZaloPay nhận URL theo đơn. Return URL local chỉ hiển thị thông báo. C03 cập nhật thanh toán qua IPN hoặc query đã xác thực, sau khi đối chiếu mã đơn, merchant, amount, currency và mã giao dịch.

## Chạy và thử giao dịch

```powershell
$p = 'poc/team-c-backend/experiments/C03'
$stack = @('-p','c03-sandbox','--env-file',"$p/.env",'-f',"$p/docker-compose.yml",'-f',"$p/compose.sandbox.yml")
docker compose @stack --profile pull up -d --build --wait
python "$p/scripts/sandbox_checkout.py"
Start-Process (Join-Path $env:TEMP 'c03-sandbox/checkout.html')
```

Script tạo tổ chức synthetic và lưu link ký ở thư mục tạm ngoài repo. Dùng `--provider vnpay`, `--provider momo` hoặc `--provider zalopay` để tạo một đơn riêng. Hạn mặc định 15 phút. Chỉ dùng thẻ hoặc tài khoản sandbox. Thử thành công, thất bại, hủy và hết hạn trên các đơn riêng. [Thẻ VNPay](https://sandbox.vnpayment.vn/apis/vnpay-demo/) · [Thẻ ATM MoMo](https://developers.momo.vn/v3/vi/docs/payment/onboarding/test-instructions/) · [Thẻ ZaloPay](https://docs.zalopay.vn/vi/docs/developer-tools/test-instructions/testing/)

```powershell
docker compose @stack logs --tail 30 pull
$sample = Get-Content -Raw (Join-Path $env:TEMP 'c03-sandbox/orders.json') | ConvertFrom-Json
$order = $sample.orders | Where-Object provider -eq vnpay
$headers = @{'X-Actor-Id' = $sample.actors.vnpay}
Invoke-RestMethod "http://127.0.0.1:18083/payments/$($order.payment_id)" -Headers $headers |
  Select-Object id, provider, status, confirmed_at
Invoke-RestMethod "http://127.0.0.1:18083/payments/$($order.payment_id)/reconcile" -Method Post -Headers $headers
```

Với push, cấu hình `MAILBOX_DELIVERY_MODE=push` và đăng ký backend HTTPS được allowlist ở `POST /integrations/mailbox`. Với refund sandbox, bật `C03_ENABLE_SANDBOX_REFUND=1` sau khi đã có giao dịch sandbox confirmed. `POST /payments/{payment_id}/sandbox-refunds` nhận `amount_minor`, `reason` và `idempotency_key`. Timeout giữ reservation để tránh gửi lại. MoMo/ZaloPay dùng `POST /payments/{payment_id}/sandbox-refunds/{refund_id}/reconcile` trước khi ghi giảm doanh thu. VNPay PAY cần đối chiếu hoàn tiền trên Merchant Portal.

## Kết quả

| Hạng mục | Trạng thái |
| --- | --- |
| Checkout C03 → Mailbox ownership → sandbox | **PASS** cả ba. MoMo trả checkout URL với `payWithATM`. VNPay gateway redirect tới trang chọn phương thức. ZaloPay dùng Web Checkout API. [Log](evidence/08_sandbox_checkout.txt) |
| Query trước thanh toán | MoMo và ZaloPay trả pending. VNPay chưa có trạng thái đơn đã thanh toán. Không cập nhật paid. |
| C03 regression và callback fixture | [Log pytest](evidence/07_sandbox_regression.txt). Test fixture tách khỏi bằng chứng sandbox. |
| Mailbox ownership, isolation, lưu khi offline, restart, duplicate, sai tiền/chữ ký, claim/ACK, retry/backoff và replay | **PASS local** với merchant synthetic. [Log](evidence/09_mailbox_local.txt) |
| HTTPS VPS, callback lỗi và API auth | **PASS** kiểm chứng ngoài VPS bằng HTTPS có xác minh chứng chỉ. [Số đo](evidence/10_mailbox_vps.json) |
| Thanh toán success/failed/cancelled/expired, IPN thật, refund settlement | **BLOCKED** ở bước khách thao tác trên gateway sandbox. Chưa có số đo end-to-end sau khi thanh toán. |
| Push tới backend public của C03 | **NOT RUN**. C03 local dùng pull. Retry và SSRF đã được thử local. |

Credentials chuyển từ ba probe sang `.env` local đã ignore. Audit exact match không tìm thấy secret từ probe trong index hoặc Git history reachable. Callback raw lưu trong SQLite để xác minh lại, cần hạn chế truy cập và đặt retention trước khi dùng dữ liệu thật. Checkout latency đo đăng ký ownership và tạo checkout. Health latency đo HTTPS từ máy Windows, chưa đại diện latency IPN.
