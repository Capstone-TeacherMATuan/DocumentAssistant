# B07 Android emulator test results

23 December 2026. Host: Windows 11; Android Studio JBR; Android Gradle Plugin 9.4.1 / Gradle 9.6.0. Device: `Medium_Phone_API_37.0`, Android API 37 emulator, no audio. Synthetic generated data only.

`gradlew.bat connectedDebugAndroidTest`: **6 tests passed, 0 failed**. Machine-readable result: `evidence/android-instrumentation-results.xml`. The suite uses AndroidX instrumentation; run it with a booted Android 13+ device/emulator. Notification permission is granted by the test framework, so the actual permission prompt was not tested.

| Check | Observed | Scope |
| --- | --- | --- |
| OCR | 5/5 exact matches; see `evidence/synthetic-ocr-log.txt`. | Five generated clean, single-line Latin-script bitmap images, including two Vietnamese lines with diacritics. Calls ML Kit directly, not camera/picker/UI. This is not an accuracy benchmark for photos, scans, layouts or handwriting. |
| QR | One generated QR code decoded to the expected demo URI. | Calls ML Kit barcode scanner directly on one generated bitmap; not camera capture. |
| Link decisions | Public, private and unknown-route decision functions returned expected values. | Hard-coded simulation, not real authorization or verified HTTPS App Links. Earlier intent-launch smoke check showed Android delivered the three URI intents; visual link destinations were not independently checked. |
| Local text | Save and load buttons returned the saved synthetic text. | Same activity, without actually disabling network or testing process death. Not B04 synchronization. |
| Image receive | The activity's shared-file intent handler displayed the name of a generated MediaStore image. | Intent was delivered directly by the test; no actual external app or outgoing share was exercised. |
| Local notification | With permission automatically granted by the test framework, button posted a notification visible in NotificationManager's active list. | Permission prompt, notification tap and remote push were not tested. |

An initial notification test failed because the test install did not have notification permission. The test was updated to grant that permission before testing; the final suite passed. These automated checks do not establish full B07 acceptance.

## User-reported manual verification

After following the manual verification guide, the user reported that all capabilities worked correctly. This is a user-reported result, separate from the automated run above; device/API, test inputs, individual observations, and screenshots were not supplied. The report does not establish real-document OCR accuracy, production authorization, remote push, or iOS behavior.
