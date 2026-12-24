# S002 B07 — Khả năng thiết bị di động: PoC Android giới hạn

## Phạm vi và lựa chọn

Khảo sát camera, OCR, QR, chia sẻ file, deep link, thông báo, lưu offline và text-to-speech cho Document Assistant. Trello: https://trello.com/c/Dmps1vRR. PoC độc lập dùng native Android Java để thử tích hợp Android, không đại diện cho quyết định framework cuối cùng. iOS và remote push chưa triển khai hoặc kiểm thử.

OCR on-device có thể xử lý không gửi ảnh tới server nhưng phụ thuộc model, thiết bị và chất lượng ảnh. OCR phía server cần upload/kết nối và có chi phí, ràng buộc dữ liệu; PoC chọn ML Kit Latin on-device để thử, không so sánh chất lượng hai phương án. Camera sử dụng camera app ngoài và nhận thumbnail, không phải scan độ phân giải đầy đủ. QR dùng ML Kit trên bitmap; chỉ hiển thị nội dung, không tự mở link. Hệ thống dùng Android document picker/share intent; quyền đọc URI chia sẻ có thể tạm thời.

Deep link thử bằng custom scheme: public, private bị từ chối và route lạ. Kiểm tra quyền trong PoC chỉ giả lập, không thay thế xác thực hoặc authorization server. Text offline lưu trong app preferences, không phải đồng bộ offline B04. Thông báo thử là local notification, không phải remote push; TTS dùng Android TTS và phụ thuộc voice trên thiết bị.

## Môi trường và bằng chứng

23/12/2026, Windows 11, Android Studio JBR, Gradle 9.6.0, Android Gradle Plugin 9.4.1, Android API 37 emulator `Medium_Phone_API_37.0`, không có audio. Dữ liệu ảnh sinh tổng hợp trong test. Code, hướng dẫn chạy, test XML và OCR log nằm trong `poc/team-b-cross-platform/experiments/B07` của code PR.

`gradlew.bat connectedDebugAndroidTest`: **6 test pass, 0 fail**. Một test notification ban đầu thất bại do quyền chưa cấp sau khi cài lại test; test cuối cấp quyền qua AndroidX trước khi kiểm tra, không kiểm tra permission prompt.

| Kiểm tra | Kết quả | Giới hạn |
| --- | --- | --- |
| OCR | 5/5 exact match trên ảnh tổng hợp, gồm hai dòng tiếng Việt có dấu. | Gọi ML Kit trực tiếp trên bitmap chữ rõ một dòng; không qua camera/picker, không đại diện scan, ảnh thực hay handwriting. |
| QR | Một QR tổng hợp giải mã khớp nội dung. | Gọi scanner trực tiếp, chưa qua camera. |
| Link | Hàm public/private/unknown trả kết quả mong đợi. | Quyền giả lập; smoke test trước đó chỉ xác nhận Android chuyển intent vào activity, chưa kiểm tra visual end-to-end. |
| Offline text | Nút save/load trả lại văn bản trong cùng activity. | Không tắt mạng hay thử process death; không xác nhận sync B04. |
| Nhận ảnh | Handler ACTION_SEND hiển thị metadata ảnh MediaStore tổng hợp. | Test gọi handler trực tiếp, không từ app ngoài; chưa kiểm tra outgoing share. |
| Notification | NotificationManager ghi nhận local notification sau khi test cấp quyền. | Chưa kiểm tra prompt, tap hoặc remote push. |

## Kết luận và tồn đọng

Bằng chứng tự động cho thấy một số API Android hoạt động trong các tình huống emulator tổng hợp. Sau khi thực hiện theo hướng dẫn kiểm thử thủ công, người dùng báo cáo tất cả capability hoạt động đúng. Đây là kết quả do người dùng báo cáo, tách biệt với test tự động; chưa cung cấp thiết bị/API, dữ liệu, kết quả từng bước hoặc screenshot. Chưa chứng minh độ chính xác OCR trên tài liệu thực, remote push, iOS hoặc bảo mật production. Không phát sinh chi phí dịch vụ trong thử nghiệm local; effort/chi phí triển khai thật chưa đo. Review: pending.
