> Current update — 22 December 2026: the immediate NACK lock-contention loop is fixed with bounded delayed outbox retries and durable parking. Target-only verification passed 8 units, 19 integrations and 14 independent probes. See [the measured fix report](C01-NACK-FIX-REPORT.md). The text below records the earlier pre-fix integration/consolidation/source results; its unresolved finding is historical. Production/SLO and external-contract acceptance remain unverified.

> Historical source re-verification, captured in full after the initial integration. It records 14 independent probe passes and an unresolved FAIL for universal bounded requeue. The byte-identical original and scripts are archived in [source snapshot](../experiments/C01/evidence/source-final-20261222/docs/C01-RE-VERIFICATION-REPORT.md). Current target-only reproduction uses [the consolidated harness](../experiments/C01/verification/README.md); do not run the historical commands below unchanged.

# C01 Backend Reliability Re-verification Report

## 1. Executive summary

**Assessment: PASS for the executed local crash/restart, business retry, DLQ and idempotent-result scenarios; FAIL for a universal bounded-requeue guarantee. The implementation should not receive an unconditional reliability sign-off.**

This was a new verification run against the current uncommitted branch `poc/c01-backend-reliability`, independent of the previous report's evidence. Repeated checks: TypeScript build **PASS**, **7/7 unit tests PASS**, **11/11 existing integration assertions PASS** in an isolated copy of the harness, and **14/14 independent container/database/broker probes PASS**. The 14 probe results describe their specific executed behavior, not universal coverage.

An additional finding remains **FAIL**: the worker's lock-contention branch can NACK/requeue indefinitely without consuming the persisted attempt budget. Under a held advisory lock, the broker reported `x-delivery-count=6` while job `attempts=0` and result count was zero. Releasing the lock allowed exactly one successful result. Thus bounded business attempts are verified, but all-cause bounded requeue is not implemented.

Verification baseline: Tuesday, 22 December 2026 at 14:04:04 GMT+7. Independent final run: Tuesday, 22 December 2026 at 14:12:31 GMT+7 through Tuesday, 22 December 2026 at 14:14:24 GMT+7. UTC timestamps are retained verbatim in JSON/log evidence; user-facing dates here use Asia/Saigon.

No application source, original tests, migration, default Compose/configuration, package manifest/lockfile, README or prior technical report changed: SHA-256 comparison of **24 original files PASS**. Existing `c01` and historical `c01-test` container IDs, start times, restart counts and running states were unchanged. No volume was deleted. Only the newly created verification project's containers/network were removed after evidence capture; its two volumes remain.

## 2. Environment and versions

| Item | Actual value |
|---|---|
| Workspace / branch | <HISTORICAL_SOURCE_ROOT> / poc/c01-backend-reliability; no commits |
| Host Node.js | 24.11.0 |
| Docker Engine / Compose | 29.2.1 / v5.0.2 |
| Application container Node.js | v24.24.0 |
| PostgreSQL | 17.12 (Debian 17.12-1.pgdg12+1) |
| RabbitMQ | 4.2.9 |
| Vitest | 4.1.12 (installed existing dependency) |
| Isolated Compose project | `c01-reverify-20261222` |
| Loopback-only verification ports | Gateway 18080; PostgreSQL 56432; AMQP 56772; broker management 16672 |
| Processing policy | 3 maximum total attempts; test backoff base 300 ms; processing timeout 2000 ms |
| Fault hooks | Enabled only by the existing test override in the new project |

The requested `docker-compose.yml` does not exist; the implementation uses `compose.yaml` and `compose.test.yaml`. These actual files were inspected. The normal production/default-style `c01` stack remained running on its original ports throughout.

### Implementation inspection

