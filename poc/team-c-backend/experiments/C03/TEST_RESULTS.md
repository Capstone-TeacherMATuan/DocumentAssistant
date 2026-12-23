# Kết quả kiểm thử C03 — cập nhật 24/12/2026

Mốc chốt theo giờ Việt Nam. Mỗi trạng thái áp dụng cho đúng ca và loại bằng chứng trong bảng.

| Trạng thái | Điều kiện |
| --- | --- |
| **PASS** | Bằng chứng cho thấy ca kiểm thử đạt kết quả mong đợi. |
| **FAIL** | Ca đã chạy và kết quả quan sát khác kỳ vọng. |
| **BLOCKED** | Còn điều kiện hoặc dependency cần giải quyết để hoàn tất kiểm thử. |
| **NOT TESTED** | Ca chưa được thực hiện. |

## Giao dịch trên Sandbox của provider

| Ngày | Provider và merchant | Phương thức / ca | Kỳ vọng | Kết quả thực tế | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| 22–23/12 | VNPay, terminal Sandbox của nhóm | ATM NCB, thanh toán thành công | IPN hợp lệ, đúng route, ACK, một khoản doanh thu và một gói active, trang Thành công | IPN `00/00`, chữ ký hợp lệ, C03 ghi `confirmed` và đúng một khoản doanh thu, một gói active. Kiểm tra route kết quả trả 303 sang Thành công. [IPN gốc](evidence/11_vnpay_ncb_live_ipn.md) · [Redirect và lần thử sau](evidence/14_sandbox_result_redirect.md) | **PASS** |
| 23/12 | VNPay, terminal Sandbox của nhóm | ATM NCB, thẻ thiếu số dư | Ngân hàng từ chối cuối cùng, C03 ghi failed và hiển thị Thất bại, 0 doanh thu | Gateway hiện thiếu số dư. Chưa có IPN `51` hoặc QueryDr xác nhận từ chối cuối cùng. IPN sau đó là mã hủy `24` và được tính ở ca hủy. [Evidence](evidence/14_sandbox_result_redirect.md) | **BLOCKED** |
| 23/12 | VNPay, terminal Sandbox của nhóm | ATM NCB, hủy tại Gateway | IPN hủy hợp lệ, ACK, đơn failed, gói chờ cancelled, 0 doanh thu | Hai đơn có IPN `24/02`, ACK lần pull đầu, PostgreSQL `failed`, subscription `cancelled`, 0 doanh thu. Sau ACK, gọi lại return nhận 303 sang Thất bại. [Evidence](evidence/14_sandbox_result_redirect.md) | **PASS** |
| 23/12 | VNPay, terminal Sandbox của nhóm | Browser return khi chưa có kết quả xác thực | Trang Đang xác minh, rồi route trả kết quả đã ghi khi kiểm tra lại | Người thử thấy Đang xác minh sau khi bấm hủy. Sau khi IPN được ACK, route trả Thất bại. Chưa có timestamp của browser return để khẳng định thứ tự arrival theo đồng hồ. [Evidence](evidence/14_sandbox_result_redirect.md) | **PASS** cho hành vi hiển thị |
| 22–23/12 | MoMo, `MOMO` | `payWithMethod`, `payWithATM`, `captureWallet`, `payWithCC` | Tạo checkout và kiểm tra phương thức hiển thị | Bốn mode trả `resultCode=0`. Collection Link có ví, ATM và thẻ quốc tế theo lượt thử trình duyệt. Các mode riêng mở đúng loại trang đã kiểm tra. [Request và giao diện](evidence/13_momo_modes_zalopay_554.md) | **PASS** cho checkout |
| 23/12 | MoMo, `MOMO` | Visa qua `payWithMethod`, giao dịch bị từ chối | Query xác nhận failed, trang Thất bại, 0 doanh thu, gói chưa kích hoạt | Query thật trả `1002`, `payType=credit`. PostgreSQL `failed`, gói chờ `cancelled`, 0 doanh thu. Route được kiểm tra lại với đơn đã đối soát và trả 303 sang Thất bại. [Query và DB](evidence/13_momo_modes_zalopay_554.md) · [Redirect](evidence/14_sandbox_result_redirect.md) | **PASS** |
| 22–23/12 | MoMo, `MOMO` | Thanh toán thành công bằng ATM hoặc Visa | Provider xác nhận success, IPN hợp lệ, C03 xác nhận và kích hoạt một lần | Thẻ ATM bị từ chối trên Gateway, Query của lần thử ATM vẫn trả `1000`. Đơn Visa có kết quả từ chối `1002`. Tạm dừng thử lại hai bộ thẻ. [ATM](evidence/12_zalopay_atm_reconciliation_momo_ipn.md) · [Visa](evidence/13_momo_modes_zalopay_554.md) | **FAIL** |
| 24/12 (cập nhật blocker) | MoMo, `MOMO` | Thanh toán thành công bằng ví QR và IPN thật | Quét QR bằng ví Test, IPN xác thực, đúng route và ACK, C03 xác nhận, doanh thu và subscription đúng một lần | MoMo Merchant Care xác nhận tạm ngừng hỗ trợ tài khoản test Sandbox cho doanh nghiệp đến khi có thông báo mới. Chưa có giao dịch success, IPN thật hoặc số đo latency. [Phản hồi MoMo](evidence/17_momo_sandbox_support_suspended.md) | **BLOCKED** |
| 22–23/12 | ZaloPay, AppID **2554** | ATM thành công và đối soát | Query Order xác nhận success, C03 `confirmed`, mỗi đơn một khoản doanh thu và một gói active | Query `1/1`. Các đơn đã đối soát đều ghi đúng một dòng doanh thu 199.000 VND và một subscription active trên mỗi đơn. [Evidence đầu](evidence/12_zalopay_atm_reconciliation_momo_ipn.md) · [Hai đơn gần nhất có mã](evidence/15_zalopay_2554_card_and_return.md) | **PASS** qua Query Order |
| 23/12 | ZaloPay, AppID **2554** | ATM, thẻ dành cho ca bị từ chối | Provider xác nhận thất bại và route về Thất bại | Người thử báo các thẻ failure đã thử đều hiện thành công. Đơn gắn nhãn failure dùng thẻ đuôi 0047 theo báo cáo và có Query `1/1`. C03 ghi success theo Query. Các lượt còn lại chưa có mã đơn để đối chiếu độc lập. [Evidence](evidence/15_zalopay_2554_card_and_return.md) · [Báo cáo bổ sung](evidence/16_sandbox_closeout_2026-12-23.md) | **FAIL** cho dữ liệu thử gây từ chối |
| 23/12 | ZaloPay, AppID **2554** | Browser return và ba trang kết quả | Gateway đưa người dùng về C03, route phản ánh trạng thái đã xác minh | Trace khi mở lại Gateway có 303 sang Thành công rồi 200. Người thử xác nhận lượt mới nhất tự redirect. Đơn hết hạn thật có Query `2/-54`, 0 doanh thu và 303 sang Thất bại. Đơn chưa xác minh trả 303 sang Đang xác minh. [Trace và DB](evidence/15_zalopay_2554_card_and_return.md) · [Lượt mới nhất](evidence/16_sandbox_closeout_2026-12-23.md) | **PASS** cho điều hướng đã quan sát |
| 23/12 | ZaloPay, AppID **2554** | Callback thật | Callback có MAC hợp lệ, đúng route, C03 pull/ACK | Chưa có callback thật để kiểm MAC, chạy pull/ACK hoặc đo latency. Đang chờ cấp AppID riêng. [Evidence](evidence/12_zalopay_atm_reconciliation_momo_ipn.md) · [Blocker](KNOWN_ISSUES.md) | **BLOCKED** |
| 23/12 | Ba provider, Sandbox | Refund settlement, recurring và duplicate IPN thật | Provider xác nhận, ledger và quyền gói nhất quán | Evidence hiện có gồm đối soát lặp, test local và probe hạ tầng. Chưa có lượt Sandbox tương ứng để nghiệm thu các ca này. [Phạm vi](traceability.md) · [Blocker](KNOWN_ISSUES.md) | **NOT TESTED** |

