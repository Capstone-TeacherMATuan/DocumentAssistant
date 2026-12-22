# ADR — Giao dịch cục bộ cho C03

## Context

C03 cần chứng minh cập nhật quota và xử lý callback đồng thời trên DB thật, kèm quyền xem minh chứng theo actor. C01, C02 và C05 có phạm vi riêng. ADR này ghi quyết định triển khai local ban đầu. Sandbox sau đó bổ sung VNPay, MoMo, ZaloPay và Webhook Mailbox. [Kết quả hiện hành](TEST_RESULTS.md)

## Options

| Phương án | Đánh đổi |
| --- | --- |
| Python/FastAPI + PostgreSQL | HTTP test thuận tiện, khóa dòng và ràng buộc duy nhất kiểm tra trực tiếp được. Một tổ chức có tải cao có thể tranh cùng dòng khóa. |
| Python + SQLite | Dựng nhanh, nhưng cơ chế đồng thời của writer khác PostgreSQL nên kết quả khó dùng để đánh giá tranh chấp theo tenant. |
| NestJS + PostgreSQL | Có cùng bảo đảm DB và cấu trúc module. Thêm phần dựng toolchain và framework cho thử nghiệm hiện tại. |
| Queue hoặc Redis cho mọi thao tác quota | Tách tải bất đồng bộ, nhưng cần xử lý nhất quán giữa nhiều hệ thống và đo thêm các tình huống crash, replay và đối soát. |

## Evidence

[Test PostgreSQL](evidence/06_leader_pytest.txt), [quota đồng thời](evidence/03_concurrency_quota.txt), [webhook đồng thời](evidence/04_concurrency_webhook.txt) và [đối chiếu SQL](evidence/05_sql_final_state.txt).

## Decision

Dùng FastAPI, PostgreSQL 16, Compose và pytest cho PoC. Thực thi ghi dưới `READ COMMITTED`. Quota khóa subscription rồi entitlement và cửa sổ AI khi cần. Callback xác minh đầu vào rồi khóa payment. Các cập nhật payment, confirmation, subscription, entitlement và doanh thu thuộc một giao dịch. Dùng khóa duy nhất cho mã thao tác, giao dịch và bản ghi active theo tổ chức. Điều kiện `CHECK` bảo vệ số đếm quota. Retry có giới hạn đối với lỗi khóa hoặc xung đột DB được phân loại.

Một câu lệnh `UPDATE ... WHERE used + delta <= limit` có thể giảm thời gian giữ khóa của đường đi đơn giản. Cần giữ ghi ledger trong cùng transaction. `SERIALIZABLE` có thể bảo vệ điều kiện nhiều dòng, đổi lại tăng số transaction cần retry. Đo contention thực tế trước khi đổi cơ chế.

## Tradeoffs and risks

C01 được thay bằng giao dịch DB và retry có giới hạn. C02 dùng actor fixture, cần xác thực thực tế trước khi đưa API ra ngoài môi trường cô lập. C05 chỉ ghi lịch nhắc và truy vấn những nhắc nhở đến hạn, chưa gửi push hoặc email. Subscription gắn với tổ chức, lịch quota AI theo tháng UTC. Nâng cấp tính giá trọn gói và bắt đầu kỳ mới ngay sau xác nhận. Không đo hiệu năng production, thu tiền thật hoặc tính chi phí nhà cung cấp. Với pilot, cần test IPN sandbox, chính sách refund và renewal, lưu bằng chứng riêng tư, và retry xuyên dịch vụ.

## Status: Proposed
