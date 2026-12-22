> Current update — 22 December 2026: the immediate NACK lock-contention loop is fixed with bounded delayed outbox retries and durable parking. Target-only verification passed 8 units, 19 integrations and 14 independent probes. See [the measured fix report](C01-NACK-FIX-REPORT.md). The text below records the earlier pre-fix integration/consolidation/source results; its unresolved finding is historical. Production/SLO and external-contract acceptance remain unverified.

> Consolidation update: **ISSUE FOUND — unresolved lock-contention NACK/requeue can repeat without consuming processing attempts.** Passing local suites do not establish full reliability compliance. See [current C01 evidence and status](../experiments/C01/README.md). Earlier inventory/exclusion notes below describe the initial integration; the final consolidation now preserves the complete source evidence and verification harness.

<!-- Draft for separate docs-branch PR; not a formal submission on this implementation branch. -->

> Provenance: this report describes the standalone source verification. Source branch `poc/c01-backend-reliability` has no commits; `../experiments/C01/evidence/source-manifest.json` identifies copied source bytes. Historical evidence is retained under `../experiments/C01/evidence/source/`. Current target verification is documented in [C01 experiment README](../experiments/C01/README.md). After the user commits the reviewed integration, replace this note with that implementation commit in the separate docs PR. No commit or Trello card URL was available during integration.

# S002-04 / C01 technical PoC report

## 1. Objective and scope

Demonstrate a Document Assistant document-processing reliability layer in an independent greenfield backend. The business operation derives metadata from a small inline text document. OCR, RAG, embeddings, frontend, authentication and the full product are outside scope. The initial directory had no source or contracts; the updated task explicitly authorized greenfield implementation.

## 2. Requirement mapping

| Requested capability | Implementation / acceptance evidence |
|---|---|
| Three logical services and API gateway | Gateway, Document, Worker; TC01/TC08 |
| Async persistent jobs | jobs + transactional outbox + RabbitMQ; TC01 |
| Bounded retries, timeout and DLQ | persisted attempts + due outbox; TC04–TC06 |
| Request/message idempotency | unique key, payload fingerprint, unique result, advisory lock; TC03 |
| Crash before/after result commit | abrupt exit hooks, broker redelivery events; TC02/TC03 |
| External worker termination and restart | SIGKILL test; TC02/TC07 |
| Broker/service/database restart | real container restarts with persistent volumes; TC07 |
| Trace propagation | Gateway header, job/envelope, worker events/logs; TC08 |

FR2-D03-05, FR2-D07-21, FR2-D02-22, NFR-01, NFR-02, NFR-12, NFR-20 and SLO-41 definitions were not supplied. No compliance or SLO attainment is inferred from their identifiers.

## 3. Architecture and technology decisions

Node.js 24 LTS and TypeScript across all apps; Express keeps a three-service demonstration compact. Drizzle is the established ORM, with parameterized SQL for explicit locking and transaction boundaries. PostgreSQL 17 stores jobs, results, attempts, outbox and audit events. RabbitMQ 4.2 uses durable quorum queues, persistent messages and publisher confirms. Docker Compose manages local infrastructure and restart policies. Vitest runs unit and genuine failure integration tests. Swagger UI serves the source-controlled OpenAPI definition.

[Architecture and sequence diagrams](ARCHITECTURE.md) describe the boundaries. PostgreSQL outbox scheduling avoids a database/broker distributed transaction and avoids dependence on TTL dead-letter forwarding for retry safety. One database is deliberately shared by Document and Worker for atomic result effects; this is a PoC integration tradeoff.

## 4. Service responsibilities

Gateway validates public payloads/identifiers, generates or accepts safe correlation IDs, proxies only supported routes and normalizes infrastructure errors. Document validates authoritative inputs, enforces key reuse rules, commits job/outbox together, exposes persistent status/results and runs the outbox relay. Worker locks each job, reserves attempts, processes text, atomically persists results, schedules retry/DLQ and ACKs only after durable disposition.

## 5. Message flow

POST returns 202 after database commit, independently of RabbitMQ availability. Relay selects one due unpublished outbox row with `FOR UPDATE SKIP LOCKED`; it publishes mandatory/persistent with a confirm deadline, then marks the row sent in that transaction. A crash after confirm but before the database commit can publish duplicates. Worker checks authoritative state and envelope generation under a PostgreSQL session advisory lock. Result status and result row commit together; success is then ACKed. Reads use the persisted state. See the sequence diagram for failure branches.

## 6. Idempotency

