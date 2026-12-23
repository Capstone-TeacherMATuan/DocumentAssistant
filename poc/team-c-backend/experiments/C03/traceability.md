# Truy vết yêu cầu C03

Chốt ngày **23/12/2026**. [TEST_RESULTS.md](TEST_RESULTS.md) ghi trạng thái các ca Sandbox thật và tách bằng chứng local. [KNOWN_ISSUES.md](KNOWN_ISSUES.md) ghi công việc còn lại.

Nguồn yêu cầu là workbook S002-01 FR và S002-02 PoC, đối chiếu với prompt C03. Các ca nêu dưới đây nằm trong [bộ test C03](../../tests/c03). Trạng thái mô tả mức đã chứng minh trong PoC.

## Acceptance của workbook

| Tiêu chí | Phạm vi đã chứng minh | Còn mở |
| --- | --- | --- |
| Sandbox từng provider hoặc blocker rõ | VNPay success và hủy qua IPN, ZaloPay 2554 success qua Query Order, MoMo Visa failed qua Query. [Ma trận kiểm thử](TEST_RESULTS.md) | VNPay/ZaloPay từ chối cuối cùng, MoMo success, callback thật MoMo/ZaloPay. [Blocker](KNOWN_ISSUES.md) |
| Replay/tamper và ghi nhận đúng một lần | Regression và race local kiểm tra duplicate, amount/signature và invariant. Đơn thành công thật đã đối chiếu một confirmation, một dòng doanh thu và một gói active. [Race local](evidence/04_concurrency_webhook.txt) · [VNPay](evidence/11_vnpay_ncb_live_ipn.md) · [ZaloPay](evidence/15_zalopay_2554_card_and_return.md) | Chưa chạy duplicate IPN thật từ provider và chưa chứng minh chống thu tiền trùng phía cổng. |
| Quota ghế/storage/AI, quyền tính năng, giới hạn theo tổ chức | Race local, giới hạn và invariant đạt trong mẫu chạy. Quyền theo gói có trong regression. [Quota](evidence/03_concurrency_quota.txt) · [Regression](evidence/07_sandbox_regression.txt) | Chưa đo tải production. |
| Vòng đời gói, nhắc nợ, reject/confirm/ACL, phạm vi không P2P | Được kiểm tra bằng dữ liệu synthetic trong regression, gồm giới hạn truy cập hai đương sự. [Review local](review.md) | Xác thực và minh chứng production nằm ngoài phạm vi PoC. |

