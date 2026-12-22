# C01 — Document Assistant backend reliability PoC

Independent S002-04 / C01 implementation: three Node.js 24 / TypeScript / Express services, PostgreSQL 17 with Drizzle, RabbitMQ 4.2, Docker Compose, Vitest and OpenAPI. Processes small inline UTF-8 text documents into word/line/character/byte counts and a content checksum. No AI or external document download is involved.

Run every command below from `poc/team-c-backend/`, rather than this docs directory. Raw outputs are written under `experiments/C01/evidence/integrated/`.

## Start

Requires Docker Engine with Compose and internet access for the initial images. Node.js 24 is needed only for host-side tests.

```powershell
Copy-Item .env.example .env
docker compose up -d --build --wait
```

Optional default-mode smoke verification: `node scripts/smoke.mjs` (requires Node.js 24; records `../experiments/C01/evidence/integrated/default-smoke.json` and verifies test hooks are rejected).

Public API: <http://localhost:28080>. Swagger: <http://localhost:28080/docs>. OpenAPI: <http://localhost:28080/openapi.json>. RabbitMQ management: <http://localhost:17672> (disposable local login `c01` / `c01-local-only`). All exposed ports bind to loopback. Copying `.env` is optional; empty example passwords select disposable local Compose defaults. Never reuse these credentials in a shared environment.

```powershell
$headers = @{ 'Idempotency-Key' = [guid]::NewGuid().ToString(); 'X-Correlation-ID' = 'c01-example' }
$job = Invoke-RestMethod http://localhost:28080/api/documents/process -Method Post -Headers $headers -ContentType application/json -Body '{"name":"notes.txt","text":"Document Assistant\nreliable processing"}'
Invoke-RestMethod "http://localhost:28080/api/jobs/$($job.jobId)"
Invoke-RestMethod "http://localhost:28080/api/jobs/$($job.jobId)/result"
```

POST returns **202**, `Location`, job ID, status and original job correlation ID after its database transaction commits. Result retrieval returns **409** until completed; unknown jobs return **404**. Repeating a key with identical normalized content returns the original job; different content returns **409**. Keys are mandatory, global in this single-tenant PoC, and retained with the job. `name` is 1–255 characters; `text` is 1–64,000 UTF-16 code units; HTTP JSON limit is 128 KiB, so some large multibyte payloads hit that limit first. Unknown body fields are rejected. Documents are never fetched from URLs.

`/health` checks process liveness. `/ready` checks dependencies: Gateway checks Document, Document checks database and outbox broker connection, Worker checks database and consumer connection. Readiness does not imply an active worker at the Gateway: the API deliberately accepts persistent jobs while workers are offline. Database acceptance also remains possible during broker outages; readiness then returns 503.

## Run real failure acceptance tests

The tests stop/restart/kill **only** the `documentassistant-c01-test` Compose project. Do not run alongside the default project: both use the same host ports. Stop the default stack first if running. Test data persists between runs; tests use fresh UUIDs and do not require deleting volumes.

```powershell
npm ci
npm run build
npm test
docker compose stop
docker compose -p documentassistant-c01-test -f compose.yaml -f compose.test.yaml up -d --build --wait
npm run test:integration
docker compose -p documentassistant-c01-test -f compose.yaml -f compose.test.yaml ps
```

Tests require default host ports and credentials, or `TEST_API_URL`, `TEST_DATABASE_URL`, `TEST_AMQP_URL` matching the stack. Test override enables hooks only in the disposable environment: `fail`, `timeout`, `crash-before-commit`, `crash-after-commit`, and cancellable `delay`. Default Compose rejects all test fields. Keep `TEST_HOOKS=false` for ordinary use. Both crash hooks abruptly exit the worker once per job using a persisted marker; Compose restarts it. A separate test sends real SIGKILL during delayed work. PostgreSQL and RabbitMQ are real containers, with no queue mocks.

Tests write `../experiments/C01/evidence/integrated/integration-results.json` and `../experiments/C01/evidence/integrated/recovery.log`. The JSON contains per-job attempts, database events, committed result counts and outbox confirmations, plus an actual consumed DLQ envelope. DLQ reads are left unacknowledged and returned to the queue when the test connection closes. Test failures remain test failures; evidence collection does not turn them into successes. See [technical report](C01-REPORT.md) for recorded results and limitations.