- Available hooks: `fail` (permanent deterministic exception), `timeout` (abortable delay longer than timeout), `delay` with `delayMs`, `crash-before-commit`, and `crash-after-commit`. There is no fail-once processing hook. Default Document Service rejects test-hook fields.
- `MAX_ATTEMPTS` is captured in each job, default 3 and configured range 1–10. Backoff is `min(RETRY_BASE_MS * 2^(attempt-1), 300000)`. Retry/DLQ intents are database outbox rows with due timestamps; RabbitMQ TTL/retry queues are not used.
- `c01.work` and `c01.dlq` are durable quorum queues. Messages are persistent, mandatory publishes wait for publisher confirms, and consumers use manual ACK and prefetch 1. Work queue `x-delivery-limit=-1` disables the broker's independent limit. DLQ routing for business failure is explicit confirmed publication from the outbox, rather than a broker dead-letter-exchange policy.
- Before-result crash occurs after attempt reservation/computation and before the result transaction. After-result crash occurs after the result/status transaction commits and before ACK. A persisted per-job marker makes each hook fire once.
- Recovery uses broker reconnect loops, database-backed outbox scheduling, a stable RabbitMQ hostname, named volumes and the normal app restart policy. Direct database checks confirmed unique job idempotency keys, unique `results.job_id`, transactional result/status persistence, and per-job advisory locking.
- Baseline commands: `npm run build`, `npm test`, and `npm run test:integration`. Existing tests normally overwrite shared evidence paths and hard-code `c01-test`, so they were not invoked unchanged against an existing project.

## 3. Test scenarios and results

**PASS** = executed and verified successfully. **FAIL** = inspected/executed behavior violates the stated criterion. **BLOCKED** = execution prevented by an external constraint. **NOT VERIFIED** = evidence is insufficient or the scenario was not exercised. No requested local failure test was BLOCKED after isolation setup; untested guarantees are listed in section 8.

### Existing automated tests, repeated safely

The original integration source was preserved. Its temporary copy changed only Compose project/extra port-override arguments and evidence destinations. All scenario/assertion bodies remained identical. Test endpoints were supplied through the supported TEST_* environment variables. This is a re-run of the existing test logic with an isolated harness, not a claim that an unmodified hard-coded command targeted the new project.

Exact commands (workspace-relative paths):

```powershell
node evidence/reverification-20261222/setup.mjs
docker compose -p c01-reverify-20261222 -f compose.yaml -f compose.test.yaml -f evidence/reverification-20261222/compose.override.yaml up -d --build --wait
npm run build
npm test -- --reporter=json --outputFile=evidence/reverification-20261222/unit.json
# Set TEST_API_URL, TEST_DATABASE_URL and TEST_AMQP_URL to the isolated stack.
# Connection credentials are intentionally omitted from this report.
.\node_modules\.bin\vitest.cmd run evidence/reverification-20261222/existing.integration.test.ts --reporter=verbose --reporter=json --outputFile=evidence/reverification-20261222/existing-vitest.json
node evidence/reverification-20261222/independent-probes.mjs
node evidence/reverification-20261222/finalize.mjs
```

The build exited 0. Unit runner reported 7 passed, 0 failed. Integration runner reported 11 passed, 0 failed. Original assertion coverage includes normal processing/tracing, concurrent idempotency/conflict, broker duplicate, both crash points, timeout, permanent failure/DLQ, SIGKILL, broker restart/replacement, PostgreSQL/unpublished-outbox recovery, API validation and OpenAPI.

### Independent container-level probes

These new probes use public HTTP requests, PostgreSQL reads/controlled table or advisory locks, real AMQP messages/inspection, RabbitMQ queue counters, container inspection and actual Docker stop/kill/restart/replacement. They do not import application logic or mock the queue. They are scripted manual/container-level checks, separate from Vitest's original assertions.

