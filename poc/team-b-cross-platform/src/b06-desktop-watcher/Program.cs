using System.Collections.Concurrent;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

var evidenceDir = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", "..", "experiments", "B06", "evidence"));
Directory.CreateDirectory(evidenceDir);

var watchDir = Path.Combine(Path.GetTempPath(), "DocAssist_B06_Watch_" + Guid.NewGuid().ToString("N")[..8]);
Directory.CreateDirectory(watchDir);

var allowedExt = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { ".pdf", ".docx" };
var importedHashes = new ConcurrentDictionary<string, string>();
var pendingTimers = new ConcurrentDictionary<string, CancellationTokenSource>();
var eventLogs = new ConcurrentQueue<object>();

int importedCount = 0;
int duplicateBlocked = 0;
int ignoredCount = 0;

void ScheduleProcess(string fullPath, string trigger)
{
    var ext = Path.GetExtension(fullPath);
    if (!allowedExt.Contains(ext))
    {
        Interlocked.Increment(ref ignoredCount);
        eventLogs.Enqueue(new { ts = DateTime.UtcNow, trigger, file = Path.GetFileName(fullPath), action = "IGNORED_EXT" });
        return;
    }

    // Debounce 500ms: hủy timer cũ nếu file đang tiếp tục được ghi
    if (pendingTimers.TryRemove(fullPath, out var oldCts))
    {
        oldCts.Cancel();
        oldCts.Dispose();
    }

    var cts = new CancellationTokenSource();
    pendingTimers[fullPath] = cts;

    _ = Task.Run(async () =>
    {
        try
        {
            await Task.Delay(500, cts.Token);
            if (!File.Exists(fullPath)) return;

            // Chờ file mở khóa (tránh đọc file đang ghi chậm)
            if (!await WaitForFileReadyAsync(fullPath, 5000, cts.Token))
            {
                eventLogs.Enqueue(new { ts = DateTime.UtcNow, trigger, file = Path.GetFileName(fullPath), action = "TIMEOUT_LOCKED" });
                return;
            }

            var hash = ComputeSha256(fullPath);
            if (importedHashes.TryAdd(hash, Path.GetFileName(fullPath)))
            {
                Interlocked.Increment(ref importedCount);
                eventLogs.Enqueue(new { ts = DateTime.UtcNow, trigger, file = Path.GetFileName(fullPath), hash = hash[..12], action = "IMPORTED" });
            }
            else
            {
                Interlocked.Increment(ref duplicateBlocked);
                eventLogs.Enqueue(new { ts = DateTime.UtcNow, trigger, file = Path.GetFileName(fullPath), hash = hash[..12], action = "DUPLICATE_BLOCKED" });
            }
        }
        catch (TaskCanceledException) { /* Bị thay bởi event mới hơn trong cửa sổ debounce */ }
    });
}

static async Task<bool> WaitForFileReadyAsync(string path, int timeoutMs, CancellationToken ct)
{
    var sw = Stopwatch.StartNew();
    while (sw.ElapsedMilliseconds < timeoutMs && !ct.IsCancellationRequested)
    {
        try
        {
            using var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.None);
            if (fs.Length > 0) return true;
        }
        catch (IOException) { }
        await Task.Delay(150, ct);
    }
    return false;
}

static string ComputeSha256(string path)
{
    using var fs = File.OpenRead(path);
    return Convert.ToHexString(SHA256.HashData(fs));
}

static bool SendWindowsToast(string title, string body)
{
    try
    {
        var psScript = $@"
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
$template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$textNodes = $template.GetElementsByTagName('text')
$textNodes.Item(0).AppendChild($template.CreateTextNode('{title}')) > $null
$textNodes.Item(1).AppendChild($template.CreateTextNode('{body}')) > $null
$toast = [Windows.UI.Notifications.ToastNotification]::new($template)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Windows PowerShell').Show($toast)
";
        var psi = new ProcessStartInfo("powershell.exe", $"-NoProfile -NonInteractive -Command \"{psScript.Replace("\"", "\\\"")}\"")
        {
            CreateNoWindow = true,
            UseShellExecute = false
        };
        using var proc = Process.Start(psi);
        proc?.WaitForExit(4000);
        return proc?.ExitCode == 0;
    }
    catch
    {
        return false;
    }
}

using var watcher = new FileSystemWatcher(watchDir)
{
    NotifyFilter = NotifyFilters.FileName | NotifyFilters.LastWrite | NotifyFilters.Size,
    EnableRaisingEvents = true
};

