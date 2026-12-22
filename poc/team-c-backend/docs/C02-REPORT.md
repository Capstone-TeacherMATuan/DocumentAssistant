# C02 — Identity and Multi-tenant ACL feasibility report

Owner: Phuc Hau. Reviewer: Công Lê Thành / Team A. Priority P0. Deadline: 23 December 2026, 22:00 Asia/Saigon. This repository report is a review draft; formal submission on docs remains separate.

## Objective and requirements

Demonstrate local identity, live-session tenant authorization, invitations/revocation/lock, secure explicit OIDC linking and provisional subscription-debt denials using real PostgreSQL and Docker. No official numeric FR/NFR/SLO definitions were available; the shared requirements register has only a header. A03, B04 and C03 directories were unstarted templates, so permission-aware RAG, offline conflict and billing compatibility are NOT VERIFIED. The ACL and debt rules are documented assumptions, not invented official contracts.

## Architecture and implementation

C02 replaces the published Gateway only in an isolated Compose override. It reuses C01's job schema, transactional outbox, RabbitMQ and Worker without changing C01 processing/ACK/retry/parking logic. C02 registers users, issues one-hour opaque Bearer sessions, stores only token digests, and supports logout/session revocation. Passwords use salted scrypt (N=131072,r=8,p=1), timing-safe comparison and generic failure responses. Five failed login attempts impose a five-minute login cooldown. Explicit lock revokes every local session; unlock requires a new login.

Tenant operations are authorized against live membership/role and resource ownership, inside a transaction serialized by the tenant row. Responses follow COMMIT. Admins manage tenant members, invitations and permissions with a final-admin guard. Members create/manage their own documents; all active roles read tenant documents/jobs/results; viewers cannot write. Global locking is limited to a tenant's sole-active-membership non-admin account, preventing a tenant administrator from locking another tenant's administrator or multi-tenant identity.

Invitation secrets are random, hashed, expiring and single-use, bound to normalized account email. Acceptance atomically consumes the invitation and creates/reactivates membership. Concurrent acceptance produces one membership and one success. Revocation affects existing sessions at the membership check. Outstanding invitations for a revoked member are revoked too.

C02 submission writes the C01 job, tenant ownership map, initial outbox and acceptance event atomically. Idempotency keys are server-namespaced by validated tenant UUID. Reads require the tenant mapping; unscoped anonymous C01 routes return 404 in the C02 profile. The separate default C01 profile remains intentionally compatible and anonymous for its local reliability PoC.

Additive migration 003 creates users, tenants, memberships, sessions, invitations, external identities, OIDC transactions, document/job mappings and audit events. Original migrations 001/002 remain unchanged. Seed starts with exactly two tenants and three primary users; tests create extra synthetic invitation accounts without adding tenants.

See [ACL matrix](C02-ACL-MATRIX.md), [flow diagrams and ERD](C02-ARCHITECTURE.md), [API reference](C02-API.md), [provider notes](C02-PROVIDER-NOTES.md).

## Provider feasibility

Google is selected as representative real provider. openid-client implements code flow with PKCE S256, browser-bound state, nonce and explicit RS256 signature checks from discovered JWKS, plus issuer/audience/expiry validation. Linking is started by a local authenticated session and bound to that session at callback. A unique issuer/subject constraint prevents duplicate identity links. A matching email never automatically links or creates a local identity.

Actual verification used a controlled local provider built with jose-generated ephemeral RS256 keys. Invalid state, cookie binding, expired transaction, nonce, audience, issuer, signature, token expiry, token-endpoint/PKCE denial, callback replay, account switch, revoked session, locked external user and duplicate identities were rejected. Real Google client registration, consent, redirect and credentials are NOT VERIFIED. Google references and configuration instructions are linked in provider notes.

## Provisional debt policy

C03 exposes no usable contract. A simulated tenant debt flag denies processing/document mutation, invitations/acceptance and role changes with 402. Reads and revocation/lock/audit remain available for security cleanup. Tests set the flag through isolated fixture SQL; no payment or C03 implementation was added.

## Actual C02 results

Final run: ../experiments/C02/evidence/20261222-c02-lockscope-110037. All results below are executed evidence, not planned cases.

| Check | Actual outcome |
|---|---|
| npm ci --no-audit --no-fund | PASS |
| TypeScript build | PASS |
| C02 unit tests | 3 passed, 0 failed |
| C02 integration runner | 66 groups passed, 0 failed |
| Distinct negative security checks | 72 executed |
| Unauthorized successes | 0 |
| Positive groups | 12 passed |
| Base and C02 Compose validation | PASS |
| Docker image build/startup | PASS |
| Swagger UI and OpenAPI smoke | PASS |
| Required audit types | Present; 131 audit rows, 81 denial rows |
| Starting fixtures | Exactly 2 tenants, 3 primary users |
| C02 services | Gateway, Document, Worker, PostgreSQL, RabbitMQ and controlled IdP healthy |
| Cleanup | New C02 project stopped; all volumes retained |

The first C02 run (20261222-c02-084101) also passed 71 negatives/66 integration groups with zero unauthorized successes. Its evidence is preserved separately. Security review then raised scrypt's work factor; the final run used a fresh database and runtime-generated passwords. A stopped Docker engine and an environment-assignment preflight issue were recorded as BLOCKED, resolved without overwriting data. No runtime test failures were hidden.