| Independent probe | Status | Representative job ID | Final attempts | Result rows |
|---|---|---|---:|---:|
| I01 happy path and persisted result | **PASS** | `6563c5b1-f7cf-4d40-9e6b-18b987bd3e52` | 1 | 1 |
| I02 concurrent HTTP idempotency and duplicate delivery | **PASS** | `80641bbd-142d-4eae-8321-28caab6eadcf` | 1 | 1 |
| I03 transient timeout, successful retry, stale duplicate cannot skip backoff | **PASS** | `25a78811-d369-47e4-b7ab-8eaf97cdaa46` | 2 | 1 |
| I04 permanent failure, bounded attempts, actual persistent DLQ metadata | **PASS** | `66664677-9e5e-4abb-a689-aac9e0bf9e21` | 3 | 0 |
| I05 crash before result commit inspected while worker remains stopped | **PASS** | `bfc6fc15-0c8e-4ab1-820d-1e9e04e0465b` | 2 | 1 |
| I06 crash after commit before ACK inspected while worker remains stopped | **PASS** | `9a9fc8ed-b54f-4ff8-a5ab-929f0010f5f9` | 1 | 1 |
| I07 result insert blocked: broker retains unACKed delivery until commit | **PASS** | `eb10357d-8ab4-4c17-98e1-737d09f9e452` | 1 | 1 |
| I08 external SIGKILL at blocked result insert: no loss or duplicate effect | **PASS** | `8590b855-6491-498a-b09a-f0e67b4fac94` | 2 | 1 |
| I09 retry transaction blocked: failed delivery stays unACKed until durable retry intent | **PASS** | `74bd37b4-2a9b-452e-a6d3-9554a4a36df0` | 3 | 0 |
| I10 NACK lock contention requeues without duplicate work, resumes on lock release | **PASS** | `e1a9f8b1-bc2e-476b-bbd7-a1e7a273829f` | 1 | 1 |
| I11 three confirmed jobs survive broker restart and container replacement | **PASS** | `e4d11511-b163-4689-a15f-668863156e43` | — | — |
| I12 broker offline, unpublished outbox survives database and service restarts | **PASS** | `898a24bf-e806-4bbf-9c70-01fa25f45352` | 1 | 1 |
| I13 malformed envelope reaches DLQ and does not loop in work queue | **PASS** | Aggregate / broker-only | — | — |
| I14 database and queue consistency after all probes | **PASS** | Aggregate / broker-only | — | — |

I11 used three separate jobs; all three IDs are in the independent evidence, not just the representative ID above. I13 operates directly on a malformed broker envelope and has no job row. I14 is a database-wide consistency audit of the new project only.

## 4. Evidence for each test

Authoritative evidence folder: [../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222).

| Artifact | What it establishes |
|---|---|
| [baseline.json](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/baseline.json) | Original file hashes, original container identities and volume inventory |
| [adaptations.json](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/adaptations.json), copied test | Exact isolation changes and original/copied test hashes |
| [build.txt](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/build.txt), [unit.json](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/unit.json), [existing-vitest.json](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/existing-vitest.json) | Fresh build and repeated automated runner outcomes |
| [existing-integration-results.json](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/existing-integration-results.json) | Automated jobs, attempts, results, retry due times and real DLQ envelope |
| [independent-results.json](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/independent-results.json) | Before/after snapshots, actual queue counts, unacknowledged messages, blocked SQL, container exits and inspected envelopes for each independent probe |
| [independent-commands.json](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/independent-commands.json) | Exact Docker/SQL/queue-inspection commands with timestamps, output and exit status; connection data redacted |
| [correlated-log-excerpts.txt](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/correlated-log-excerpts.txt) | Gateway, Document relay and Worker output matched to independent job correlation IDs |
| [independent-recovery.log](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/independent-recovery.log) | Full redacted real-container logs captured before cleanup |
| [environment.json](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/environment.json) | Image IDs, safe runtime policy values, actual versions, mounts and container states |
| [summary.json](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/summary.json), [safety-and-cleanup.json](../experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/safety-and-cleanup.json) | Final outcomes, source preservation and limited cleanup proof |

Job/correlation mapping:

