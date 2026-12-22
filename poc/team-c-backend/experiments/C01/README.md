# C01 — Async microservices

Priority: P0

Status: Bounded lock-contention fix verified; full production/FR/NFR/SLO and external integration acceptance pending.

## Current bounded-contention fix — 22 December 2026

The immediate NACK/requeue defect is fixed using a separate contention budget, delayed transactional-outbox intents and PostgreSQL parking. The relay resumes parked work only after probing the existing session advisory lock. Processing attempts are unchanged by conflicts; no valid active job is failed or sent to DLQ because of contention. See [implemented design and migration](../../docs/C01-CONTENTION-DESIGN.md) and [measured fix report](../../docs/C01-NACK-FIX-REPORT.md).

**PASS:** npm ci, build, 8 unit tests, 19 integration tests (11 existing + 8 new), both Compose validations, Docker build/startup and all 14 independent probes. [Final target summary](evidence/target-20261222-nack-fix-075017-run3/summary.json), [commands](evidence/target-20261222-nack-fix-075017-run3/commands.json), [integration runner](evidence/target-20261222-nack-fix-075017-run3/integration.json), [independent probes](evidence/target-20261222-nack-fix-075017-run3/independent-results.json). All five services were healthy; the isolated project is stopped with volumes retained.

Before: broker x-delivery-count=6 with processing attempts=0 and no finite contention policy. After: 4 conflict deliveries (initial + 3 delayed), 0 broker redeliveries, 3 independent contention retries, attempts=0 while parked; the delivery count stayed stable during an extra 2.2 seconds, then unlock led to one attempt and one result. R06's deliberately forced pre-ACK broker replay coalesced without exceeding the retry budget. R05's confirmed relay republish retained the same message ID and produced one result. The original failed evidence remains intact.

Migration 002 is additive; upgrade existing volumes through the migrate service without editing 001 or deleting data. Deploy the updated Document and all Workers together. Defaults: CONTENTION_MAX_RETRIES=3, CONTENTION_RETRY_BASE_MS=1000, CONTENTION_POLL_MS=1000; delays cap at 10000 ms. Parking uses contention_recovery, not another RabbitMQ queue. [Reproduction](verification/README.md) uses a fresh C01_RUN_ID for each run. [Evidence manifest](evidence/manifest.md) separates historical, failed-harness and final passing runs.

The two earlier fix runs are **FAIL (harness)**: service selection counted retained peers, then a service-wide kill stopped both owner and peer. Both were corrected without application changes and all artifacts retained. The initial stopped Docker engine was **BLOCKED**, then resolved by starting Docker Desktop. The old universal pre-fix NACK finding is historical; **NOT VERIFIED** still applies to production guarantees, external contracts and arbitrary infrastructure/lock churn. No full reliability-compliance claim is made.

## Historical final evidence consolidation — before the fix

**ISSUE FOUND — unresolved NACK/requeue defect.** Bounded processing attempts do not bound pre-processing lock-contention redelivery. The Worker sleeps and NACKs/requeues while the advisory lock is held, without incrementing attempts; broker delivery-limit remains disabled. The final source I10 observed delivery count 6 with attempts 0, then one result after unlock. No fix was made in this consolidation.

| Status | Meaning for C01 |
|---|---|
| PASS | A specific executed test/probe assertion passed; it does not establish universal reliability |
| FAIL | Universal bounded-requeue criterion fails under persistent lock contention |
| ISSUE FOUND | NACK lock-contention issue remains open and unchanged |
| BLOCKED | First target consolidation startup hit Windows reserved AMQP port 58772; recorded in target run -01 and retried on different ports |
| NOT VERIFIED | Production/SLO/FR/NFR compliance, unavailable B01/A01/B03 contracts and unexercised failure timings |

The earlier historical independent snapshot below contained only 11 completed probes because it was copied while the source run was still finishing. The complete final source snapshot now contains **14/14 independent PASS records**, plus the separate **FAIL** finding above and the preliminary failed probe assertions. Earlier evidence is preserved, not overwritten.

