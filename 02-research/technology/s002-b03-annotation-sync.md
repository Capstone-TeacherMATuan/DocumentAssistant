# S002 B03 — Đồng bộ annotation: nghiên cứu và PoC giới hạn

## Câu hỏi và phạm vi

Kiểm tra tính khả thi của việc lưu và truyền thay đổi annotation giữa các client online. PoC độc lập dùng dữ liệu tổng hợp và hai cửa sổ trình duyệt; chưa kiểm chứng client desktop/mobile hay tọa độ trên PDF thật. Task: https://trello.com/c/Dmps1vRR

## Phương án

| Phương án | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| HTTP polling | Đơn giản, dễ lấy thay đổi sau cursor. | Yêu cầu lặp khi không có thay đổi; độ trễ phụ thuộc chu kỳ poll. |
| HTTP + SSE | HTTP xử lý ghi, SSE đẩy thông báo; phù hợp sự kiện annotation rời rạc. | Cần quản lý stream, reconnect, xác thực và cấu hình proxy; SSE chỉ một chiều. |
| WebSocket | Kênh hai chiều, phù hợp tương tác thường xuyên và nhiều loại sự kiện. | Cần quản lý kết nối, reconnect, phân phối sự kiện và giao thức ứng dụng. |

Chọn HTTP + SSE cho PoC vì phạm vi cần các thay đổi annotation rời rạc và có thể dùng HTTP request/response cho thao tác ghi. Đây là lựa chọn thí nghiệm, chưa phải quyết định stack toàn hệ thống. WebSocket đáng cân nhắc nếu hệ thống cần nhiều tương tác hai chiều; polling có thể là phương án đơn giản khi chấp nhận độ trễ.

Tham khảo: [MDN — SSE](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events); [Figma — multiplayer](https://www.figma.com/blog/how-figmas-multiplayer-technology-works/); [Zotero — lưu annotation trong database](https://www.zotero.org/support/kb/annotations_in_database). Zotero minh họa mô hình lưu annotation riêng, không chứng minh giao thức truyền tải của Zotero.

## Thiết kế và tái hiện

Client gửi HTTP create/edit/delete; server kiểm tra quyền giả lập, ghi SQLite và event cùng transaction rồi xác nhận. SSE gửi event theo cursor; snapshot cùng cursor và event log hỗ trợ đồng bộ lại. Operation ID chống áp dụng lặp; version cũ bị từ chối. Một process, dữ liệu tổng hợp, không có đăng nhập thật. Xem code và hướng dẫn tại `poc/team-b-cross-platform/experiments/B03` trên nhánh code tương ứng.

Chạy `python server.py`, mở hai cửa sổ http://127.0.0.1:8000/ và thử Alice/Bob. Chạy `python -m unittest -v test_poc` để kiểm tra. Chạy `python measure.py --count 1000 --output measurements-1000.csv` khi server đang chạy; công cụ đo tạo dữ liệu thử trong database.

## Kết quả thực tế

Ngày 23/12/2026, Windows, Python 3.11.9, localhost, SQLite tạm, một server process. Automated test: PASS (create/edit/delete, retry, version cũ, quyền, replay, restart). Benchmark: 1.000/1.000 thông báo create nhận được với text mong đợi; p50 31 ms, p95 47 ms, đo từ một Python controller bằng monotonic clock. CSV `b03-results-1000.csv` nằm cùng code PoC. Đây là phép đo tuần tự create event, không phải độ trễ hiển thị UI. Mục tiêu đề xuất SLO-10 p95 ≤3 s chưa được xác nhận trên ba nền tảng hoặc workload đầy đủ; SLO-42 99,5% chưa được xác nhận cho tập thao tác hỗn hợp.

## Kết luận, giới hạn, chi phí

HTTP + SSE khả thi cho kịch bản create tuần tự trên localhost đã thử. Chưa chứng minh native Windows/mobile, PDF thật và tọa độ, concurrent edits, network thực tế, mixed 1.000 operations hay hệ thống nhiều server. Offline/conflict thuộc B04. Không phát sinh chi phí dịch vụ trong thử nghiệm local; effort và chi phí triển khai thực tế chưa đo, cần ước lượng riêng. Review: pending.