## Reliability model

- **At-least-once delivery, idempotent database effects.** PostgreSQL job key uniqueness prevents duplicate submission. A primary key on `results.job_id`, a per-job PostgreSQL advisory lock and atomic result/status commit prevent duplicate result effects.
- **Transactional outbox.** Acceptance, retries and DLQ intent persist in the same database transaction as job state. The Document Service relay polls due rows and holds `FOR UPDATE SKIP LOCKED` until a mandatory persistent publish is confirmed, then marks sent. A relay crash between confirm and commit can duplicate delivery; it cannot erase the committed outbox intent.
- **Bounded retry.** The worker reserves an attempt durably before work. Failures and interrupted attempts consume the budget (default three total attempts, including the first). Retry delay is `min(RETRY_BASE_MS * 2^(attempt-1), 300000)` milliseconds. The relay respects `available_at`. No in-memory retry timer is required for correctness.
- **ACK ordering.** ACK follows a committed result or a committed retry/DLQ intent. A crash before result commit redelivers the unfinished attempt and schedules its successor. A crash after result commit redelivers and suppresses the completed job.
- **Durable broker.** Named-volume backed quorum queues, persistent messages, publisher confirms, manual ACK and prefetch 1. A stable RabbitMQ hostname preserves the node identity on container replacement. Single-node quorum queues demonstrate process/container restart durability, not machine/disk-loss tolerance. Work queue delivery-limit is disabled so the database owns the finite attempt budget. The application explicitly confirms DLQ publications rather than relying on unconfirmed dead-letter forwarding.
- **Restart recovery.** Relay and worker reconnect after broker loss. Database locks disappear when a worker connection dies. Compose restarts failed app processes. Pending outbox rows and results survive database container restarts with the volume intact.

Architecture and sequence diagrams: [docs/ARCHITECTURE.md](ARCHITECTURE.md).

## Operations and layout

Configuration: `.env.example`; validation and limits: `src/config.ts`; migrations: `migrations/001_initial.sql` and additive `migrations/002_contention_recovery.sql`. A one-shot migration service uses a database migration lock and version table before apps start. Re-running it is safe. Services share a database only for this independent PoC.

```powershell
docker compose logs -f gateway document worker
docker compose exec postgres psql -U c01 -d c01 -c "SELECT id,status,attempts,last_error FROM jobs ORDER BY created_at DESC LIMIT 10;"
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged
docker compose stop
```

Stopping preserves volumes. Use the matching `-p documentassistant-c01-test -f compose.yaml -f compose.test.yaml` options for test environment operations. No automatic DLQ replay API is included; operators inspect failed job, attempts, events and DLQ before deciding whether a new explicitly keyed submission is appropriate. Never delete volumes to demonstrate recovery.

This is local development software: no authentication, tenant isolation, TLS, secret manager, retention policy or production HA. Do not expose it publicly. B01/A01/B03 contracts and detailed FR/NFR/SLO definitions were unavailable; compatibility is not asserted. No commits or pushes were made. The source report records historical source results; see the C01 experiment README for target verification.

## Lock-contention recovery

Processing attempts and contention retries are separate. CONTENTION_MAX_RETRIES defaults to 3; delays default to 1/2/4 seconds with a 10-second cap. Exhaustion parks the generation in PostgreSQL contention_recovery without failing a live owner or sending the job to DLQ. The existing relay checks ownership once per CONTENTION_POLL_MS (default 1000 ms), publishes only after the advisory lock is free, and resumes durable work. A permanently held valid session lock remains parked. Inspect contention_recovery joined to jobs and its contention_* events; released rows may remain as historical records after a job completes.

Build current images, run the versioned migrate service, then start the updated Document service and every Worker. Do not edit migration 001 or remove volumes. Mixed old/new Workers retain the old behavior in old instances; upgrade the participating services together. See [contention design](C01-CONTENTION-DESIGN.md) and [measured fix report](C01-NACK-FIX-REPORT.md).
