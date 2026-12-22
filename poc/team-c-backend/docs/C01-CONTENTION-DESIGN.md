# C01 lock-contention recovery design — implemented

Status: explicitly authorized and implemented on 22 December 2026. Verification completed: 8 unit tests, 19 integration tests and all 14 independent probes passed. Measured results and limitations are in [C01-NACK-FIX-REPORT.md](C01-NACK-FIX-REPORT.md). Historical evidence is preserved.

## Confirmed root cause and lifecycle

src/worker.ts obtains a PostgreSQL session advisory lock with pg_try_advisory_lock(hashtextextended(jobId,0)). On failure it waits 200 ms then NACKs with requeue=true. This path neither increments a contention budget nor reserves a processing attempt. src/broker.ts configures the work quorum queue with x-delivery-limit=-1. Together these permit unlimited immediate contention redelivery.

There is no lease table, expiry timer or heartbeat in the current implementation. Ownership lasts for the PostgreSQL session lock. Normal completion releases it in finally; process/session death releases it through PostgreSQL. Network-partition detection depends on database/TCP session liveness, not a fixed lease TTL.

Current successful owner: reserve processing attempt durably, compute, commit result/status, ACK, release lock. A duplicate on another worker immediately NACKs/requeues while ownership remains valid. After successful completion, terminal-state suppression prevents a second result. If the owner crashes before result commit, its unACKed message is redelivered; after the DB session closes, a replacement detects the interrupted reservation and uses the existing bounded processing-retry path. After-result/pre-ACK crashes suppress the completed duplicate.

## Selected change and trade-off

Use the existing PostgreSQL outbox and Document relay rather than introduce a new broker TTL topology or another service. Add a small contention_recovery table and an additive migration 002. This is a schema and recovery-responsibility change; the user explicitly requires explanation before a significant architectural change.

The benefit is durable, automatic recovery after a finite contention retry budget without treating active ownership as business failure. The cost is one table/migration, relay recovery scanning, durable version bookkeeping and additional concurrency tests. An immediate NACK cap alone risks losing or prematurely failing a valid job. A broker parking queue with manual replay is simpler operationally only if manual recovery is acceptable; it does not provide the automatic recovery proposed here.

### State and policy

One recovery record per job/generation, with contention retry count, captured maximum, state, next inspection time and release sequence. Track it separately from jobs.attempts. Implemented defaults: three delayed retries, exponential 1/2/4-second delays capped at 10 seconds, one-second recovery inspection interval. Test policy: 300/600/1200 ms and 300 ms inspection. Three retries means up to four unsuccessful lock-acquisition deliveries in one chain, including the original.

1. When a lock conflict occurs, serialize that generation's contention record and persist a delayed outbox intent in the same transaction. ACK only after COMMIT. Repeated copies of the same version coalesce into the existing durable recovery chain.
2. On retry-budget exhaustion, commit a parked recovery record and ACK. Parking does not change job status, increment processing attempts or send a valid active job to the business DLQ.
3. The relay inspects parked records with SKIP LOCKED and attempts a transaction-scoped advisory lock on the same job key. While locked elsewhere it only advances the next database inspection time; it does not publish or fail the job.
4. When ownership is free, the relay commits a uniquely keyed outbox recovery intent. Terminal/stale jobs resolve without new work. The existing publisher-confirm relay delivers the recovery message. A crash/restart cannot erase the parked record or committed intent.
5. If a different owner acquires the lock between recovery publication and consumption, the delivery parks again with its already-exhausted budget rather than resetting retries. Recovery-release sequence numbers distinguish durable intents. This ownership race remains possible, but does not recreate an immediate NACK loop.

ACK responsibilities are explicit: committed result/terminal state, committed delayed intent, committed parking responsibility, or confirmed diagnostic publication. Database/publish failures leave the original unACKed. The existing per-job lock, unique result key, generation checks and processing-attempt retry budget remain authoritative.

### Scope and limits

Retain existing session-lock ownership, business retry/DLQ semantics and single-node PoC infrastructure. Do not invent a time-expiring lease or claim that a live session should expire while legitimately processing. A permanently held external lock stays parked indefinitely; that is intentional recoverable state, not an infinite broker redelivery chain. An outage may still cause transport-level redelivery/reconnection; the proposal bounds application contention scheduling, not every possible infrastructure event. Recovery requires a healthy database and the Document relay. All production/SLO and external-contract limitations remain.

## Verification and acceptance

Run target-only npm ci, strict build, unit tests, full integration suite, both Compose config validations and image build in a new timestamped project/output directory. Preserve every existing evidence file.

Add real two-worker regression scenarios: owner completes while duplicate contender defers; prolonged contention parks with a stable bounded count; SIGKILL of a real owner releases DB ownership and another worker recovers; exhausted parked responsibility survives Worker/Document restarts and resumes after unlock; duplicate delivery after completion remains one result; durable-intent ACK boundaries survive injected process failure. Record processing attempts, contention deliveries/retries, outbox intent state, parking rows, work/DLQ counters and both Worker logs.

Rerun all 14 independent probes. Update only the active I10 assertions to verify delayed/parked behavior, explicitly documenting the changed expected behavior; keep the original historical I10 code and six-redelivery outputs unchanged. Add independent probes reproducing the same held-lock setup and measuring the corrected bounded deliveries/recovery. No PASS will be claimed until executed.

## Authorization and implementation

The earlier design-only task stopped at the required approval boundary and applied no implementation changes. The user subsequently explicitly approved the schema, delayed outbox and durable parking architecture and directed implementation without another approval. The implementation now uses migration 002, src/contention.ts, the existing Document relay and additive Worker changes. No additional service or dependency was added.

## Implemented crash tests and operational notes

The test-only hooks crash-after-contention-schedule and relay-crash-after-publish exercise persisted-retry/pre-ACK and confirmed-publish/pre-outbox-COMMIT boundaries. They are accepted only by the existing opt-in test environment; ordinary submissions reject fault fields. Stable outbox keys and stored contention versions prevent a crash replay from consuming another scheduled retry. The relay fault hook persists its one-shot marker on a separate connection so the simulated relay death rolls back the publication transaction while leaving the fault marker durable.

Migration runner applies 001 then additive 002 under the existing migration advisory lock/version table. Existing volumes are upgraded on next migrate run; do not edit 001 or delete volumes. Configure CONTENTION_MAX_RETRIES (1–10, default 3), CONTENTION_RETRY_BASE_MS (100–10000, default 1000), and CONTENTION_POLL_MS (100–60000, default 1000). Retry delays cap at 10000 ms. Parking is represented by contention_recovery rows, not a RabbitMQ parking queue. Operators can inspect rows/events; automatic relay recovery handles lock release without manual replay.
