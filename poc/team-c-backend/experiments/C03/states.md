# Trạng thái C03

## Gói dịch vụ

```mermaid
stateDiagram-v2
    [*] --> PendingPayment: checkout mua
    PendingPayment --> Active: xác nhận thanh toán
    PendingPayment --> Cancelled: thanh toán thất bại hoặc hết hạn
    Active --> Active: gia hạn, cộng kỳ
    Active --> Expired: hết kỳ
    Expired --> Active: xác nhận gia hạn
    Active --> Superseded: xác nhận nâng cấp
```

Nâng cấp đưa gói cũ sang `superseded` và tạo gói mới `active` trong cùng giao dịch. Mỗi tổ chức có tối đa một gói active.

## Thanh toán

```mermaid
stateDiagram-v2
    [*] --> Pending: checkout
    Pending --> Confirmed: IPN hợp lệ hoặc đối soát xác nhận thành công
    Pending --> Failed: IPN hoặc đối soát xác nhận thất bại hay hủy
    Pending --> Expired: hết hạn
    Confirmed --> PartiallyRefunded: hoàn một phần mock
    Confirmed --> Refunded: hoàn toàn bộ mock
    PartiallyRefunded --> PartiallyRefunded: hoàn thêm một phần mock
    PartiallyRefunded --> Refunded: hoàn nốt mock
```

Callback lặp không tạo payment, confirmation, activation hoặc bản ghi doanh thu mới. Browser return hiển thị Thành công, Thất bại hoặc Đang xác minh dựa trên kết quả kiểm tra. Việc ghi thanh toán do IPN hoặc API đối soát thực hiện. Giao dịch VNPay hủy được lưu là `failed` và gói chờ chuyển `cancelled`. Trạng thái hoàn tiền trong sơ đồ dựa trên kiểm thử mock. [Ma trận Sandbox](TEST_RESULTS.md)

## Khoản nợ

```mermaid
stateDiagram-v2
    [*] --> PaymentPending: chủ nợ tạo
    PaymentPending --> AwaitingConfirmation: người nợ gửi minh chứng
    AwaitingConfirmation --> Confirmed: chủ nợ xác nhận
    AwaitingConfirmation --> PaymentPending: chủ nợ từ chối kèm lý do
    PaymentPending --> Cancelled: chủ nợ hủy
```

Trạng thái `confirmed` và `cancelled` dừng các nhắc nhở đã lên lịch. Minh chứng có lịch sử riêng gồm `pending`, `accepted` và `rejected`.