| Probe | Job ID | Original correlation ID |
|---|---|---|
| I01 | `6563c5b1-f7cf-4d40-9e6b-18b987bd3e52` | `reverify-0ece5ed0-5552-4c42-9237-fab53131348a` |
| I02 | `80641bbd-142d-4eae-8321-28caab6eadcf` | `reverify-74be3a7e-f26d-4dd6-b7bc-60b07fee72e7` |
| I03 | `25a78811-d369-47e4-b7ab-8eaf97cdaa46` | `reverify-23b508b5-9162-4c1c-81dc-02daec5bf794` |
| I04 | `66664677-9e5e-4abb-a689-aac9e0bf9e21` | `reverify-75cc20ad-e546-4c89-a2a9-0cd5fd8201f0` |
| I05 | `bfc6fc15-0c8e-4ab1-820d-1e9e04e0465b` | `reverify-16bcf3f7-5a12-4e51-8aea-abf808c8472a` |
| I06 | `9a9fc8ed-b54f-4ff8-a5ab-929f0010f5f9` | `reverify-d54aa1b2-2dc7-414b-be91-8b0cd9df2415` |
| I07 | `eb10357d-8ab4-4c17-98e1-737d09f9e452` | `reverify-04433219-2475-46be-b484-0bbbad298400` |
| I08 | `8590b855-6491-498a-b09a-f0e67b4fac94` | `reverify-962bf2e0-b570-456e-9183-c63bf3c771f1` |
| I09 | `74bd37b4-2a9b-452e-a6d3-9554a4a36df0` | `reverify-5f28129e-98e8-4008-acf7-28931c406740` |
| I10 | `e1a9f8b1-bc2e-476b-bbd7-a1e7a273829f` | `reverify-f6d3a625-45b1-4cfc-96d7-f224a58bb17e` |
| I11 | `e4d11511-b163-4689-a15f-668863156e43` | `reverify-af9faa8a-cfd7-4871-8568-3bef9d4a1cf4` |
| I12 | `898a24bf-e806-4bbf-9c70-01fa25f45352` | `reverify-b243aae5-3242-468d-8076-6186764d9cfa` |

Each per-job snapshot contains actual `jobs`, `attempts`, `results`, `outbox` and `events` rows. HTTP status alone was not used to declare processing or recovery PASS.

Selected actual correlated container-log excerpts (original UTC timestamps retained):

```text
worker-1    | 2026-12-22T07:12:52.969763366Z {"level":30,"time":1797923572969,"service":"worker.js","jobId":"9a9fc8ed-b54f-4ff8-a5ab-929f0010f5f9","correlationId":"reverify-d54aa1b2-2dc7-414b-be91-8b0cd9df2415","attempt":1,"msg":"processing_started"}
worker-1    | 2026-12-22T07:12:52.974819928Z {"level":30,"time":1797923572974,"service":"worker.js","jobId":"9a9fc8ed-b54f-4ff8-a5ab-929f0010f5f9","correlationId":"reverify-d54aa1b2-2dc7-414b-be91-8b0cd9df2415","attempt":1,"msg":"crash-after-commit"}
worker-1    | 2026-12-22T07:12:56.256690253Z {"level":30,"time":1797923576256,"service":"worker.js","jobId":"9a9fc8ed-b54f-4ff8-a5ab-929f0010f5f9","correlationId":"reverify-d54aa1b2-2dc7-414b-be91-8b0cd9df2415","status":"completed","msg":"duplicate_suppressed"}
document-1  | 2026-12-22T07:12:52.964604158Z {"level":30,"time":1797923572964,"service":"document.js","jobId":"9a9fc8ed-b54f-4ff8-a5ab-929f0010f5f9","correlationId":"reverify-d54aa1b2-2dc7-414b-be91-8b0cd9df2415","destination":"c01.work","eventKey":"9a9fc8ed-b54f-4ff8-a5ab-929f0010f5f9:0","msg":"outbox_confirmed"}
```

### Initial probe errors preserved, not hidden

The first independent probe run passed I01–I04, then failed an immediate queue-counter assertion after the worker exited. A later read showed the messages still present. The next probe read the previous worker's exit state before its own job executed, causing a dependent assertion failure. The runner was stopped; initial observations are retained in `first-probe-observations.json` and `first-probe-commands.json`. These were probe synchronization failures, not evidence of verified application message loss. The corrected probe waits for the target job's crash event and settled broker counters, then reads the actual retained envelope with manual acknowledgement disabled. Interrupted jobs were recovered without deletion. Final PASS results refer to the complete corrected run; they do not erase the initial failed assertions.

## 5. Actual retry and DLQ behavior

**PASS — bounded business attempts.** Permanent failure job `66664677-9e5e-4abb-a689-aac9e0bf9e21` ended `failed`, with 3 starts, 3 attempt rows and zero results. Attempts remained unchanged during an additional 2.5-second observation. Both retries started no earlier than their persisted outbox due timestamps. Test policy delays were 300 ms then 600 ms; the default policy remains 1000 ms then 2000 ms.