The normalized document JSON has a SHA-256 fingerprint for conflict detection (not a security boundary). Unique `jobs.idempotency_key` serializes concurrent submissions; same key/payload returns the same UUID and changed payload returns 409. `results.job_id` is a primary key. The worker holds a per-job advisory lock across the attempt, so overlapping deliveries cannot perform parallel business work. Terminal jobs and stale pending generations are suppressed. Processing is a pure bounded calculation; the only business side effect is the database result transaction. Future remote side effects would require their own idempotency protocol.

## 7. Retry and DLQ

`MAX_ATTEMPTS` is captured per job (default 3, valid 1–10 total starts). Reservation commits before work. Interrupted reservations consume an attempt. Failure transaction stores the reason and either pending state with a delayed retry intent or failed state with a DLQ intent. Delay is exponential from `RETRY_BASE_MS`, capped at 300 seconds. Duplicate old envelopes cannot bypass the due outbox schedule. Queue delivery itself is at least once; no exactly-once delivery claim is made. Exhaustion can become visible before the DLQ envelope is published; the committed outbox guarantees recoverable intent while dependencies recover.

DLQ messages include job ID, original correlation, generation/attempt, reason and exhaustion flag. Invalid/unknown envelopes are confirmed directly into DLQ before ACK; valid business failures use the transactional outbox. The work quorum queue's independent delivery limit is disabled to prevent an unrelated broker limit dropping recoverable jobs. Valid job execution remains bounded by PostgreSQL. Infrastructure reconnects remain unbounded intentionally while dependencies are unavailable.

## 8. Recovery strategy

Before result commit: broker retains unacknowledged message, worker death releases the database lock, replacement detects interrupted reservation and schedules a successor within budget. After result commit before ACK: replacement sees completed state and ACKs without another result. PostgreSQL failure aborts in-flight database operations; no successful ACK precedes the relevant commit. Broker disconnects re-establish consumer/relay channels and queues. Volume-backed broker and database container restarts preserve queued messages, accepted jobs, results and unpublished outbox rows. This does not cover volume deletion or unrecoverable disk loss.

Timeout uses an abortable delay for the deterministic test and bounds the representative operation's waiting work. Production processing is synchronous and limited to 64,000 code units; arbitrary future CPU-intensive work needs a worker-thread/subprocess deadline rather than assuming AbortSignal can preempt JavaScript execution.

## 9. Environment and dataset

Windows host, Docker Desktop Linux engine 29.2.1, Node.js 24.11.0 host tooling. Test stack uses PostgreSQL 17, RabbitMQ 4.2-management and Node 24-bookworm-slim app images (verified default app runtime: v24.24.0). Test data is synthetic inline plain text (`Document Assistant` / `reliable processing`), plus Unicode and validation fixtures. No real credentials or documents are used. Compose exposes only loopback ports; test project is `c01-test` with separate named volumes. Exact installed packages are in package-lock.json.

## 10. Actual test results

Initial verification: TypeScript build passed after correcting a document type annotation. Seven unit tests passed after correcting a fixture's expected Unicode character/byte count. Real-container verification is recorded below after execution; test definitions alone are not evidence of successful recovery.

Final real-container suite: **11 passed, 0 failed**, Vitest 4.1.12, 45.57 seconds. Started **22 December 2026 at 13:02:11 Asia/Saigon** (06:02:11 UTC). TypeScript build passed; unit suite **7 passed, 0 failed**. Dependency audit after patching the test runner: **0 vulnerabilities**. Machine-readable runner results are in `../experiments/C01/evidence/source/vitest-unit.json`, `../experiments/C01/evidence/source/vitest-integration.json` and `../experiments/C01/evidence/source/dependency-audit.json`.

| Verified scenario | Observed outcome |
|---|---|
| TC01/TC08 normal processing and trace | Completed, one attempt, one result; original correlation in API and every database event |
| TC03 eight concurrent submissions | One job UUID; changed content with same key returned 409 |
| TC03 duplicate broker message | `duplicate_suppressed`; still one attempt and one result |
| TC02 crash before commit | Broker `redelivered=true`; completed on attempt two with one result |
| TC02/TC03 crash after commit before ACK | Broker `redelivered=true`; suppressed; one attempt and one result |
| TC04 timeout | Three aborted attempts, failed terminal state, zero results |
| TC05/TC06 repeated failure and DLQ | Exactly three starts; retries obeyed persisted due times; exhausted envelope read from real DLQ |
| TC02/TC07 external SIGKILL | Unacknowledged delivery redelivered; completed on attempt two |
| TC07 RabbitMQ / Document restart and broker replacement | Confirmed queued job survived restart and forced container replacement with named volume; one result |
| TC07 PostgreSQL restart with broker offline | Accepted pending job and unpublished outbox survived; completed after dependencies returned |
| API validation / documentation | Invalid identifier and missing key returned 400, unknown job returned 404, OpenAPI returned 200 |

