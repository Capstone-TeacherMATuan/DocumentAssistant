> Historical source implementation log, retained for provenance. These are source-task actions, not actions repeated during target integration. Target verification is in [C01](../experiments/C01/README.md).

# Implementation and verification log

All project files were created for the authorized greenfield task. No existing source files were overwritten. Repository is initialized on `poc/c01-backend-reliability`; no commits or pushes were made.

| Phase | Files and decisions | Commands / verification |
|---|---|---|
| 1 — Project / infrastructure | package.json and lockfile, tsconfig, Dockerfile, compose.yaml, compose.test.yaml, .env.example, .gitignore, initial SQL migration and migration runner. PostgreSQL, RabbitMQ, Node 24. | `git init`, `git symbolic-ref HEAD refs/heads/poc/c01-backend-reliability`, `npm install`, `docker desktop start`, `docker compose config --quiet`. Git metadata initialization required escalation because `.git` was protected; succeeded. |
| 2 — Services | src/gateway.ts, document.ts, worker.ts, http.ts, config.ts, db.ts, processing.ts. Express and Drizzle chosen for compact, explicit service boundaries. | `npm run build`; corrected document type annotation, then passed. |
| 3 — Queue | src/broker.ts and outbox.ts. Mandatory persistent publishes, confirmation timeout, durable quorum queues, manual ACK and prefetch 1. | `docker compose -p c01-test -f compose.yaml -f compose.test.yaml up -d --build --wait`; all service health checks passed. |
| 4 — Idempotency / retry / DLQ | Database uniqueness, advisory job lock, attempt reservation, generation suppression, delayed retry/DLQ outbox. | Actual broker duplicate test, concurrent HTTP idempotency test, timeout/repeated failure/DLQ tests; captured database and broker evidence. |
| 5 — Recovery / observability | Abrupt crash hooks disabled by default, persistent hook markers, JSON logs, events, reconnect loops, restart policies. Stable RabbitMQ hostname protects node identity on container replacement. | Real worker exits before/after commit, external SIGKILL, broker restart/replacement, Document restart and PostgreSQL restart tests. |
| 6 — Automated tests | tests/unit.test.ts, tests/integration.test.ts, vitest.config.ts. Vitest upgraded from 3 to patched 4.1.12 after audit findings. | `npm test` (7 passed); `npm run test:integration` (11 passed on initial and patched-runner runs). Extended final run additionally covers broker container replacement; authoritative final result is in evidence/vitest-integration.json. `npm audit`: zero vulnerabilities after update. |
| 7 — Default Compose | Same base stack with test hooks disabled; scripts/smoke.mjs checks success, trace and rejected hook. Fresh default project volumes demonstrate initial migration/startup separately from the test override. | Test stack stopped with volumes retained; `docker compose up -d --build --wait`, then `node scripts/smoke.mjs`. Results are recorded in evidence/default-smoke.json. |
| 8 — Documentation / evidence | README, docs/ARCHITECTURE.md, docs/C01-REPORT.md, this log; OpenAPI / Swagger in src/openapi.ts. | Saved Vitest JSON reports, per-job evidence, real service logs, audit, default smoke output and container inventory. |

The first unit run had an incorrect expected character/UTF-8 byte count; the fixture assertion was corrected and all seven tests then passed. First-run infrastructure issues (Docker stopped, uncached dependencies and protected Git metadata) were resolved with authorized setup commands. No missing contract was treated as a greenfield blocker, and no compatibility claim was invented.

Known integration gaps remain the unavailable B01/A01/B03 and FR/NFR/SLO definitions. They are documented in the technical report; real local reliability tests do not establish future integration or production SLO compliance.
