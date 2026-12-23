# Tự kiểm thử C04 từng bước

## 1. Khởi động local

Mở PowerShell ở thư mục gốc DocumentAssistant. Cần Docker Desktop, Node và Chrome.

```powershell
$c04 = 'poc/team-c-backend/experiments/C04'
$src = 'poc/team-c-backend/src/c04'
$tests = 'poc/team-c-backend/tests/c04'
docker compose -f "$c04/compose.local.yml" up -d --wait --build
npm.cmd ci --prefix $src
Invoke-RestMethod http://127.0.0.1:18084/healthz
```

## 2. Mở từng nền tảng

| Nền tảng | Thao tác |
| --- | --- |
| Web | Mở [C04 local](http://127.0.0.1:18084) trong cửa sổ Chrome. Mở thêm cửa sổ hoặc profile khác nếu thử Web ↔ Web. |
| Windows | Trong PowerShell chạy lệnh Electron bên dưới. Dùng một token riêng cho mỗi client. |
| Android AVD | Mở Pixel 8 AVD trong Android Studio rồi chạy khối lệnh Flutter bên dưới. Dùng đúng ID từ `adb devices -l` nếu khác `emulator-5554`. |

```powershell
Remove-Item Env:C04_FAKE_MEDIA -ErrorAction SilentlyContinue
Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue
$env:C04_ENDPOINT = 'http://127.0.0.1:18084'
npm.cmd --prefix $src run desktop
```

Trong một PowerShell riêng ở gốc repo, mở app Android debug để thử chat:

```powershell
adb devices -l
adb -s emulator-5554 reverse tcp:18084 tcp:18084
Set-Location 'poc/team-c-backend/src/c04/mobile'
flutter pub get
flutter run -d emulator-5554 --dart-define=C04_ENDPOINT=http://127.0.0.1:18084 --dart-define=C04_AUTOCONNECT=true
```

Dùng `c04-local-alice-fixture-token`, `c04-local-bob-fixture-token` hoặc `c04-local-carol-fixture-token` riêng cho từng người rồi bấm **Connect**. Các token này chỉ dùng cho fixture local.

Kiểm tra tên ở dòng **Signed in as** ngay cạnh phần **Call** trên cả hai cửa sổ. Nếu hai cửa sổ dùng cùng tài khoản trong một phòng SFU, LiveKit giữ lượt vào sau và ngắt lượt trước. SFU ở địa chỉ `http://127.0.0.1:18084` dùng LiveKit trong Docker local.

## 3. Thử chat → audio → video

1. **Chat.** Hai client chọn **Team A**. Alice gửi một tin, Bob trả lời. Cả hai phải nhận được tin của bên kia. Reload một client để kiểm tra lịch sử.
   Để gửi file, chọn **Attachment → Choose File** rồi bấm **Send**. Người nhận bấm **Download attachment** ngay trên tin nhắn. Dùng file không rỗng, tối đa 5 MiB. PNG, JPEG, WebP, PDF, TXT và Markdown là các định dạng được hỗ trợ.
2. **Audio.** Cùng phòng, chọn **Mesh** cho Web ↔ Web hoặc **SFU** cho Web ↔ Windows. Bấm **Join voice** ở cả hai đầu. Cấp quyền mic khi Chrome hỏi. Dùng tai nghe hoặc giảm loa để hạn chế vọng khi mở hai client trên cùng máy. Lần lượt nói từ từng đầu, bấm **Mute** và kiểm tra bên kia nghe hoặc mất tiếng đúng lúc. Nếu muốn kiểm thiết bị thật, giữ `C04_FAKE_MEDIA` tắt.
3. **Video.** Bấm **Leave** ở cả hai đầu rồi **Join video**. Mỗi bên cần thấy hình từ đầu kia. Thử **Disable camera**, bật lại rồi **Leave**. Bấm **Collect diagnostics** khi cuộc gọi đang hoạt động để lưu thông tin.

Trên Android AVD, chat có thể chạy ngay qua ADB reverse. Audio/video SFU đã được xác minh qua TURN trên Instabox bằng nguồn media giả lập. Việc nhập địa chỉ local trong AVD chỉ giúp kiểm tra đường API và signaling. Media cần đường ICE tới SFU hoặc TURN. [Evidence Instabox](evidence/instabox-sfu-relay.md) · [Chạy Android](README.md#android-và-ios)

## 4. Chạy từng test tự động

Mở PowerShell từ gốc repo. Chọn một giá trị `C04_MEDIA_ONLY` mỗi lượt. Có thể nối nhiều tên bằng dấu phẩy. Script media tự dùng camera và mic giả lập trên Chrome/Electron.

```powershell
$env:C04_ENDPOINT = 'http://127.0.0.1:18084'
node --test "$tests/functional.mjs"

# Chat hai chiều trên hai Web hoặc Web ↔ Electron
$env:C04_MEDIA_ONLY = 'web-chat-two,windows-electron-chat'
node "$tests/media.mjs"

# Gọi Mesh hai người trên Web
$env:C04_MEDIA_ONLY = 'direct-p2p-voice,direct-p2p-video'
node "$tests/media.mjs"

# Gọi SFU hai người trên Web
$env:C04_MEDIA_ONLY = 'web-sfu-voice-two,web-sfu-video-two'
node "$tests/media.mjs"

# Gọi SFU hai người trên Web ↔ Electron
$env:C04_MEDIA_ONLY = 'web-desktop-sfu-voice-two,web-desktop-sfu-video-two'
node "$tests/media.mjs"
```

Thêm `2>&1 | Tee-Object "$env:TEMP/c04-media.txt"` vào lệnh Node để lưu log. Với Android, script cần `C04_ANDROID_CDP` trỏ tới inspector WebView debug trên AVD và `C04_ENDPOINT` dùng được từ cả máy Windows lẫn AVD. Sau khi đã nối ADB để inspector truy cập được, đặt `$env:C04_MEDIA_ONLY = 'android-webview-chat,web-android-sfu-voice-two,web-android-sfu-video-two'` rồi chạy lại script media. Có thể đặt `$env:C04_ANDROID_FAKE_MEDIA = '1'` để thử transport trong WebView khi không dùng mic AVD. Bài Android qua Instabox cần tunnel signaling và TURN đang hoạt động. [Hướng dẫn APK và ADB](README.md#android-và-ios)