## Acceptance và SLO

Workbook `General Information.xlsx`, sheet `S002-02 PoC`, dòng 24 yêu cầu bằng chứng Sandbox hoặc blocker rõ, replay/tamper webhook, không trừ hoặc kích hoạt lặp, quota đồng thời và ACL minh chứng nợ. Sheet `S002-04 SLO` không gán ngưỡng latency thanh toán hoặc callback riêng cho C03. [Ma trận acceptance và FR](traceability.md)

Các probe VPS gửi chữ ký không hợp lệ và kiểm tra quyền truy cập API. Test local kiểm tra sai số tiền, retry, dead-letter, replay và giới hạn tenant. Các kết quả này chỉ bao phủ hành vi kỹ thuật của Mailbox và C03. [Probe VPS](evidence/10_mailbox_vps.json) · [Mailbox local](evidence/09_mailbox_local.txt) · [Webhook đồng thời](evidence/04_concurrency_webhook.txt)

| Phép đo | Kết quả có bằng chứng | Phạm vi |
| --- | --- | --- |
| VNPay lưu IPN → Mailbox ACK | Thành công 3,712 giây và 1,343 giây, hủy 1,649 giây và 1,944 giây. N=4, cùng đồng hồ VPS. | Hai ca thành công và hai ca hủy. Chưa kết luận p95 hoặc đạt SLO. [Mẫu đầu](evidence/11_vnpay_ncb_live_ipn.md) · [Ba mẫu sau](evidence/14_sandbox_result_redirect.md) |
| ZaloPay, provider ghi thời điểm thanh toán → C03 xác nhận qua Query | Hai mẫu cũ khoảng 166,761 giây và 145,281 giây, gồm thời gian chờ đối soát và đồng hồ khác hệ thống. | Số đo đối soát theo lượt, chưa có latency callback. [Mẫu 1](evidence/12_zalopay_atm_reconciliation_momo_ipn.md) · [Mẫu 2](evidence/13_momo_modes_zalopay_554.md) |
| MoMo/ZaloPay callback và MoMo thanh toán thành công | Chưa có mẫu thực tế. | **BLOCKED** trong phạm vi Sandbox. [Việc còn lại](KNOWN_ISSUES.md) |
| Local regression, đồng thời và HTTPS health | Snapshot regression 91 pass. Quota đạt 3/12 ghế, 10/12 yêu cầu storage với trần 1.000 byte, 20/30 yêu cầu AI. Mẫu health HTTPS p95 361,1 ms trong 12 probe. | Kết quả local và health check, chưa đủ để kết luận về latency thanh toán. [Regression](evidence/07_sandbox_regression.txt) · [Quota](evidence/03_concurrency_quota.txt) · [HTTPS](evidence/10_mailbox_vps.json) |
