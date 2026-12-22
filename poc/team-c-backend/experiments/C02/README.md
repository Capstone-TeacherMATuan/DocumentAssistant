# C02 — Identity and Multi-tenant ACL

Priority: P0. Owner: Phuc Hau. Reviewer: Công Lê Thành / Team A. Deadline: 23 December 2026, 22:00 Asia/Saigon.

Status: C02 local verification PASS; C01 compatibility regression PASS. Real Google and production/FR/NFR/SLO compliance NOT VERIFIED.

## Objective and assumptions

Local registration/login/logout/session revocation, account lock/unlock, tenant memberships/RBAC, document/job/result isolation, invitations, explicit OIDC linking and provisional debt denials. At the implementation baseline, the shared requirement register had no definitions and A03/B04/C03 were unstarted templates; compatibility with their evolving contracts remains unverified. No official contract was invented. See [ACL matrix](../../docs/C02-ACL-MATRIX.md), [flow diagrams/ERD](../../docs/C02-ARCHITECTURE.md), [API reference](../../docs/C02-API.md), [provider notes](../../docs/C02-PROVIDER-NOTES.md) and [technical report](../../docs/C02-REPORT.md).

## Implementation boundary

Shared C02 modules: src/c02/. Additive migration: migrations/003_c02_identity.sql. Existing C01 migrations, Worker, outbox/retry/parking and public default profile remain unchanged. C02 profile replaces the published Gateway command and uses server-side transactional job ownership plus tenant-namespaced idempotency keys. It does not expose anonymous C01 job/result endpoints. Internal C01 Document HTTP is not host-published in the profile.

Fixtures start with exactly Tenant A (Admin A, Member A) and Tenant B (Admin B). Invitation tests create extra synthetic accounts, never extra tenants. A user may hold memberships in both tenants. No fixture password is committed; the harness generates it per run and stores salted scrypt hashes only. Session and invitation secrets are random and stored by digest.


## Pre-PR verification — 22 December 2026

Fresh publication run passed: 3 C02 units, 66 integration groups, 72 distinct negative cases with zero unauthorized successes and 12 positive groups. [New C02 summary](evidence/20261222-c02-pr-115449/summary.json) and [negative records](evidence/20261222-c02-pr-115449/negative-results.json). Fresh C01 compatibility also passed 8 units, 19 integrations and all 14 independent probes: [new raw summary](../C01/evidence/target-20261222-c02-pr-115449-c01/summary.json). All 37 protected runtime/test/config hashes still match the completed run. Both new projects are stopped and baseline volumes retained.

Publication uses user-approved head poc-team-c-c02 targeting poc because the shared remote poc-team-c contains unmerged C03/C04 work. That work is neither overwritten nor included in this C02 PR. [Review provenance](evidence/pr-review.json). Earlier implementation and validation evidence below remains unchanged.

## Actual C02 test results

Final run: [20261222-c02-lockscope-110037](evidence/20261222-c02-lockscope-110037/summary.json). Earlier run: [20261222-c02-084101](evidence/20261222-c02-084101/summary.json), preserved before raising the scrypt work factor.

| Verification | Result |
|---|---|
| Dependency installation and TypeScript build | PASS |
| C02 units | 3 passed, 0 failed |
| C02 integration runner | 66 groups passed, 0 failed |
| Distinct negative security checks | 72 executed |
| Unauthorized successes | 0 |
| Positive workflow groups | 12 passed |
| Swagger/OpenAPI | PASS |
| Required audit | 131 rows, including 81 denials; all required actions present |
| Compose validation, image build and startup | PASS |
| Service health | Gateway, Document, Worker, PostgreSQL, RabbitMQ and controlled IdP healthy |
| Cleanup | Only this run stopped; volumes retained |
| Real Google provider | NOT VERIFIED; controlled provider only |

Negative checks cover missing/invalid/expired/revoked sessions, locked accounts, cross-tenant resources/jobs/results, admin/owner denial, tenant/role injection, viewer writes, immediate membership revocation, final-admin guard, expired/revoked/reused/wrong-account/concurrent invitations, debt restrictions, idempotency conflicts, closed unscoped C01 routes, OIDC state/cookie/nonce/signature/issuer/audience/expiry/PKCE response validation, account switching, revoked linking sessions, unsafe email auto-linking, duplicate external identity and callback replay. Positive groups prove valid access/ownership, independent cross-tenant idempotency keys, unlock with fresh login, registration, viewer reads, reinvitation, concurrent one-success acceptance, debt read allowance, explicit OIDC link/login, multiple memberships and Swagger/audit.

