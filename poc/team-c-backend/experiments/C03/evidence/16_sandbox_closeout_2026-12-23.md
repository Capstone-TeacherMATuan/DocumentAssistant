# Bổ sung kết quả người thử báo — 23/12/2026

Biên bản đối chiếu từ nhật ký hiện có và thông tin người thử cung cấp ngày 23/12/2026, theo giờ Việt Nam. Không chạy lại thanh toán hoặc tạo checkout trong lượt chốt tài liệu.

| Nội dung | Nguồn và mức xác minh |
| --- | --- |
| VNPay thành công và hủy | SQLite/ACK Mailbox và PostgreSQL xác nhận giao dịch NCB thành công cùng hai đơn hủy có IPN mã 24. Ca thiếu số dư chỉ có lỗi hiển thị trên Gateway. IPN cuối của đơn đó là hủy. [IPN thành công](11_vnpay_ncb_live_ipn.md) · [Hai ca hủy](14_sandbox_result_redirect.md) |
| MoMo ATM và Visa | Gateway từ chối ở các lượt thử. Query của ATM vẫn trả 1000 tại lúc kiểm tra. Visa có Query 1002 và C03 ghi failed, subscription cancelled, 0 doanh thu. Người thử đang tải và đăng ký MoMo Test. [ATM](12_zalopay_atm_reconciliation_momo_ipn.md) · [Visa](13_momo_modes_zalopay_554.md) |
| ZaloPay AppID 2554, các thẻ failure | Người thử báo tất cả thẻ failure đã thử đều hiện thành công. Một đơn nhãn failure dùng thẻ đuôi 0047 theo lời người thử có mã đơn và Query Order 1/1 để đối chiếu. C03 giữ confirmed. Chưa có mã đơn hoặc trace riêng cho từng thẻ còn lại. [Query và DB](15_zalopay_2554_card_and_return.md) |
| ZaloPay AppID 2554, tự redirect ở lượt mới nhất | Người thử xác nhận Gateway tự redirect ở lượt mới nhất. Chưa có mã đơn, timestamp và trace HTTP riêng của lượt đó. Trace đã lưu cho lượt mở lại trước đó ghi 303 từ C03 sang Thành công, sau đó 200. [Trace](15_zalopay_2554_card_and_return.md) |

Mốc này vẫn dùng AppID 2554. Ca hủy VNPay và ca lỗi Visa MoMo có bằng chứng riêng. Thử nghiệm ZaloPay hết hạn chứng minh trang Thất bại với đơn hết hạn. Callback thật của MoMo và ZaloPay vẫn chờ kiểm thử.
