# Nghiệm thu và đánh giá Claude

Tài liệu này lưu review của bản triển khai local ban đầu. Kết quả Sandbox đến 23/12/2026 và các blocker hiện hành nằm ở [TEST_RESULTS.md](TEST_RESULTS.md) và [KNOWN_ISSUES.md](KNOWN_ISSUES.md).

## Kết quả

Claude triển khai schema, FastAPI, mock, bộ pytest, Compose, hai script đồng thời và các log 01–05. Log Claude ghi 89 ca pass trong 27,20 giây. Sau review, Codex sửa phân quyền bằng actor cụ thể, giới hạn endpoint nhắc nợ và endpoint quản trị theo phạm vi người gọi, xử lý lỗi chữ ký có ký tự ngoài ASCII, bổ sung migration 003 và cập nhật các ca regression. Lượt chạy lại ghi 89 pass, 0 fail, 0 skip trong 28,13 giây, kèm một cảnh báo deprecation của TestClient. [Log chạy lại](evidence/06_leader_pytest.txt)

Docker Compose khởi động được API. `/healthz` trả `{"status":"ok","db":true}`. PostgreSQL ghi nhận hai migration `001_init` và `003_debt_actor`. Các phép đo độc lập từ script của Claude nằm ở [quota](evidence/03_concurrency_quota.txt), [webhook](evidence/04_concurrency_webhook.txt) và [snapshot SQL](evidence/05_sql_final_state.txt).

## Điểm bản Claude trước chỉnh sửa

| Hạng mục | Điểm | Căn cứ trừ điểm |
| --- | --- | --- |
| Coverage | 22/25 | Có các luồng trọng tâm và mock. Chưa gắn QR/tài khoản, còn giới hạn nhiều FR quản trị và không có ma trận chỉ rõ các khoảng trống. |
| Correctness | 22/25 | Các luồng chính pass bộ test ban đầu. Quyết định minh chứng theo vai trò tổ chức cho phép sai người thao tác. Chuỗi chữ ký Unicode đủ dài có thể gây lỗi thay vì bị từ chối. |
| Security và concurrency | 13/20 | Kiểm thử race và ràng buộc DB có bằng chứng. Quyền trên nợ rộng hơn hai đương sự. API nhắc nợ và expiry thiếu kiểm tra người gọi. API đối soát trả dữ liệu toàn hệ thống cho admin một tổ chức. |
| Testing và reproducibility | 18/20 | Có 89 ca đã chạy, Compose và log race. Test cũ coi một số owner/finance cùng tổ chức là đương sự nên bỏ sót lỗi ACL. Thiếu lệnh tái lập trong README. |
| Documentation và evidence | 4/10 | Có raw logs và phiên bản, nhưng README vẫn ở trạng thái mẫu. Thiếu ADR, sơ đồ, so sánh provider và traceability. |
| **Tổng** | **79/100** | Chấm bản đầu trước phần sửa của Codex. |

## Phiên chạy

Ba lần gọi Claude CLI. Lượt nền đầu bị giới hạn quyền ghi. Lượt tiếp tục bị dừng theo yêu cầu người dùng trước khi có file. Lượt terminal tương tác ghi trực tiếp vào repo và tạo các artifact được bàn giao. Gateway cấu hình `claude-opus-5.5-high`, transcript báo nhãn `claude-opus-5.5`. Không xác minh độc lập model phía gateway. Nhật ký phiên terminal trải khoảng 74 phút, bao gồm thời gian chờ thao tác và phê duyệt. Thời gian suy luận thuần, token theo tác vụ và chi phí chính xác là N/A.

Codex hoàn thiện [README](README.md), [ADR](adr.md), [sơ đồ](states.md), [so sánh provider](provider-matrix.md), [truy vết](traceability.md) và log review 06. Kết quả mock của giai đoạn này chỉ phản ánh thao tác và ledger local. [Các lượt Sandbox sau review](TEST_RESULTS.md)
