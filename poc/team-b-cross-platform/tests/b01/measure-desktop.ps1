param(
    [Parameter(Mandatory=$true)][string]$ExePath,
    [Parameter(Mandatory=$true)][string]$AppName,
    [int]$Runs = 5,
    [int]$MaxRetries = 3,
    [string]$OutCsv = "poc/team-b-cross-platform/experiments/B01/evidence/b01_desktop_metrics.csv"
)

$dir = Split-Path $OutCsv
if (!(Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
if (!(Test-Path $OutCsv)) {
    "Timestamp,AppName,Run,StartupMs,WorkingSetMB,PrivateMemMB,FolderSizeMB,OSVersion" | Out-File $OutCsv -Encoding utf8
}

$osVer = (Get-CimInstance Win32_OperatingSystem).Caption + " " + (Get-CimInstance Win32_OperatingSystem).Version
$appDir = Split-Path $ExePath
$folderSizeMB = [math]::Round(((Get-ChildItem $appDir -Recurse -File | Measure-Object Length -Sum).Sum / 1MB), 2)

for ($i = 1; $i -le $Runs; $i++) {
    $success = $false
    $attempt = 0

    while (-not $success -and $attempt -lt $MaxRetries) {
        $attempt++
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        $proc = Start-Process -FilePath $ExePath -PassThru
        $proc.WaitForInputIdle(15000) | Out-Null
        $sw.Stop()

        Start-Sleep -Seconds 3
        $proc.Refresh()

        if ($proc.HasExited) {
            Write-Warning "[$AppName] Run $i (attempt $attempt) crashed (ExitCode=$($proc.ExitCode)). Retrying..."
            Start-Sleep -Seconds 4
            continue
        }

        $wsMB = [math]::Round($proc.WorkingSet64 / 1MB, 2)
        $pmMB = [math]::Round($proc.PrivateMemorySize64 / 1MB, 2)

        "$(Get-Date -Format o),$AppName,$i,$($sw.ElapsedMilliseconds),$wsMB,$pmMB,$folderSizeMB,`"$osVer`"" | Out-File $OutCsv -Append -Encoding utf8
        Write-Host "[$AppName] Run $i : Startup=$($sw.ElapsedMilliseconds)ms | RAM=${wsMB}MB | Size=${folderSizeMB}MB"
        $success = $true

        # Đóng app bình thường trước, chỉ ép tắt nếu bị treo
        if ($proc.CloseMainWindow()) {
            $proc.WaitForExit(5000) | Out-Null
        }
        if (-not $proc.HasExited) {
            $proc | Stop-Process -Force -ErrorAction SilentlyContinue
            $proc.WaitForExit(3000) | Out-Null
        }

        Start-Sleep -Seconds 4
    }

    if (-not $success) {
        Write-Error "[$AppName] Run $i failed after $MaxRetries attempts."
    }
}