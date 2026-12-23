# C04 — Chat realtime, WebRTC và SFU

PoC P0 cho chat cá nhân/nhóm, thảo luận tài liệu, file riêng, Mesh và LiveKit. Backend PostgreSQL lưu tin trước khi xác nhận đã ghi. Client xác nhận nhận tin riêng với ACK lưu tin. Khi reconnect, trang tải lại tin sau cursor và gửi lại thao tác chưa ACK bằng cùng mã thao tác. Cuộc gọi Mesh cần vào lại nếu mất signaling.

## Chạy local trên Windows

Docker Desktop ở chế độ Linux containers, Node 24, Chrome và PowerShell. Từ gốc repo:

```powershell
$c04 = 'poc/team-c-backend/experiments/C04'
$src = 'poc/team-c-backend/src/c04'
docker compose -f "$c04/compose.local.yml" up -d --wait --build
npm.cmd ci --prefix $src
Invoke-RestMethod http://127.0.0.1:18084/healthz
node --test poc/team-c-backend/tests/c04/functional.mjs
node poc/team-c-backend/tests/c04/benchmark.mjs
$env:C04_STUN_PROBE = 'stun:stun.l.google.com:19302'
node poc/team-c-backend/tests/c04/media.mjs
```

Chạy benchmark khi không chạy media để so sánh các lượt đo. Chrome trong script dùng nguồn media synthetic. STUN probe ở trên là tùy chọn. Đặt `C04_STUN_URLS` cho Compose nếu muốn client thu candidate STUN trong cuộc gọi. Local mặc định không bật STUN public để bài direct có thể tái lập.

Mặc định, LiveKit chọn đường media theo cấu hình SFU. Với môi trường thử chỉ có TURN chuyển tiếp được tới SFU, đặt `C04_SFU_FORCE_TURN=1` rồi recreate API. Client SFU nhận ICE credential ngắn hạn từ API phòng và chọn relay. Cấu hình này cần TURN mà client gọi được và TURN phải kết nối được tới địa chỉ ICE của LiveKit. Gọi video SFU vẫn có thể gửi hình nếu hệ điều hành báo mic không mở được.

Mở `http://127.0.0.1:18084` với các token local `c04-local-alice-fixture-token`, `c04-local-bob-fixture-token`, `c04-local-carol-fixture-token`. Mỗi người dùng cửa sổ riêng và chọn **Team A** để gọi nhóm. Chọn **Discussion · document A** để thử ACL Alice/Bob. Dùng `c04-local-outsider-fixture-token` để kiểm tra tenant B. Các giá trị trên chỉ dùng trên loopback. Không chép sang VPS.

Windows Desktop dùng ứng dụng Electron riêng:

```powershell
if (Test-Path Env:ELECTRON_RUN_AS_NODE) { Remove-Item Env:ELECTRON_RUN_AS_NODE }
$env:C04_ENDPOINT = 'http://127.0.0.1:18084'
npm.cmd --prefix $src run desktop
```

## Android và iOS

App Flutter có màn hình đặt endpoint và dùng WebView của hệ điều hành, với xử lý quyền micro/camera và chọn file tích hợp. Với thiết bị thật, dùng URL HTTPS hợp lệ của C04. Android có thể chạy debug qua ADB reverse và loopback:

```powershell
adb devices -l
adb -s emulator-5554 reverse tcp:18084 tcp:18084
adb -s emulator-5554 reverse tcp:17880 tcp:17880
adb -s emulator-5554 reverse tcp:17881 tcp:17881
Set-Location 'poc/team-c-backend/src/c04/mobile'
flutter pub get
flutter run -d emulator-5554 --dart-define=C04_ENDPOINT=http://127.0.0.1:18084 --dart-define=C04_AUTOCONNECT=true
```

Nếu Flutter tự chọn JDK 25, dùng JDK 21 làm Gradle JDK hoặc chạy wrapper trực tiếp với `JAVA_HOME` trỏ vào JDK 21. Bản debug cho phép HTTP loopback để chạy ADB. Bản release yêu cầu HTTPS. ADB reverse chỉ chuyển TCP, nên bài UDP/TURN xuyên mạng vẫn cần môi trường có đường media thực.

Để tái lập build và bài Android tự động từ gốc repo bằng JDK 21, đặt `JAVA_HOME` đúng phiên bản rồi chạy:

```powershell
$mobile = 'poc/team-c-backend/src/c04/mobile'
$defines = @('C04_ENDPOINT=http://127.0.0.1:18084', 'C04_AUTOCONNECT=true') |
  ForEach-Object { [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($_)) }
Push-Location $mobile
flutter pub get
Push-Location android
./gradlew.bat "-Pdart-defines=$($defines -join ',')" assembleDebug
Pop-Location
Pop-Location
powershell.exe -NoProfile -File poc/team-c-backend/tests/c04/android-smoke.ps1 -Apk "$mobile/build/app/outputs/flutter-apk/app-debug.apk"
```

Script cần Pixel 8 AVD đang chạy và cài APK debug vào emulator. Flutter WebView bật inspector trong debug để script xác minh trên app đã cài.

Khi chỉ muốn đo transport bằng dữ liệu giả lập, đặt `$env:C04_ANDROID_FAKE_MEDIA = '1'` trước khi chạy Android smoke. Script cấp video canvas và âm thanh oscillator ngay trong WebView trên endpoint loopback. WebRTC, TURN và LiveKit vẫn truyền track thật. Chạy riêng với nguồn mặc định để kiểm tra camera và microphone của thiết bị.

Nếu ADB reverse chuyển được signaling nhưng media SFU không vào được, thử đặt `$env:C04_LOCAL_SFU_IP = '<IPv4 private của máy Windows>'` rồi chạy lại `docker compose -f "$c04/compose.local.yml" up -d --wait sfu`. Cấu hình này công bố cổng media 17881 TCP và 17882 UDP trên đúng interface chỉ định. HTTP/WSS local vẫn chỉ ở loopback. Dùng mạng thử nghiệm bạn kiểm soát. Bỏ biến và recreate SFU để trở về cấu hình mặc định.

Trên macOS với Xcode và thiết bị iOS đã cấu hình ký:

```bash
cd poc/team-c-backend/src/c04/mobile
flutter doctor -v
flutter pub get
flutter build ios --no-codesign --dart-define=C04_ENDPOINT=https://chat.example.com
open ios/Runner.xcworkspace
flutter devices
flutter run -d <IOS_DEVICE_ID> --dart-define=C04_ENDPOINT=https://chat.example.com
```

Chọn signing team trong Xcode cho bundle của bạn trước khi chạy trên thiết bị. Thử camera, microphone, upload/download và gọi ba người theo [runbook](deploy-vps.md).

## Bàn giao

- [Tự thử chat, mic, voice và video từng bước](TEST_GUIDE.md)
- [Kết quả kiểm thử tổng hợp](TEST_RESULTS.md)
- [Nghiệm thu và truy vết](acceptance.md)
- [Kết quả và giới hạn](completion.md)
- [ADR và nguồn chính thức](adr.md)
- [Sơ đồ kiến trúc và mạng](topology.md)
- [Runbook VPS](deploy-vps.md) và [ước lượng chi phí](cost.md)

Để dừng local từ gốc repo, chạy `docker compose -f poc/team-c-backend/experiments/C04/compose.local.yml down`. Volume vẫn giữ lịch sử. C03 dùng project riêng.