The distinction between 66 test groups and 72 negative checks is intentional: some groups execute several related denials, and 12 positive workflow groups are explicitly recorded. Every negative case has a unique identifier, expected/actual status and unauthorized-success flag in negative-results.json. Concurrency checks verify exactly one successful acceptance and one denied replay.

## C01 regression

Fresh C01 regression PASS: 8 unit tests, 19 integration tests and all 14 independent probes, zero failures. Raw output: [C01 compatibility evidence](../experiments/C01/evidence/target-20261222-c02-regression-104837/summary.json), with [C02 bridge summary](../experiments/C02/evidence/c01-regression-summary.json). C01 historical evidence is never an output target. C01 processing runtime and previously applied migrations remain unchanged; the setup harness now enumerates nested modules for source checksum capture.

## Environment, commands and data

Windows host; Node.js 24.11.0; Docker Engine 29.2.1; Docker Compose version recorded per run; PostgreSQL 17 and RabbitMQ 4.2 base images. Exact dependencies in package-lock.json, exact commands/exit statuses in commands.json, runner reports and raw audit/fixture/health output in the experiment evidence directory. Fixtures use synthetic example.test accounts and inline text only. Password/session/invitation/provider tokens are generated at runtime and excluded from evidence. No real user document or real provider credential was used.

Reproduction: node experiments/C02/verification/run.mjs from poc/team-c-backend. Set a fresh C02_RUN_ID for a rerun; the harness refuses existing output/projects/volumes and binds only loopback ports 48080/48081/48432/48772/48672. It installs dependencies, compiles, validates, builds, seeds, runs all tests, captures safe logs/audits and stops only its project. Run C02 and C01 verification sequentially because both use host dependency installation. C01 regression entry point: node experiments/C02/verification/c01-regression.mjs with a fresh C01_RUN_ID if rerunning.

## Limitations and risk

- Local PoC, not production security/compliance. No TLS termination, MFA/passkeys, password reset, verified-email onboarding, mail invitation delivery, per-IP rate limiting, session refresh rotation, secret manager, retention policy or external tamper-resistant audit sink. Accounts and email ownership are controlled test fixtures; production must verify mailbox ownership before treating registration email as identity.
- Application-level tenant constraints and RBAC are implemented, not PostgreSQL RLS. A database credential with direct access bypasses app ACL; diagnostic database/broker ports are local only. Default anonymous C01 profile is not a secure product deployment. Shared database and serialized tenant transactions prioritize proof/review over measured scale.
- Documents are tenant-readable, with owner/admin mutation; per-document sharing/private ACL and A03 retrieval filtering are not implemented. No cloud object storage, OCR or download is involved. Soft-delete hides C02 access but does not erase C01 results or stop in-flight work.
- Account lock intentionally cannot be applied by a tenant admin to multi-tenant users or administrators. No official platform-admin recovery contract was invented. In-flight transactions admitted before revocation may finish; requests after committed revocation are rechecked.
- OIDC verification is controlled-provider only. Real Google consent, deployment callback registration and refresh-token handling remain pending. Mock-provider subject/claim controls are intentionally unsafe outside isolated tests and must never be deployed.
- Account login cooldown is basic and not a full abuse-prevention system. Resource IDs and full emails can appear in safe domain/audit data; do not use real identities here. Audit durability depends on the same PostgreSQL availability.

## Decision, effort and cost

Feasible for the executed local identity/tenant-invariant scenarios with zero unauthorized successes. External contracts, performance, production controls and formal requirement acceptance remain pending. This is a feasibility conclusion, not a penetration-test certification.

Planning estimate, not a historical timesheet: 4–6 engineer-days for this local implementation/review and 2–4 days for real provider/mail/security integration, excluding product-specific contracts. Local PoC hosting has no additional service charge beyond existing hardware, electricity and licensing. An assumed 0.04–0.08 USD/hour VM rate times 730 hours is 29.20–58.40 USD/month before storage/backups/network, identity-provider quotas and operations; it is arithmetic from an illustrative rate, not a provider quote or validated capacity. Production cost requires a separate workload and availability plan.

## Final review correction

After the stronger-hash run (20261222-c02-final-104837), review found that an inactive membership row must not authorize account locking even if one active membership remains elsewhere. The final 20261222-c02-lockscope-110037 run requires active target membership and verifies N72: an admin of a revoked secondary tenant cannot lock the other-tenant account, which retains access to its original tenant. It passed all 72 negatives, 66 integration groups, 12 positive workflow groups and 3 units. Browser-style explicit linking with only the validated transaction cookie also passed. Earlier passing runs cover a narrower scenario set and are retained separately.

The final raw service log retains transient broker-connection refusals during startup; the existing C01 reconnect loops recovered, readiness passed, and all six services were healthy before stopping. These messages were not removed from evidence or treated as lost jobs.

## Publication verification

The subsequent authorized PR-preparation task reran installation, build, all C02 tests and the full C01 verification sequence. Fresh C02 run 20261222-c02-pr-115449: 3 units, 66 integration groups, 72 negatives, zero unauthorized successes, 12 positive groups. Fresh C01 run target-20261222-c02-pr-115449-c01: 8 units, 19 integrations and 14 independent probes passed. All 37 protected runtime hashes match; both projects were stopped with volumes retained. The user approved a separate poc-team-c-c02 head to preserve and exclude another contributor's remote C03/C04 work. Review metadata and exact evidence paths are in experiments/C02/evidence/pr-review.json.
