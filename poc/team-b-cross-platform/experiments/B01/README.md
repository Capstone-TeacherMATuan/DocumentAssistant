# B01 — Framework selection
Priority: P0
Status: Done (Desktop & Web MFE measured)

## Owner / reviewer
- Owner: Nguyễn Gia Thịnh (Team B)
- Co-owner: Nguyễn Hưng Thịnh (Team B)
- Reviewer: Team C (Công Lê Thành / Nguyễn Phúc Hậu)

## Requirement IDs and research question
- FR/NFR/SLO: FR2-D08-14, NFR-02, NFR-04, NFR-05, NFR-06, NFR-17, SLO-06 (Web LCP p75 ≤ 2500ms).
- Research question: Giữa WinUI 3 và .NET MAUI (kèm kiến trúc Web Micro-frontend), lựa chọn nào đạt hiệu năng (startup/RAM/build size/LCP) và khả năng tích hợp Native API Windows tốt nhất cho DocumentAssistant?

## Alternatives
- Desktop Windows: WinUI 3 (Windows App SDK) vs .NET MAUI (Windows target).
- Web Micro-frontend: Vite Module Federation (1 Shell + 2 Remote Modules).
- Ghi chú loại trừ: React Native for Windows bị loại do bất tương thích phiên bản CLI (`react-native@0.85.0` không hỗ trợ `react-native-windows-init <= 0.75`).

## Setup (versions, machine, dataset)
- OS: Microsoft Windows 11 Home Single Language (Build 10.0.26300).
- Desktop build config: Release x64, Unpackaged (`WindowsPackageType=None`), 5 runs/app.
- Web MFE: Vite + `@originjs/vite-plugin-federation`, 3 preview servers (`shell:5000`, `remote-library:5001`, `remote-reader:5002`).
- Tooling: `poc/team-b-cross-platform/tests/b01/measure-desktop.ps1`, Lighthouse CLI.

## Reproduction commands
- Desktop benchmark:
  - `.\poc\team-b-cross-platform\tests\b01\measure-desktop.ps1 -ExePath <WinUI3Poc.exe> -AppName "WinUI3"`
  - `.\poc\team-b-cross-platform\tests\b01\measure-desktop.ps1 -ExePath <MauiPoc.exe> -AppName "DotNetMAUI"`
- Web MFE LCP:
  - `npx lighthouse http://localhost:5000 --preset=desktop --output=json --output-path=poc/team-b-cross-platform/experiments/B01/evidence/b01_lcp_desktop.json --chrome-flags="--headless"`
  - `npx lighthouse http://localhost:5000 --form-factor=mobile --output=json --output-path=poc/team-b-cross-platform/experiments/B01/evidence/b01_lcp_mobile.json --chrome-flags="--headless"`

## Test cases and acceptance thresholds
- TC01 (Desktop): Build & chạy thành công bản Release; đo Cold Start (5 lần), WorkingSet RAM, Private Memory, Folder Size.
- TC02 (Web MFE): 1 Shell + 2 Remote Modules; tắt 1 remote module không làm sập Shell (`ErrorBoundary`).
- TC03 (Web SLO-06 & UX): Web LCP p75 ≤ 2500ms; Responsive 3 viewport; i18n Việt/Anh.

## Actual results
- **WinUI 3 (n=5):** Startup p50 = `145.00 ms` | p95 = `177.00 ms` | WorkingSet RAM = `97.83 MB` | PrivateMem = `16.91 MB` | Folder Size = `88.87 MB`.
- **.NET MAUI (n=5):** Startup p50 = `284.00 ms` | p95 = `499.00 ms` | WorkingSet RAM = `172.63 MB` | PrivateMem = `116.91 MB` | Folder Size = `167.28 MB`.
- **Web MFE LCP (SLO-06 ≤ 2500ms):**
  - Desktop = **`209 ms`** (**PASS**).
  - Mobile = **`2813 ms`** (**FAIL** — vượt ngưỡng **313 ms** do PoC chưa minify và tải đồng thời 2 remote tại trang đầu).

## Raw evidence links
- `evidence/b01_desktop_metrics.csv`
- `evidence/b01_lcp_desktop.json`
- `evidence/b01_lcp_mobile.json`
- `evidence/ADR-B01-framework.md`
- `evidence/b01_mfe_responsive_i18n.png` *(chụp bổ sung nếu chưa có)*
- `evidence/b01_mfe_fault_isolation.png` *(chụp bổ sung nếu chưa có)*

## Limitations / blockers
- **Mobile LCP (SLO-06):** Kết quả Mobile (`2813 ms`) vượt ngưỡng `2500 ms` trên cấu hình PoC cục bộ (`minify: false`). Khắc phục ở giai đoạn production bằng cách bật `minify`, nén gzip/brotli, và chỉ tải `remote-reader` khi người dùng mở tài liệu.
- **Windows 10 1809:** Chưa có máy thật chạy Windows 10 1809 để kiểm chứng trực tiếp; mới xác thực trên Windows 11 Build 10.0.26300.
- **iOS build/signing (R02):** Nhóm thiếu máy macOS / Apple Developer Account; ghi nhận platform blocker cho Mobile ở B07.

## Decision and estimated effort/cost
- Decision: Chọn **WinUI 3** cho Desktop Windows và **Vite Module Federation** cho Web MFE (xem chi tiết tại `evidence/ADR-B01-framework.md`).
- Effort / Cost: 0 VND bản quyền công cụ (mã nguồn mở / Visual Studio Community & .NET SDK miễn phí).