# C03 — Gói dịch vụ, quota, thanh toán và nhắc nợ

VNPay, MoMo và ZaloPay sandbox cùng Webhook Mailbox đã được bổ sung. Xem [hướng dẫn sandbox và kết quả](sandbox-integration.md). Các số đo dưới đây ghi lại giai đoạn mock trước đó.

PoC P0 chạy trên FastAPI và PostgreSQL 16. Checkout, callback, refund và đối soát dùng nhà cung cấp mock tại chỗ. Khoản nợ lưu minh chứng synthetic và lịch nhắc trong DB. Triển khai và bằng chứng ban đầu do Claude thực hiện. Codex review, giới hạn quyền truy cập và hoàn thiện tài liệu.

## Chạy từ thư mục gốc của repo

Cần Docker Desktop chạy Linux containers và Docker Compose. Stack `c03-poc` dùng volume riêng, không mở cổng ra host. Bộ pytest dựng lại public schema của DB C03. Chạy các lệnh theo thứ tự và chỉ dùng DB thử nghiệm.

```powershell
$c03 = 'poc/team-c-backend/experiments/C03/docker-compose.yml'
docker compose -f $c03 config --quiet
docker compose -f $c03 up -d --wait --build api
docker compose -f $c03 exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/healthz').read().decode())"
docker compose -f $c03 --profile test run --rm -T tests pytest -v -p no:cacheprovider --durations=5 tests/c03
docker compose -f $c03 --profile test run --rm -T tests python scripts/concurrency_quota.py
docker compose -f $c03 --profile test run --rm -T tests python scripts/concurrency_webhook.py
docker compose -f $c03 exec -T db psql -U c03 -d c03 -c "SELECT status, count(*) FROM payments GROUP BY status ORDER BY status"
docker compose -f $c03 down
```

`down` giữ volume để kiểm tra lại sau. `.env.example` chỉ cần khi muốn thay đổi tham số mock. Nếu tạo `.env` cạnh file Compose, truyền `--env-file poc/team-c-backend/experiments/C03/.env` vào các lệnh Compose.

## Nghiệm thu

| Thử nghiệm | Kết quả quan sát |
| --- | --- |
| Mua, gia hạn, nâng cấp, hết hạn, từ chối entitlement, rollback, ACL | [Log pytest của Claude](evidence/02_pytest_full.txt) và [log chạy lại của Codex](evidence/06_leader_pytest.txt) |
| 12 yêu cầu ghế, 12 yêu cầu storage, 30 yêu cầu AI | Lần lượt thành công 3, 10, 20. Storage dừng đúng 1.000 byte. [Log tranh quota](evidence/03_concurrency_quota.txt) |
| Cùng khóa AI, webhook đồng thời, checkout đồng thời | Ledger chỉ trừ một lần cho thao tác lặp. Mỗi thanh toán chỉ tạo một confirmation và một dòng doanh thu. [Log tranh webhook](evidence/04_concurrency_webhook.txt) |
| Trạng thái cuối sau hai script | 9 payment confirmed, 3 pending. Các truy vấn kiểm tra giới hạn và sai lệch counter trong log đều trả 0. [Snapshot SQL](evidence/05_sql_final_state.txt) |
| Minh chứng và nhắc nợ | Chỉ hai actor được chỉ định có thể xem. Xác nhận hoặc hủy dừng nhắc. Ca phủ định gồm admin cùng tổ chức. [Log chạy lại của Codex](evidence/06_leader_pytest.txt) |

Mốc môi trường và phiên bản có trong [log môi trường](evidence/01_environment.txt). Các phép đo dùng dữ liệu synthetic và nhiều kết nối DB. Các số đo chưa đại diện cho tải production.

## Kiến trúc và phạm vi

- [ADR](adr.md) mô tả lựa chọn công nghệ, khóa giao dịch và giới hạn của các dependency thay thế.
- [Sơ đồ trạng thái](states.md) mô tả vòng đời gói, thanh toán và khoản nợ.
- [So sánh nhà cung cấp](provider-matrix.md) ghi tài liệu chính thức và điều kiện sandbox. Sau khi có key vẫn cần triển khai adapter và nghiệm thu sandbox cho từng cổng.
- [Ma trận truy vết 34 FR](traceability.md) chỉ rõ phần đã thử, phần mô phỏng và phần để sau.
- [Nghiệm thu và đánh giá Claude](review.md) ghi các lỗi được sửa và điểm trước khi chỉnh sửa.

`X-Actor-Id` là danh tính fixture. Giữ API trong mạng Compose riêng. Minh chứng chỉ là mã tham chiếu synthetic. Khi tạo khoản nợ, truyền `debtor_actor_id` nếu tổ chức có nhiều actor mang vai trò `debtor_user`. PoC chỉ hỗ trợ khoản nợ giữa hai tổ chức khác nhau. Migration 003 giữ khoản nợ cũ chưa xác định người nợ ở trạng thái chưa gán danh tính, nên người nợ chưa được cấp quyền trên các bản ghi đó.