Actual attempt timing:

```json
[
  {
    "number": 1,
    "startedAt": "2026-12-22T07:12:42.077Z",
    "finishedAt": "2026-12-22T07:12:42.080Z",
    "error": "Deterministic processing failure",
    "availableAt": "2026-12-22T07:12:42.055Z"
  },
  {
    "number": 2,
    "startedAt": "2026-12-22T07:12:42.391Z",
    "finishedAt": "2026-12-22T07:12:42.395Z",
    "error": "Deterministic processing failure",
    "availableAt": "2026-12-22T07:12:42.380Z"
  },
  {
    "number": 3,
    "startedAt": "2026-12-22T07:12:43.007Z",
    "finishedAt": "2026-12-22T07:12:43.010Z",
    "error": "Deterministic processing failure",
    "availableAt": "2026-12-22T07:12:42.995Z"
  }
]
```

**PASS — transient recovery with immutable payload.** There is no fail-once hook. To test an actual temporary processing timeout without changing source or the job, I03 used a one-off worker with timeout 500 ms/backoff 3000 ms against an unchanged delay-1000-ms test document. It aborted on attempt 1. The ordinary verification worker (timeout 2000 ms) then completed attempt 2 with exactly one result. A stale generation-0 message sent while retry was pending was suppressed and did not start processing before the due timestamp. The one-off container was removed after the test. These process-local test settings did not affect default configuration or the existing stack.

**PASS — actual DLQ inspection.** The permanent failure envelope read from `c01.dlq` contained:

```json
{
  "body": {
    "jobId": "66664677-9e5e-4abb-a689-aac9e0bf9e21",
    "reason": "Deterministic processing failure",
    "attempt": 3,
    "exhausted": true,
    "generation": 3,
    "correlationId": "reverify-75cc20ad-e546-4c89-a2a9-0cd5fd8201f0"
  },
  "fields": {
    "deliveryTag": 4,
    "redelivered": false,
    "exchange": "",
    "routingKey": "c01.dlq",
    "messageCount": 0
  },
  "properties": {
    "contentType": "application/json",
    "headers": {},
    "deliveryMode": 2,
    "correlationId": "reverify-75cc20ad-e546-4c89-a2a9-0cd5fd8201f0",
    "messageId": "66664677-9e5e-4abb-a689-aac9e0bf9e21:3"
  }
}
```

The message had AMQP deliveryMode=2 and matching body/property correlation IDs. Inspection used manual ACK=false and closed the inspection connection without ACK; every inspected DLQ message was returned to the queue. No DLQ was purged. Failed HTTP result availability was not mistaken for proof of DLQ arrival; actual broker content and confirmed outbox state were inspected.

## 6. Crash, restart and ACK/NACK findings

| Check | Actual observation | Status |
|---|---|---|
| Before-result crash, I05 | Worker exit 86; job processing/attempt 1; 0 result rows; work ready=1, unacknowledged=0; original confirmed envelope inspected; restart completed attempt 2 with one result | **PASS** |
| After-result/pre-ACK crash, I06 | Worker exit 86; job completed/attempt 1; 1 result rows while work ready=1; restart delivered with redelivered=true and duplicate_suppressed; one result remained | **PASS** |
| Blocked successful result INSERT, I07 | pg_stat_activity showed Lock wait on INSERT INTO results; DB still processing/no result; broker unacknowledged=1. Releasing SHARE lock allowed commit, one result and unacknowledged=0 | **PASS** |
| Actual SIGKILL at blocked INSERT, I08 | Worker exit 137; unacknowledged=1 before kill and ready=1 afterward; restart completed attempt 2, one result | **PASS** |
| Blocked failed-attempt outbox INSERT, I09 | Job remained processing with only initial outbox visible; broker unacknowledged=1 while retry transaction waited on Lock. Release allowed durable retry disposition and eventual bounded exhaustion; no unacknowledged work remained | **PASS** |
| Three queued jobs, I11 | All three initial publishes confirmed; worker stopped; work ready=3; ready stayed 3 after broker restart and 3 after replacement; all three persistent envelopes read; each completed once | **PASS** |
| Database, Document and Gateway restart with unpublished outbox, I12 | Broker/worker offline; accepted pending job, attempts=0 and published_at=null persisted. PostgreSQL/Document/Gateway restarted; job and unpublished outbox remained. Dependencies resumed; completed once. Completed result stayed identical after another Gateway/Document restart | **PASS** |
| Malformed envelope, I13 | Confirmed persistent DLQ envelope with reason Invalid envelope; work queue drained without repeated business attempts | **PASS** |
| Held advisory lock, I10 | attempts=0, results=0, redelivered=true, x-delivery-count=6; release completed once | **PASS** for recovery; **FAIL** for a universal finite requeue cap |