- [Original C01 report, exact archive](evidence/source-final-20261222/docs/C01-REPORT.md) and [annotated report](../../docs/C01-REPORT.md).
- [Latest re-verification report](../../docs/C01-RE-VERIFICATION-REPORT.md) and [byte-identical source original](evidence/source-final-20261222/docs/C01-RE-VERIFICATION-REPORT.md).
- [Original integration runner](evidence/source-final-20261222/evidence/vitest-integration.json), [per-job records](evidence/source-final-20261222/evidence/integration-results.json), [recovery trace](evidence/source-final-20261222/evidence/recovery.log).
- [Final 14 independent probe records](evidence/source-final-20261222/evidence/reverification-20261222/independent-results.json), [command capture](evidence/source-final-20261222/evidence/reverification-20261222/independent-commands.json), [full logs](evidence/source-final-20261222/evidence/reverification-20261222/independent-recovery.log), [summary with NACK FAIL](evidence/source-final-20261222/evidence/reverification-20261222/summary.json).
- [Complete transfer inventory](../../docs/C01-CONSOLIDATION-INVENTORY.md) and [per-artifact evidence manifest](evidence/manifest.md).
- [Target-only reproduction instructions](verification/README.md): run node experiments/C01/verification/run.mjs from poc/team-c-backend. Historical scripts are retained for provenance; the adapted harness uses only target files, a fresh isolated project and a fresh evidence directory.

Current target consolidation result: **PASS — npm ci, npm run build, 7/7 unit tests, 11/11 integration tests, both Compose config checks, image build, and 14/14 independent probes.** Fresh target run: [target-20261222-consolidation-02 summary](evidence/target-20261222-consolidation-02/summary.json), [commands and exit codes](evidence/target-20261222-consolidation-02/commands.json), [raw independent records](evidence/target-20261222-consolidation-02/independent-results.json), [known NACK issue](evidence/target-20261222-consolidation-02/known-nack-issue.json). Target I10 again observed delivery count 6 with attempts 0, then one result after unlock. All five services were healthy; the new project was stopped with containers/volumes retained. The superseded [run -01 blocker](evidence/target-20261222-consolidation-01/blocker.json) remains preserved. **Universal bounded requeue: FAIL; NACK fix not attempted.** No full reliability-compliance claim is made.

## Owner / reviewer

Owner: Team C. Review rotation: Team A reviews C. Individual owner and Trello card URL were not supplied.

## Objective, scope and requirement IDs

Demonstrate durable asynchronous document jobs, bounded retries, timeout/DLQ handling, idempotent database effects and recovery after process/container failures. The representative operation computes metadata for synthetic inline UTF-8 text; OCR, AI, URL fetching, authentication and product integration are outside this experiment.

Source task identifier: S002-04 / C01. Referenced IDs: FR2-D03-05, FR2-D07-21, FR2-D02-22, NFR-01, NFR-02, NFR-12, NFR-20 and SLO-41. Their definitions are unavailable: the shared requirements.csv contains only a header. These IDs are pending mapping and acceptance, not satisfied claims. TC01–TC08 below are local scenario identifiers, not official requirement definitions.

## Architecture and alternatives

Client → Gateway → Document Service → PostgreSQL job + transactional outbox → RabbitMQ quorum work queue → Worker → atomic PostgreSQL result/status. The Document relay publishes due retry/DLQ intents with persistent mandatory messages and publisher confirms. Worker reserves attempts durably, locks per job, and ACKs after a result or failure disposition commits. Unique request keys and result keys suppress duplicate effects. Delivery remains at least once. See [architecture and sequence diagrams](../../docs/ARCHITECTURE.md).

Node.js 24 + TypeScript + Express provide a small three-service implementation. PostgreSQL 17 with Drizzle makes transaction/locking boundaries explicit. RabbitMQ 4.2 provides durable queues and manual acknowledgement. Docker Compose isolates the local services; Vitest runs acceptance tests. The database outbox was selected over an uncoordinated database write plus broker publish; persisted retry scheduling avoids relying on in-memory timers. Shared database ownership is a PoC tradeoff pending official service contracts.

## Setup (versions, machine, dataset)

Verified on 22 December 2026, Windows host, Node.js 24.11.0, npm 11.8.0, Docker Desktop Linux engine 29.2.1, Vitest 4.1.12. Full engine details: [docker-version.txt](evidence/integrated/docker-version.txt). Package versions are pinned by ../../package-lock.json; images use version tags rather than immutable digests. Synthetic plain text and Unicode fixtures only; no private documents.