watcher.Created += (_, e) => ScheduleProcess(e.FullPath, "Created");
watcher.Changed += (_, e) => ScheduleProcess(e.FullPath, "Changed");
watcher.Renamed += (_, e) => ScheduleProcess(e.FullPath, "Renamed");

Console.WriteLine($"[B06] Watching temp folder: {watchDir}");
Console.WriteLine("[B06] Simulating 20 file events (slow write, rename, duplicate, burst, ignored)...");

// 1-2. Slow write (2 files ghi nhiều chunk trong 1.2s)
for (int i = 1; i <= 2; i++)
{
    var p = Path.Combine(watchDir, $"slow-paper-{i}.pdf");
    using var fs = new FileStream(p, FileMode.Create, FileAccess.Write, FileShare.None);
    for (int c = 0; c < 4; c++)
    {
        var chunk = Encoding.UTF8.GetBytes($"%PDF-1.4 Slow paper {i} chunk {c}\n");
        await fs.WriteAsync(chunk);
        await fs.FlushAsync();
        await Task.Delay(300);
    }
}

// 3-5. Rename (3 file tải từ trình duyệt: .crdownload -> .pdf)
for (int i = 1; i <= 3; i++)
{
    var tmp = Path.Combine(watchDir, $"download-{i}.crdownload");
    var final = Path.Combine(watchDir, $"renamed-paper-{i}.pdf");
    await File.WriteAllTextAsync(tmp, $"%PDF-1.4 Renamed content {i}");
    await Task.Delay(200);
    File.Move(tmp, final);
}

// 6-10. Duplicate (5 file khác tên nhưng trùng nội dung với renamed-paper-1.pdf)
var dupContent = "%PDF-1.4 Renamed content 1";
for (int i = 1; i <= 5; i++)
{
    await File.WriteAllTextAsync(Path.Combine(watchDir, $"duplicate-copy-{i}.pdf"), dupContent);
}

// 11-18. Burst multi-file (8 file hợp lệ tạo đồng thời — gồm PDF & DOCX)
var burstTasks = Enumerable.Range(1, 8).Select(i =>
{
    var ext = i % 2 == 0 ? ".docx" : ".pdf";
    return File.WriteAllTextAsync(Path.Combine(watchDir, $"burst-doc-{i}{ext}"), $"Unique burst content {i}-{Guid.NewGuid()}");
});
await Task.WhenAll(burstTasks);

// 19-20. Ignored extensions (2 file .tmp, .txt)
await File.WriteAllTextAsync(Path.Combine(watchDir, "ignore-1.tmp"), "temp data");
await File.WriteAllTextAsync(Path.Combine(watchDir, "ignore-2.txt"), "note data");

// Chờ debounce hoàn tất
await Task.Delay(2500);

// Thử bắn Windows Toast Notification
bool toastSent = SendWindowsToast("DocumentAssistant PoC B06", $"Imported {importedCount} files, blocked {duplicateBlocked} duplicates.");

// Kỳ vọng: 2 slow + 3 rename + 8 burst = 13 imported; 5 duplicates blocked
bool passed = (importedCount == 13 && duplicateBlocked == 5);

var resultObj = new
{
    environment = new { os = Environment.OSVersion.ToString(), dotnet = Environment.Version.ToString(), timestamp = DateTime.UtcNow },
    summary = new { totalSimulatedEvents = 20, expectedImported = 13, actualImported = importedCount, expectedDuplicatesBlocked = 5, actualDuplicatesBlocked = duplicateBlocked, ignoredNonTargetEvents = ignoredCount, windowsToastSent = toastSent, status = passed ? "PASS" : "FAIL" },
    logs = eventLogs.ToArray()
};

File.WriteAllText(Path.Combine(evidenceDir, "b06-results.json"), JsonSerializer.Serialize(resultObj, new JsonSerializerOptions { WriteIndented = true }));

var csv = new[]
{
    "Metric,Target,Actual,Status",
    $"Valid Files Imported (Slow+Rename+Burst),13,{importedCount},{(importedCount == 13 ? "PASS" : "FAIL")}",
    $"Duplicates Blocked (SHA-256),5,{duplicateBlocked},{(duplicateBlocked == 5 ? "PASS" : "FAIL")}",
    $"Windows Native Toast Notification,true,{toastSent},{(toastSent ? "PASS" : "WARN")}"
};
File.WriteAllLines(Path.Combine(evidenceDir, "b06-summary.csv"), csv);

// Dọn thư mục tạm
try { Directory.Delete(watchDir, true); } catch { }

Console.WriteLine("\n=== B06 PoC EVIDENCE GENERATED ===");
Console.WriteLine(string.Join('\n', csv));