RabbitMQ replacement changed container ID from `c07aa59e39b8ce616772e187895ea90fb6b94298199ca653ba146155607c01d5` to `89a816e58607eb006a03b2ccb9fb046b48874081f29d3245d5b9620442c2ba7b` while hostname and volume mount identity remained unchanged. Thus this check distinguished real stored queue recovery from relay republishing: the initial outbox entries were already marked sent and their three envelopes remained queued before worker restart.

Independent crash probes temporarily set only the new verification worker's runtime restart policy to `no` so DB/queue state could be inspected before recovery, then used explicit start commands. The repeated existing automated suite separately exercised the normal `unless-stopped` app policy. No production/default restart policy was edited.

No tested business job was lost. Global audit: violations=0, unpublished outbox rows=0, work ready=0, work unacknowledged=0. Every completed job in the isolated database had exactly one result; failed jobs had no result; no job exceeded max_attempts. These are observations over the finite run, not a proof of every possible failure ordering.

## 7. Bugs, inconsistencies and missing coverage

1. **FAIL — no bounded lock-contention requeue policy.** `src/worker.ts:36` sleeps 200 ms then `nack(msg,false,true)` without changing job state/attempts or setting a contention deadline. Combined with `x-delivery-limit=-1`, a lock that never releases can cause indefinite redelivery. I10 directly observed 6 broker delivery failures with attempts=0, beyond the configured business max of 3, and recovered after release. No message loss or duplicate result was observed. This finding does not contradict the separately verified cap on actual processing starts. A long-lived external lock is required for this specific reproduction; ordinary worker death releases its lock.
2. **NOT VERIFIED — hard CPU deadline.** `src/processing.ts:15` uses AbortSignal.timeout, but synchronous computation cannot be preempted by that signal. Timeout tests verify the abortable delay path, not arbitrary future CPU-heavy document processing. Current inline text size is bounded. This was already acknowledged in the original report; no new hard-deadline claim is made.
3. **NOT VERIFIED — relay confirm/commit ambiguity crash window.** Outbox design and duplicate handling were inspected, but no deterministic relay crash was injected exactly after broker confirm and before outbox commit. Worker result/ACK crash windows were exercised directly.
4. **NOT VERIFIED — PostgreSQL loss during an active result transaction.** This run blocked result transactions and killed workers, and restarted PostgreSQL with a pending unpublished job. It did not restart PostgreSQL during a live result COMMIT or simulate ambiguous COMMIT acknowledgement.
5. **Harness isolation limitation.** Existing integration tests hard-code project `c01-test` and default evidence destinations. Endpoint environment variables alone do not isolate their Docker operations. The temporary copy made isolation explicit; original tests were preserved. A future approved change should make project/Compose paths configurable.
6. **Observation timing limitation.** Immediate RabbitMQ CLI counts after container exit were insufficient for a stable assertion in the first probe. Queue-counter polling plus actual retained-envelope inspection corrected that measurement issue. Single instantaneous queue reads should not be treated as proof of message loss.
7. **Evidence retention in Git.** Nested generated recovery .log files are ignored by the existing global *.log rule. They physically exist in this workspace, but a future review/commit must deliberately include required evidence or use an approved retention destination. No Git changes were made here.

## 8. Requirements not yet verified

