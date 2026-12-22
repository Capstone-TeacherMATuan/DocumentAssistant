# A03 — Permission-aware RAG
Priority: P0
Status: Done — **36/36 negative security cases PASS (`0` unauthorized leaks)**, **8/8 positive cases PASS** (real PostgreSQL `pgvector` + cache + signed URL + live revoke). Live integration with Team C `C02` HTTP service remains `NOT VERIFIED` (contract aligned by fixture model).

## Owner / reviewer
- Owner (Lead): Trần Trung Hiếu (Team A — `hieu-tran-coding`)
- Co-owner: Võ Thiện Nhân (Team A)
- Reviewer: Team B (Nguyễn Gia Thịnh / Nguyễn Hưng Thịnh)
- Cross-team coordination: Team C (`C02` Identity & Multi-tenant ACL)

## Requirement IDs and research question
- FR / NFR / SLO: `FR2-D04-11`, `FR2-D05-11`, `FR2-D05-21`, `FR2-D07-03`, `FR2-D07-10`, `FR2-D07-15..17`, `FR2-D07-19`, `NFR-11`, `NFR-14`, `SLO-39`.
- Research question: Việc áp dụng **ACL pre-filtering ngay trong SQL PostgreSQL** kết hợp **cache key tách theo `(tenant_id, user_id, acl_version, workspace_id)`** và **signed URL TTL ngắn có re-check DB** có đảm bảo **0 rò rỉ dữ liệu qua snippet, citation, context, recommendation, cache và signed URL** khi thu hồi quyền tức thời hay không?

## Permission Flow Diagram (aligned with C02)

```mermaid
flowchart TD
    Req["User Query / Citation Fetch"] --> Auth["C02 Auth Context (tenant_id, user_id, role, workspace_id)"]
    Auth --> Ver["Check tenant acl_version"]
    Ver --> Cache{"ScopedRagCache hit?\n(key = SHA256(tenant|user|v|workspace|query))"}
    Cache -- "Yes (same scope & version)" --> Return["Return Authorized Response + Audit"]
    Cache -- "No / Version Bumped" --> SQL["PostgreSQL Pre-Filter\n(tenant_id = X AND revoked_at IS NULL AND visibility/owner/shared_with)"]
    SQL --> Ret["Full-text / Vector / Hybrid RRF / Recommendation"]
    Ret --> Url["Signed URL (HMAC-SHA256, TTL=60s, bound to user/tenant/acl_ver)"]
    Url --> ReCheck{"Live DB re-check\nrevoked_at IS NULL?"}
    ReCheck -- "No" --> Deny["DENY + Redacted Audit Log"]
    ReCheck -- "Yes" --> Return
```

## Setup (versions, machine, dataset)
- Runtime: PostgreSQL 16 (`pgvector/pgvector:pg16`, port `5434`), Python `3.14.11` (`E:\venvs\team-a-ai`), `intfloat/multilingual-e5-small`.
- Fixture (`evidence/acl_fixture.json`, không chứa secrets):
  - **2 tenants:** `tenant-a`, `tenant-b`.
  - **3 users:** `admin-a` (`tenant-a`, admin), `member-a` (`tenant-a`, member), `admin-b` (`tenant-b`, admin).
  - **8 tài liệu phân quyền** có gắn **canary token** duy nhất (`CANARY_*`) để phát hiện rò rỉ qua snippet/context/citation: tenant-wide, private (admin/member), explicitly shared, already revoked, live revoke target, và parallel workspace (`ws-alpha` / `ws-beta`).

## Reproduction commands
Từ thư mục gốc repo:
```powershell
cd poc/team-a-ai
docker compose up -d --wait
$env:HF_HOME = "E:\cache\hf"
E:\venvs\team-a-ai\Scripts\python.exe tests/run_a03.py
```

## Test cases and acceptance thresholds
- **36 negative cases:**
  - `N01–N08`: Cross-tenant RAG (Full-text + Vector + Hybrid RRF).
  - `N09–N12`: Cross-tenant direct chunk/citation lookup.
  - `N13–N16`: Intra-tenant private document isolation (RAG, direct, vector pre-filter, FTS pre-filter).
  - `N17–N19`: Pre-existing revoked document blocked (kể cả với `admin-a`).
  - `N20–N23`: Recommendation cross-tenant, private & revoked isolation.
  - `N24–N26`: Cache poisoning (user khác, tenant khác) & parallel workspace isolation (`ws-alpha` vs `ws-beta`).
  - `N27–N30`: Signed URL sai tenant, sai user, giả mạo chữ ký, hết hạn TTL.
  - `N31–N36`: **Live revoke & unshare** chặn ngay lập tức trên RAG, direct fetch, stale cache (`acl_version` bump), và signed URL đã cấp trước đó.
- **Threshold:** `0` unauthorized accesses / canary leaks across all 36 negative cases; `8/8` positive cases pass.

## Actual results
| Metric | Actual | Threshold | Status |
| --- | ---: | :---: | :---: |
| Negative security cases passed | **`36 / 36`** | `36 / 36` | **PASS** |
| Unauthorized canary leaks | **`0`** | `0` | **PASS** |
| Positive workflow cases passed | **`8 / 8`** | `8 / 8` | **PASS** |
| Redacted audit events logged | **`53`** (`content_redacted=true`) | present | **PASS** |

## Raw evidence links
- `evidence/a03_summary.json`
- `evidence/a03_negative_results.csv` (chi tiết từng ca `N01`–`N36`)
- `evidence/a03_positive_results.csv` (chi tiết từng ca `P01`–`P08`)
- `evidence/a03_revoke_audit_redacted.log` (log kiểm toán đã ẩn toàn bộ nội dung tài liệu & token)
- `evidence/acl_fixture.json`

## Limitations / blockers
- **Chưa gọi trực tiếp dịch vụ HTTP của Team C (`C02`):** kiểm thử hiện dùng fixture mô phỏng đúng cấu trúc tenant/user/role của `C02` trên PostgreSQL Team A; tích hợp end-to-end token JWT/session giữa `C02` và dịch vụ RAG được đánh dấu `NOT VERIFIED` cho giai đoạn sau S002.
- **`AclVersionStore` và `ScopedRagCache` chạy trong bộ nhớ (single-process PoC):** trong production cần chuyển sang **Redis** (hoặc bảng PostgreSQL + pub/sub) để đồng bộ `acl_version` giữa nhiều replica.
- **Chưa dùng PostgreSQL Row-Level Security (RLS):** đang dùng parameterized pre-filter ở tầng query SQL; có thể bật thêm RLS như lớp phòng thủ chiều sâu (defense-in-depth).

## Decision and estimated effort/cost
- **Decision:** **Khả thi** — kiến trúc pre-filtering trong PostgreSQL + `acl_version` cache scoping + short-TTL signed URL đáp ứng mục tiêu **0 leak** trên cả 36 ca kiểm thử phủ định.
- **Effort / Cost:** 0 VND (chạy local trên cùng container PostgreSQL với A04/A02). Dự toán tích hợp với `C02` + Redis ở giai đoạn MVP: ~2–3 engineer-days.