All commands run from the repository's poc/team-c-backend directory. Build contexts and migration paths are relative to that directory. Compose creates project-scoped PostgreSQL/RabbitMQ volumes. Ports bind to loopback: Gateway 28080, PostgreSQL 57432, AMQP 57772, RabbitMQ management 17672. They can be overridden with GATEWAY_PORT, POSTGRES_PORT, AMQP_PORT and RABBITMQ_MANAGEMENT_PORT. A copied .env is optional; blank password placeholders select disposable demonstration defaults. Use no real credentials in this workspace.

## Reproduction commands

Requires Node.js 24, Docker Engine and Compose (verified Compose 5.0.2), and network access for uncached images/packages. Do not run default and test projects simultaneously on the same ports. Do not stop any other Docker project to free ports: choose unused ports and corresponding TEST_* URLs instead.

~~~powershell
cd poc/team-c-backend
npm ci --no-audit --no-fund
npm run build
npm test -- --reporter=default --reporter=json --outputFile=experiments/C01/evidence/integrated/unit.json

docker compose config --quiet
docker compose -p documentassistant-c01-test -f compose.yaml -f compose.test.yaml config --quiet
docker compose build
docker compose up -d --wait
node scripts/smoke.mjs
docker compose ps
docker compose stop

docker compose -p documentassistant-c01-test -f compose.yaml -f compose.test.yaml up -d --build --wait
npm run test:integration -- --reporter=json --outputFile=experiments/C01/evidence/integrated/integration.json
docker compose -p documentassistant-c01-test -f compose.yaml -f compose.test.yaml ps
docker compose -p documentassistant-c01-test -f compose.yaml -f compose.test.yaml stop
~~~

The test suite controls only documentassistant-c01-test by default. C01_TEST_PROJECT overrides the test project name; use the same name in every Compose command if overridden. TEST_API_URL, TEST_DATABASE_URL and TEST_AMQP_URL must match any overridden host ports/passwords. Fault hooks are enabled only by compose.test.yaml and rejected by the default environment. Tests intentionally stop, restart, replace or kill containers in their own project. No volume deletion is needed. Evidence files under evidence/integrated are refreshed by reruns; copy them elsewhere first if preserving a particular run.

[Operations and API examples](../../docs/C01-OPERATIONS.md) include Swagger, health/readiness semantics and troubleshooting.

## Test scenarios and actual target results

Existing automated suite rerun from the integrated target: **7/7 unit tests and 11/11 integration tests passed, 0 failures**. Integration run started 22 December 2026 at 14:17:05 Asia/Saigon; Vitest reported 63.92 seconds. These are local correctness/recovery tests, not a throughput, latency or availability benchmark.

| Scenario | Acceptance and observed result |
|---|---|
| TC01/TC08 normal job and trace | Completed on one attempt with one persisted result; original correlation in API/database events |
| TC03 concurrent HTTP requests | Eight identical keyed submissions returned one job; changed payload returned 409 |
| TC03 duplicate broker delivery | Suppressed; one attempt and one result remained |
| TC02 crash before result commit | Broker redelivery observed; recovered on attempt two with one result |
| TC02/TC03 crash after commit before ACK | Redelivery suppressed; one attempt and one result remained |
| TC04 timeout | Three attempts, terminal failure, zero results |
| TC05/TC06 persistent failure and DLQ | Three attempts; persisted retry due times respected; actual exhausted envelope consumed from DLQ |
| TC02/TC07 external SIGKILL | Redelivery observed; completed on attempt two with one result |
| TC07 broker/Document restart and broker replacement | Confirmed queued job survived with named volume; one result |
| TC07 PostgreSQL restart while broker offline | Pending job and unpublished outbox recovered; one result |
| API validation and OpenAPI | Invalid ID/missing key 400, missing job 404, OpenAPI 200 |

Separately executed target default-mode smoke verified acceptance, completed metadata, correlation and rejection of a fault hook with TEST_HOOK_DISABLED. Both default and test container inventories showed Gateway, Document, Worker, RabbitMQ and PostgreSQL healthy. Migration service completed successfully. The newly created projects were stopped after verification with volumes retained.

## Verification commands and raw outputs