| Requirement / guarantee | Status | Reason |
|---|---|---|
| Every possible requeue branch has a finite budget | **FAIL** | Lock-contention branch has no cap; runtime repeated redelivery observed |
| Absence of infinite loops under every infrastructure fault | **NOT VERIFIED** | Finite tests cannot establish this; source exposes the lock-contention gap |
| Publisher confirm failure, mandatory return and relay crash at every transaction boundary | **NOT VERIFIED** | Inspected, not all fault timings injected |
| Multi-worker simultaneous execution and scale-out | **NOT VERIFIED** | Verification used one active processing worker at a time; duplicate delivery was real but not a scale-out stress test |
| Max-attempt configurations 1 and 10; capped 300-second backoff | **NOT VERIFIED** | Runtime tested max=3 and ordinary exponential delays; unit test covers the cap calculation only |
| Broker force-kill, host/power loss, disk loss/corruption and multi-node quorum failover | **NOT VERIFIED** | Tested container restart/replacement with intact named volume on one broker node |
| Full application/container replacement, full stack teardown/recreate and backup restore | **NOT VERIFIED** | Broker replacement and service restarts were tested; no volume deletion or restore exercise |
| Production-mode failure execution with hooks disabled | **NOT VERIFIED** | Fault scenarios need the isolated opt-in hook configuration; original running stack was intentionally untouched |
| B01/A01/B03 compatibility and detailed FR/NFR/SLO compliance | **NOT VERIFIED** | Contracts and numeric targets were not supplied |
| Unavailable docker-compose.yml | **NOT VERIFIED** as that filename | Actual compose.yaml/compose.test.yaml were read and executed successfully |

No unavailable contract was invented and no unexecuted case was labeled PASS.

## 9. Final assessment against C01 acceptance criteria

| C01 criterion | Assessment |
|---|---|
| Three services and gateway routing/tracing | **PASS** in fresh isolated real-container tests |
| Queue-based async document processing and durable job/result state | **PASS** |
| Request idempotency and duplicate-result suppression | **PASS** for tested concurrent submissions, stale/completed deliveries and worker crash redelivery |
| Bounded business attempts and retry backoff | **PASS**, max=3 with persisted due-time checks |
| Exhausted jobs reach durable DLQ with diagnosis metadata | **PASS**, actual broker envelope read |
| Crash before commit and after commit/pre-ACK recovery | **PASS**, stopped-worker DB+queue snapshots plus recovery |
| Worker SIGKILL and worker/service restart recovery | **PASS** for the executed controlled points |
| RabbitMQ restart and container replacement | **PASS** with intact named volume and stable node identity |
| ACK after durable result or retry disposition | **PASS** for blocked-transaction and crash-window checks |
| No unintended infinite requeue in all branches | **FAIL** for persistent lock contention; broader guarantee NOT VERIFIED |
| Automated tests and evidence | **PASS** for this fresh run, with explicit scope/measurement limitations |
| Source/data safety | **PASS**: 24 protected file hashes unchanged, original C01 containers unchanged, all volumes retained |

Recommendation: accept the tested reliability mechanisms as demonstrated, but keep an explicit open issue for lock-contention requeue control and do not claim universal bounded retries/requeues or full production reliability from these results.

## 10. Recommended next actions

1. In a separately approved code change, define a contention-age or contention-delivery policy with delayed retry/diagnosis and a finite cap; do not rely on the business attempt counter to cover pre-processing NACKs. Preserve recoverability rather than dropping a legitimately locked job.
2. Parameterize the existing integration harness's project name, Compose files and evidence directory to support safe independent runs without copying the harness.
3. Add controlled relay confirm/commit crash tests, PostgreSQL interruption during result COMMIT, multi-worker contention and max-attempt boundary tests. Distinguish publisher safety from consumer acknowledgement safety.
4. If real processing becomes CPU-heavy or external, implement an enforceable execution deadline and an idempotency protocol for those external effects.
5. Obtain B01/A01/B03 contracts and explicit FR/NFR/SLO targets before asserting integration, performance or availability compliance.
6. Preserve the evidence folder for review. Cleanup removed only this run's temporary containers/network; volumes `c01-reverify-20261222_postgres-data` and `c01-reverify-20261222_rabbit-data` were intentionally retained under the no-volume-deletion constraint. No commit or push occurred.