Sheet `S002-04 SLO` chưa gán ngưỡng latency thanh toán hoặc callback cho C03. [Các mẫu latency và giới hạn kết luận](TEST_RESULTS.md#acceptance-và-slo)

| FR | Bằng chứng kiểm thử | Trạng thái và phạm vi |
| --- | --- | --- |
| FR2-D07-02 | `test_member_management_role_and_input_checks`, `test_concurrent_seat_additions_never_overflow` | Đã thử quyền thêm thành viên và giới hạn ghế. C02 cung cấp danh tính thật sau. |
| FR2-D09-01 | `test_plans_seeded_with_multiple_tiers_and_limits`, `test_activation_occurs_only_after_confirmed_payment` | Đã thử mua gói qua mock và chỉ kích hoạt sau xác nhận. |
| FR2-D09-02 | `test_renewal_adds_time_once_and_records_payment` | Đã thử gia hạn thêm kỳ và áp dụng thanh toán một lần. |
| FR2-D09-03 | `test_upgrade_policy_immediate_new_term_no_proration_and_usage_carried` | Đã thử nâng cấp theo giá trọn gói và kỳ mới. |
| FR2-D09-04 | `test_seat_limit_enforced_and_usage_reported` | Đã thử used/limit và tranh ghế. |
| FR2-D09-05 | `test_storage_usage_release_and_limit_enforced` | Đã thử số byte dùng, thu hồi và từ chối vượt mức. |
| FR2-D09-06 | `test_ai_same_operation_replay_no_double_deduction`, `test_ai_allowance_resets_in_new_period_window` | Đã thử quota theo tác vụ và tháng UTC. |
| FR2-D09-07 | `test_renewal_validation_states_and_cross_tenant`, `test_upgrade_policy_immediate_new_term_no_proration_and_usage_carried` | Đã thử gói cấp tổ chức và thay đổi entitlement. |
| FR2-D09-08 | `test_org_payment_history_is_org_scoped_and_role_limited` | Đã thử lịch sử trong đúng tổ chức. |
| FR2-D09-09 | `test_admin_seat_limit_config_is_admin_only_and_not_below_usage` | Một phần. Seed gói và chỉnh giới hạn tổ chức. Chưa có màn hình quản trị danh mục gói. |
| FR2-D09-10 | `test_expiry_is_persisted_with_event_and_blocks_operations` | Một phần. Thời hạn từ seed, có hết hạn và lịch sử trạng thái. |
| FR2-D09-11 | `test_admin_storage_limit_config`, `test_concurrent_storage_uploads_never_overflow` | Một phần. Hạn mức cấu hình ở backend, storage dùng metadata. |
| FR2-D09-12 | `test_restricted_feature_entitlement_base_vs_extended` | Một phần. Backend kiểm entitlement từ fixture gói. |
| FR2-D09-13 | `test_ai_allowance_per_feature_usage_and_limit`, `test_ai_allowance_resets_in_new_period_window` | Một phần. Cấu hình qua seed và chạy giới hạn theo loại tác vụ. |
| FR2-D09-14 | [VNPay success/IPN](evidence/11_vnpay_ncb_live_ipn.md) · [Hủy và redirect](evidence/14_sandbox_result_redirect.md) | Success và hủy đạt trên Sandbox. Từ chối cuối do ngân hàng còn BLOCKED. |
| FR2-D09-15 | [ZaloPay 2554 Query Order và redirect](evidence/15_zalopay_2554_card_and_return.md) | Success qua đối soát và trang kết quả đạt. Thẻ dành cho ca từ chối không tái hiện lỗi cuối. Callback chờ AppID riêng. |
| FR2-D09-16 | [MoMo modes và Visa refused](evidence/13_momo_modes_zalopay_554.md) · [Redirect](evidence/14_sandbox_result_redirect.md) · [Phản hồi MoMo](evidence/17_momo_sandbox_support_suspended.md) | Checkout và Visa failure qua Query đạt. Success, IPN thật và latency BLOCKED do MoMo tạm ngừng hỗ trợ tài khoản test Sandbox doanh nghiệp. |
| FR2-D09-17 | [So sánh recurring](provider-matrix.md) | Để sau. Chưa chạy charge theo lịch hoặc luồng consent với provider. |
| FR2-D09-18 | [ZaloPay Query Order](evidence/15_zalopay_2554_card_and_return.md) · [MoMo Query](evidence/13_momo_modes_zalopay_554.md) · `test_reconciliation_mock_ledger_detects_differences` | Đã đối soát các đơn ZaloPay và MoMo nêu trong evidence. Kiểm tra lệch ledger và tenant ở local. QueryDr cho ca VNPay ngân hàng từ chối còn mở. |
| FR2-D09-19 | `test_refund_partial_full_and_revenue_no_duplicate_counting` | Một phần. Hoàn tiền cục bộ và ledger. Chưa xác nhận provider thật. |
| FR2-D09-20 | `test_invoice_requires_confirmed_payment_and_is_idempotent` | Một phần. Chứng từ nội bộ thử nghiệm. |
| FR2-D09-21 | `test_checkout_rejects_unknown_plan_and_bad_inputs`, `test_debt_module_has_no_transfer_wallet_escrow_or_custody` | Đã thử checkout chỉ cho gói dịch vụ. |
| FR2-D10-01 | `test_creditor_creates_debt_for_authorized_debtor_with_reminders_and_history` | Một phần. Hai actor thuộc hai tổ chức khác nhau trong fixture. |
| FR2-D10-02 | Chưa có ca tương ứng | Để sau. Chưa gắn QR hoặc tài khoản ngân hàng. |
| FR2-D10-03 | `test_payable_and_receivable_lists` | Đã thử danh sách phải trả/phải thu theo đúng actor. |
| FR2-D10-06 | Chưa có ca tương ứng | Để sau cho luồng mobile B07. |
| FR2-D10-07 | `test_proof_validation_and_role_checks` | Một phần. Tham chiếu minh chứng synthetic và chờ xác nhận. |
| FR2-D10-09 | `test_debtor_submits_synthetic_proof_then_creditor_confirms_and_reminders_stop` | Đã thử xác nhận và dừng lịch nhắc trong DB. |
| FR2-D10-10 | `test_reject_with_reason_returns_to_payment_pending_and_allows_resubmission` | Đã thử từ chối có lý do và gửi lại. |
| FR2-D10-11 | `test_http_debt_flow_privacy_and_reminders` | Một phần. Giữ lịch sử và tham chiếu synthetic. |
| FR2-D10-12 | `test_only_the_two_parties_can_access_even_against_nonparty_admins`, `test_http_debt_flow_privacy_and_reminders` | Đã thử từ chối admin/người không phải đương sự, kể cả cùng tổ chức. |
| FR2-D10-13 | `test_debt_module_has_no_transfer_wallet_escrow_or_custody` | Đã thử phạm vi nhắc nợ và ghi nhận. |
| FR2-D11-08 | `test_time_bound_offer_honoured_only_inside_window` | Một phần. Áp dụng ưu đãi seed theo thời gian. |
| FR2-D12-13 | `test_refund_partial_full_and_revenue_no_duplicate_counting`, `test_concurrent_duplicate_webhook_same_event_activates_once` | Một phần. Tổng ledger theo tổ chức. Chưa có báo cáo theo kỳ hoặc đối soát production. |