| Command | Actual outcome / evidence |
|---|---|
| npm ci --no-audit --no-fund | Pass; 164 packages installed; [npm-ci.txt](evidence/integrated/npm-ci.txt) |
| npm run build | Pass; strict TypeScript compilation includes services and tests; [typecheck-build.txt](evidence/integrated/typecheck-build.txt) |
| npm test | 7 passed; [unit.json](evidence/integrated/unit.json), [console](evidence/integrated/unit-console.txt) |
| Both docker compose config --quiet commands | Exit 0; [base](evidence/integrated/compose-config.txt), [test](evidence/integrated/compose-test-config.txt) (empty output means success) |
| docker compose build | Pass; [docker-build.txt](evidence/integrated/docker-build.txt) |
| Default Compose up --wait and smoke | Pass; [startup](evidence/integrated/default-startup.txt), [smoke](evidence/integrated/default-smoke.json), [health](evidence/integrated/default-containers.json) |
| Test Compose up --build --wait | Pass; [test-startup.txt](evidence/integrated/test-startup.txt) |
| npm run test:integration | 11 passed; [runner JSON](evidence/integrated/integration.json), [console](evidence/integrated/integration-console.txt) |
| Per-job failure/recovery evidence | [integration-results.json](evidence/integrated/integration-results.json), [timestamped service logs](evidence/integrated/recovery.log) |
| Post-recovery service health | All five healthy; [test-containers.json](evidence/integrated/test-containers.json) |

Initial npm installation was blocked by sandbox subprocess permissions (spawn EPERM); retry with approved elevated execution succeeded. Docker named-pipe access similarly required elevation. Git fetch initially failed on the sandbox proxy, then succeeded with elevation. No required verification remains unrun. A fresh npm audit was not part of this run; the retained zero-vulnerability audit is historical source evidence only.

## Evidence provenance and independently verified results

- **Current target verification:** evidence/integrated contains this integration's executed commands, default smoke and rerun of the existing automated suite. The suite is preserved from the source with configuration/evidence-path adaptations, not an independent reimplementation of its assertions.
- **Historical source automated results:** evidence/source contains the original 7-unit/11-integration runner reports, per-job results, logs and default smoke. They are not counted as new target measurements.
- **Historical independent verification:** evidence/source/reverification-20261222 retains the prior independent probe result snapshot (11 PASS records at copy time) and existing-suite rerun evidence. These probes were not rerun against this target, and their output does not establish additional target acceptance.
- [Source manifest](evidence/source-manifest.json) records original file hashes and copy destinations. Machine-local source/target roots in retained outputs are replaced with SOURCE_ROOT/TARGET_ROOT markers for portability; result values and timestamps are preserved. Docker Compose JSON-lines container inventories are normalized to JSON arrays. Historical machine-specific command inventories and probe harness scripts were excluded; original files remain in the untouched source repository.

The source branch poc/c01-backend-reliability has no commits. Target poc-team-c tracks origin/poc-team-c and was checked out at 7f2db44, equal to origin/poc at fetch time. There is no implementation commit to cite because commits/pushes were prohibited. The manifest records source provenance until the user reviews and commits. [Technical report draft](../../docs/C01-REPORT.md) must be submitted separately on docs with the eventual implementation commit and Trello link; its source results are explicitly historical.

## Limitations and blockers

B01 framework, A01 ingestion/OCR and B03 sync directories contain only unstarted templates, with no official interfaces. Compatibility remains pending their request/message schemas, auth/tenant model, DB ownership, migrations, document references and processing-status contracts. No unavailable contract is imported or mocked as official.

FR/NFR/SLO definitions and product-level acceptance remain pending. This is a single-node local PoC with one database, single-node quorum queues, prefetch one, no auth/tenants/TLS/retention/quotas, no production HA or disk-loss test. The timeout hook demonstrates cancellable waiting; future CPU-heavy processing needs worker-thread/subprocess deadlines. Correlation propagation is implemented; distributed trace spans are not. Remote business effects need their own idempotency. Repeated test runs retain data; DLQ scans inspect up to 100 entries, so very large accumulated DLQs may require a fresh isolated project rather than deleting volumes. Reports and final commit references remain pending user-controlled Git submission.

## Feasibility decision and effort/cost

Feasible for the demonstrated local async metadata-processing and process/container recovery scope. Production readiness, external compatibility and requirement compliance are pending; do not infer them from passing local tests.

Planning estimate inherited from the source report: 3–5 engineer-days implementation/review plus 1–2 days for contract/environment integration (4–7 total, not measured historical effort). Local execution has no additional hosting fee beyond existing hardware, electricity and applicable licensing. Illustrative assumed VM rate USD 0.04–0.08/hour × 730 hours gives USD 29.20–58.40/month, excluding storage, backups, networking, managed services and operational labor; this is not a provider quote. Capacity and production cost need workload measurements.
