# S002 B04 — Đồng bộ offline và xử lý xung đột: PoC giới hạn

## Phạm vi

Khảo sát cách giữ thao tác annotation khi mất kết nối, đồng bộ lại và giải quyết xung đột. PoC độc lập sử dụng hai client browser giả lập và dữ liệu tổng hợp; chưa kiểm chứng ứng dụng desktop/mobile. Task: https://trello.com/c/Dmps1vRR

## Phương án và quyết định

Hàng đợi trong bộ nhớ đơn giản nhưng mất khi trang đóng; IndexedDB cho phép lưu dữ liệu có cấu trúc qua lần reload, đổi lại cần quản lý đồng bộ và chịu giới hạn/eviction của browser. PoC dùng IndexedDB và cache app shell sau lần mở online. IndexedDB không tự đồng bộ và không bảo đảm dữ liệu không bị xóa. [MDN: IndexedDB](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API/Basic_Terminology); [MDN: storage quotas](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria).

Với edit xung đột, so sánh last-write-wins (đơn giản nhưng có thể ghi đè), reject version cũ + người dùng chọn (tránh ghi đè âm thầm nhưng tăng thao tác), và tự động merge (phức tạp). Chọn **server-order last-write-wins** cho edit annotation trong PoC: edit hợp lệ được commit sau cùng thắng, không dựa đồng hồ client. Edit offline cũ đến sau có thể ghi đè edit online mới hơn. Xung đột hiếm và mất một edit có thể chấp nhận là giả định sản phẩm, chưa có số liệu xác nhận.

Firestore mô tả last-write-wins cho thay đổi offline cùng document; Figma mô tả thứ tự server cho thuộc tính của design file. Các ví dụ này không chứng minh giải pháp phù hợp cho mọi annotation. [Firestore offline](https://firebase.google.com/docs/firestore/manage-data/enable-offline); [Figma multiplayer](https://www.figma.com/blog/how-figmas-multiplayer-technology-works/).

## Thiết kế và chính sách

Client ghi snapshot và queue vào IndexedDB; trạng thái pending chỉ xác nhận đã lưu local, synced nghĩa là server đã xác nhận. Request được cố định trước lần gửi đầu; retry dùng cùng operation ID. Server SQLite lưu thay đổi và operation ID cùng transaction. Hai client có queue riêng theo identity giả lập; một tab active cho mỗi identity. Đồng bộ tuần tự; lỗi vĩnh viễn được giữ là rejected và thao tác phụ thuộc bị blocked. Không có UI xử lý lại rejected trong PoC.

Edit vs edit: commit hợp lệ sau cùng thắng. Edit sau delete: từ chối, không tự khôi phục. Quyền bị thu hồi: từ chối ghi khi replay. Retry cùng operation ID: trả kết quả cũ, không áp dụng hai lần. Identity và nút thu hồi quyền chỉ giả lập; endpoint thử nghiệm không có bảo vệ và không được dùng production. Có thể phải bấm Sync pending/Refresh khi kết nối server phục hồi; PoC không dùng live SSE subscription ở UI.

## Kết quả và bằng chứng

Ngày 23/12/2026, Windows 11 Pro build 26300, Python 3.11.9, localhost, một server và SQLite tạm, dữ liệu synthetic. `python -m unittest -v test_poc`: 2 test pass, kiểm tra server LWW, retry, delete, permission và tài nguyên app shell. Thử thủ công một pending create được replay và một pending create còn sau server stop + reload; không phải bộ kiểm thử browser tự động.

Chạy `python measure_replay.py`: 20 lượt × 100 create HTTP tuần tự, 2.000/2.000 response khớp operation ID/text, 2.000/2.000 annotation khớp snapshot server, p95 2.860 ms theo nearest-rank trên 20 lượt. Đây **không phải SLO-11**: không đo IndexedDB, ngắt kết nối, reconnect, UI, mixed operations hay ba nền tảng; thời gian snapshot check không tính. SLO-42 đầy đủ chưa được xác nhận. Chi tiết, lệnh, raw CSV và test log nằm tại `poc/team-b-cross-platform/experiments/B04` trong code PR.

## Kết luận và giới hạn

LWW phía server và replay create tuần tự khả thi trong điều kiện local đã đo; bằng chứng offline browser chỉ là smoke test thủ công. Cần thử end-to-end reconnect 20 × 100 và mixed operations, mất response/gián đoạn qua client, desktop/mobile và mạng thực tế trước khi kết luận đạt SLO. Không phát sinh phí dịch vụ trong thử nghiệm local; effort/chi phí thực tế chưa đo. Review: pending.