The 66 runner groups intentionally contain 72 individually recorded negative checks plus 12 positive workflow groups; they are not interchangeable counts. [Negative records](evidence/20261222-c02-lockscope-110037/negative-results.json), [integration runner](evidence/20261222-c02-lockscope-110037/integration.json), [units](evidence/20261222-c02-lockscope-110037/unit.json), [audit evidence](evidence/20261222-c02-lockscope-110037/audit-events.json), [commands](evidence/20261222-c02-lockscope-110037/commands.json), [health](evidence/20261222-c02-lockscope-110037/containers.json).

## Reproduction

From repository root:

~~~powershell
cd poc/team-c-backend
node experiments/C02/verification/run.mjs
~~~

The default ID in the script points to the recorded run and must not be reused. Set a fresh ID for another run:

~~~powershell
$env:C02_RUN_ID = '20261222-c02-review-02'
node experiments/C02/verification/run.mjs
~~~

Requires Node.js 24 and Docker Engine/Compose; initial packages/images need network access. The harness refuses existing run directories, matching volumes/projects and occupied loopback ports. Ports: 48080 Gateway, 48081 test IdP, 48432 PostgreSQL, 48772 AMQP, 48672 management. Do not stop unrelated services to free ports. All commands/exit statuses and safe console output are captured. The runner seeds a new identity database, executes units/all negative/positive groups, saves audit/health records and stops only its project in finally. It never deletes a volume.

For local C02 without a simulated provider:

~~~powershell
npm ci
npm run build
docker compose -p documentassistant-c02-local -f compose.yaml -f experiments/C02/compose.c02.yaml config --quiet
docker compose -p documentassistant-c02-local -f compose.yaml -f experiments/C02/compose.c02.yaml up -d --build --wait
~~~

OIDC remains unavailable until real Google client configuration is supplied; env.example has blank placeholders only. Only the verification runner adds compose.oidc-test.yaml. Never enable that mock override in shared/deployed software. Session tokens should be kept in memory or a suitable secure client store and sent only through Authorization; use TLS outside local tests. Stop the matching local project with the same -p/-f options and stop, without volume deletion.

C01 compatibility: node experiments/C02/verification/c01-regression.mjs runs the unchanged C01 sequence with a fresh C01_RUN_ID. Set another fresh ID for another run. Run the two verification entry points sequentially to avoid overlapping npm ci on the same workspace. Measured C01 rerun: 8 units, 19 integrations and all 14 independent probes passed, with zero failures; [raw summary](../C01/evidence/target-20261222-c02-regression-104837/summary.json) and [compatibility record](evidence/c01-regression-summary.json).

## Evidence provenance and status terms

[Evidence manifest](evidence/manifest.md) records purpose/origin/status/checksums. Source/example identities are synthetic; credentials/token values and private keys are excluded. The first run and final stronger-hash run remain separate. Preflight blockers (Docker stopped, shell environment assignment rejected by safe evidence guard) are retained explicitly; neither produced overwritten artifacts or a fabricated test PASS.

PASS means an executed check met its local assertion. FAIL retains any failed runtime/test assertion. BLOCKED means an external preflight prevented execution until resolved. NOT VERIFIED covers unexecuted Google/product/security/compliance guarantees. No C02 integration assertion has been silently converted into success.

## Limitations, effort and cost

No verified A03/B04/C03 integration, real Google consent/redirect verification, production SLO/security claim, MFA, verified-mail onboarding, password reset, mail delivery, refresh rotation, PostgreSQL RLS, cloud object storage or per-document sharing. Tenant-wide reads and owner/admin mutations are the provisional ACL. Local account emails are controlled fixtures; production must verify mailbox ownership. Live revocation applies after committed authorization changes; admitted in-flight transactions may finish. Account lock has deliberately limited tenant-admin scope. Basic cooldown is not a complete rate-limiting system; no external immutable audit sink. See report for remaining risks.

Feasible within the executed local scenario set. Planning estimate (not measured historical effort): 4–6 engineer-days implementation/review plus 2–4 days real-provider/mail/security integration, excluding external contracts. No incremental hosted service charge for local Docker beyond existing hardware/power/licensing. Illustrative assumed VM rate 0.04–0.08 USD/hour × 730 hours = 29.20–58.40 USD/month before storage/backups/network/operations; not a provider quote or validated sizing.

Formal report submission on docs is separate. Implementation commit and PR publication are authorized by the subsequent publication task; the PR must not be merged.
