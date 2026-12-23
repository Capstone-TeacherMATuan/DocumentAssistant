# B07 Android mobile capabilities PoC

A small native Android Java test harness for the B07 research task. It is not a production document app. Test with synthetic or permitted sample files.

## Open and run in Android Studio

1. Open Android Studio → **Open** → select this `b07-android` folder.
2. Allow Gradle sync to complete. The project uses its Gradle wrapper and Android Gradle Plugin 9.4.1. Configure an Android SDK with API 37 and build tools 36.0.0; Android Studio may ask to install missing components.
3. Select a connected Android device or an emulator, then run the `app` configuration. Camera, share targets, notifications, QR and TTS behavior depend on the device and installed apps.

On the development machine a debug APK was built successfully and installed on an Android API 37 emulator. A debug build can also be made from PowerShell:

```powershell
$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
.\gradlew.bat assembleDebug
```

The APK is at `app/build/outputs/apk/debug/app-debug.apk`. Adapt Java/SDK paths to your own machine. Gradle sync and first dependency downloads need network access.

## What to try

| Capability | Steps | Expected / interpretation |
| --- | --- | --- |
| Camera | Tap **Capture camera image** and accept or cancel in the device's camera app. | The app receives a preview-sized thumbnail. No full-resolution document capture or OCR quality claim. A camera app must be available. |
| OCR | Capture a photo, or choose a local image using **Choose PDF or image**, then tap **OCR selected or captured image**. | ML Kit on-device Latin-script recognizer returns text in the text box. Test 5 lawful Vietnamese/English samples and compare with ground truth manually; no accuracy measurement is built in. |
| QR | Capture or choose an image containing a QR code, then tap **Scan QR**. | Displays first barcode's raw content without opening it. Thumbnail size or image quality can prevent detection. |
| File receive/share | Choose a PDF/image, or use another app's Share action to send one to **B07 Mobile PoC**, then tap **Share selected file**. | Displays its name and invokes Android's share chooser with temporary read permission. External share URI access may be temporary. PDF files are not rendered. |
| Deep links | Tap **Run three link checks**; also use the commands below. | Public demo link displays its ID; private link is denied by a hard-coded simulation; unknown route is invalid. This is not real authentication, authorization or verified Android App Links. |
| Local offline text | Enter text, tap **Save text offline**, then **Load saved text**; test with network disabled on your own device. | Uses app-local preferences; this is not a document sync queue and does not prove B04 mobile behavior. |
| TTS | Enter Vietnamese text and tap **Read text aloud**. | Uses the device's TTS engine; voice/language data may be unavailable and audio must be checked by the user. |
| Notification | Tap **Show local test notification**, grant permission if requested, and tap again. Tap the notification to open its demo link. | This is a **local notification**, not FCM or remote push delivery. |

If a selected image is present, OCR/QR uses it; otherwise it uses the most recently captured thumbnail. Selecting a PDF after capturing a photo leaves the photo as the OCR/QR source. Capturing a new image clears the selected file reference.

For deep-link testing with Android SDK platform tools, replace `adb` with the full path if it is not on PATH:

```powershell
adb shell am start -a android.intent.action.VIEW -d 'b07demo://document/public/123' vn.documentassistant.b07
adb shell am start -a android.intent.action.VIEW -d 'b07demo://document/private/123' vn.documentassistant.b07
adb shell am start -a android.intent.action.VIEW -d 'b07demo://document/unknown/123' vn.documentassistant.b07
```

Inspect the status in the app after each command. The URL scheme is intentionally a local demo; arbitrary scanned QR values are never opened automatically.

## Scope and evidence

Android only; iOS, remote push, actual protected documents and production permissions are **not implemented or verified**. Activity-result APIs are intentionally minimal and deprecated; they should be replaced for production. Camera thumbnail state is not persisted across process death. This app stores only explicitly saved sample text; received content URIs may expire. Synthetic emulator tests cover 5 generated OCR images and one generated QR; physical camera, actual external file exchange, notification tap and TTS audio remain unverified. Do not infer real-document accuracy from synthetic samples.

Record Android OS and device/emulator, source/license of each test sample, actions, expected vs actual, screenshots, OCR output/ground truth and any blockers. `RESULTS.md` reports checks performed so far. To rerun the automated emulator checks on Android 13+, start an emulator and run `.\gradlew.bat connectedDebugAndroidTest`. The tests grant notification permission automatically and use synthetic images; they do not test the permission prompt or device camera.
