param(
    [Parameter(Mandatory)][string] $Apk,
    [string] $Device = 'emulator-5554',
    [int] $InspectorPort = 19224
)
$ErrorActionPreference = 'Stop'
if ($Device -notmatch '^emulator-\d+$') { throw 'Use a test Android emulator.' }
$package = 'edu.documentassistant.c04_mobile'
function Invoke-Adb {
    & adb -s $Device @args
    if ($LASTEXITCODE -ne 0) { throw 'ADB command failed.' }
}

Invoke-Adb reverse tcp:18084 tcp:18084
Invoke-Adb reverse tcp:17880 tcp:17880
Invoke-Adb reverse tcp:17881 tcp:17881
Invoke-Adb install -r -t -g (Resolve-Path -LiteralPath $Apk).Path
Invoke-Adb shell am start -n "$package/.MainActivity"
$deadline = (Get-Date).AddSeconds(35)
do {
    $pidText = (& adb -s $Device shell pidof $package | Out-String).Trim()
    if ($pidText -match '^\d+$') {
        $sockets = Invoke-Adb shell cat /proc/net/unix | Out-String
        if ($sockets -match "webview_devtools_remote_$pidText\b") { break }
    }
    Start-Sleep -Milliseconds 750
} while ((Get-Date) -lt $deadline)
if ($sockets -notmatch "webview_devtools_remote_$pidText\b") { throw 'The C04 debug WebView did not open.' }

Invoke-Adb forward --no-rebind "tcp:$InspectorPort" "localabstract:webview_devtools_remote_$pidText"
$env:C04_ANDROID_CDP = "http://127.0.0.1:$InspectorPort"
$env:C04_MEDIA_ONLY = 'windows-electron-chat,android-webview-chat,mixed-web-desktop-android-sfu,mixed-web-desktop-android-voice'
try {
    & node (Join-Path $PSScriptRoot 'media.mjs')
    exit $LASTEXITCODE
} finally {
    Invoke-Adb forward --remove "tcp:$InspectorPort"
}