Default Compose startup and default-mode smoke are verified separately in `../experiments/C01/evidence/source/default-startup.txt`, `../experiments/C01/evidence/source/default-containers.json` and `../experiments/C01/evidence/source/default-smoke.json`; these use fresh default-project volumes with no fault-hook override.

## 11. Recovery evidence and reproduction

See [operations commands](C01-OPERATIONS.md). `../experiments/C01/evidence/source/integration-results.json` records job/attempt state, actual `redelivered` flags, duplicate events, result counts, retry due times, DLQ publish timestamps and an actual DLQ envelope. `../experiments/C01/evidence/source/recovery.log` contains timestamped Compose service output. Important events are `processing_started`, `crash-before-commit`, `crash-after-commit`, `delivery`, `duplicate_suppressed`, `retry_scheduled`, `retry_exhausted` and `outbox_confirmed`. Evidence is generated from live containers and retained for review.

Selected actual database traces (22 December 2026, UTC; add seven hours for Asia/Saigon):

| Job / event | Timestamp | Observed state |
|---|---|---|
| `0202a596-f8da-48f1-9e85-22f334fcd790` crash before commit | 06:02:12.800 | attempt 1 reserved, no result committed |
| same job, broker redelivery | 06:02:13.772 | generation 0, `redelivered=true`; later completed on attempt 2 |
| `8227c369-4dd2-4ef9-8736-f81e5c30233a` crash after commit | 06:02:14.473 | one committed result before ACK |
| same job, broker redelivery | 06:02:15.546 | `redelivered=true` |
| same job, duplicate suppression | 06:02:15.548 | completed state; attempts remained 1, result count remained 1 |
| `7af587f6-4150-4798-a70f-d393d8429b4a` retry exhaustion | 06:02:23.880 | attempt 3; deterministic failure; confirmed DLQ envelope recorded |
| `f515d391-128e-4d4e-9353-bcb0250f1530` after external SIGKILL | 06:02:28.161 | generation 0, `redelivered=true`; later completed on attempt 2 |

Broker replacement job: `6e299799-a34d-4a97-bed9-c76dbd987743`; database/outbox restart job: `4435335d-c1ea-4363-b5ae-163e8c9c543b`. Both ended with one result. Full correlated attempt and outbox records are retained in the evidence JSON.

## 12. Limitations and blockers

No B01/A01/B03 interfaces or detailed requirement/SLO definitions were available. No compatibility, production availability, latency SLO, throughput, multi-node failover or disk-loss recovery claims are made. Queues are single-node quorum queues. Shared database and a single-prefetch worker favor clarity over scale. No authentication, tenants, TLS, quota, retention/cleanup, DLQ replay UI, external object storage or distributed trace exporter. Correlation IDs are propagated, but full W3C traceparent spans are not implemented. Test hooks are opt-in and rejected by default. Abrupt termination uses Compose restart policy; normal shutdown may also redeliver in-flight work. Images use maintained version tags, not immutable digests; lockfile pins Node packages.

## 13. Effort and operating cost

Planning estimate for team adoption: 3–5 engineer-days for implementation/review and 1–2 days for environment-specific integration, rather than a measured historical timesheet. Local Docker has no incremental hosting charge beyond existing hardware, electricity and applicable Docker licensing. Illustrative budget only: a small always-on shared VM at an assumed USD 0.04–0.08/hour is USD 29–58 per 730-hour month, plus storage/backups/network; this is arithmetic from an assumed rate, not a provider quote. A 2-vCPU / 4-GiB starting allocation needs workload validation. Production managed database/broker, HA and operational support require a separate estimate.

## 14. Future integration and recommendations

Adopt the outbox/attempt/result invariants into B01 only after reviewing its database ownership, migration runner, auth/tenant model, request envelope, error codes and observability conventions. Confirm A01/B03 document-reference and processing-status contracts before changing the public API. Keep reliability semantics independent of document processor implementation; external effects need their own idempotency keys. Replace local credentials, add policy/retention and exercise multi-node failures before production. The verified local PoC and retained failure evidence are ready for Team A review within the documented scope; integration and production readiness require those additional checks.

Technical references: [RabbitMQ confirms and acknowledgements](https://www.rabbitmq.com/docs/confirms), [RabbitMQ reliability](https://www.rabbitmq.com/docs/reliability), [Node release schedule](https://nodejs.org/en/about/previous-releases). Publisher confirms and consumer ACKs cover separate boundaries; both are required here.
