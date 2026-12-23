# C03 — MoMo tạm ngừng hỗ trợ tài khoản Sandbox doanh nghiệp

Bộ phận hỗ trợ doanh nghiệp MoMo (`merchant.care`) phản hồi ngày **23/12/2026** rằng MoMo đã ngừng hỗ trợ tài khoản test Sandbox đối với doanh nghiệp cho đến khi có thông báo mới. Nhóm ghi nhận phản hồi ngày 24/12/2026. [Ảnh email đã che địa chỉ cá nhân](reject_from_momo_redacted.png)

| Ca kiểm thử | Trạng thái và bằng chứng |
| --- | --- |
| Tạo checkout và Visa bị từ chối qua Query | Giữ kết quả đã kiểm trước khi ghi nhận phản hồi này. [Kết quả Sandbox](../TEST_RESULTS.md) |
| Thanh toán thành công, IPN thật và đo latency | **BLOCKED**. Nhà cung cấp tạm ngừng hỗ trợ tài khoản test doanh nghiệp. Chạy lại khi MoMo thông báo hỗ trợ trở lại và cấp tài khoản phù hợp. |

Phản hồi đề cập đến hỗ trợ tài khoản test doanh nghiệp. Trạng thái kỹ thuật của các endpoint Sandbox và các tài khoản đã cấp vẫn chưa được xác minh sau thông báo.
