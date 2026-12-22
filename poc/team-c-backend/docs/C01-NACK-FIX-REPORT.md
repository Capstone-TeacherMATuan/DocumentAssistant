# C01 bounded contention fix — verified local regression results

This change was explicitly authorized on 22 December 2026. The root cause was a 200 ms immediate NACK/requeue branch plus a disabled broker delivery limit; no separate contention budget existed. Ownership is a PostgreSQL session advisory lock, not a time-expiring lease.

## Implemented solution

Migration 002 adds contention_recovery keyed by job and message generation. It stores an independent retry budget, scheduled/parked/released/resolved state, inspection time and release sequence. The Worker commits delayed outbox retries before ACK; duplicate versions coalesce. On exhaustion, it commits parking responsibility without changing job status or processing attempts. The existing relay probes the same advisory lock and only commits a recovery outbox publication when ownership is free. Terminal/stale jobs resolve without publication. All broker publication remains persistent/mandatory/confirmed and result effects retain their unique key and advisory lock.

The default budget is three retries at 1/2/4 seconds, capped at ten seconds per delay. Test policy is 300/600/1200 ms. The budget is captured per recovery row, so a competing Worker cannot reset it. Exhaustion means four conflict deliveries including the original, then no broker traffic while the lock remains held. Recovery inspection is bounded-rate database polling (default one second), not another business attempt. If ownership changes between a free-lock probe and consumption, the message parks again without resetting its retry budget.

## Migration and reproduction

Run from poc/team-c-backend. Keep existing volumes. Build the current images and run the migrate service before apps; the versioned runner applies 001 and additive 002 under its existing migration advisory lock. Re-running applied migrations is safe. Migration 001 and the public non-test API are unchanged. No dependency or service was added.

Full reproducible verification: node experiments/C01/verification/run.mjs. The default run ID is 20261222-nack-fix-075017-run3; another run needs a fresh C01_RUN_ID. Outputs are experiments/C01/evidence/target-20261222-nack-fix-075017-run3. All fault hooks require TEST_HOOKS=true in the isolated test stack. Ordinary submissions reject hook fields.

## Required regression coverage

The original 11 integration scenarios remain, plus eight independent real-Docker regression cases: R01 two live Workers/owner completion; R02 bounded prolonged contention, parking and unlock recovery; R03 owner SIGKILL and peer recovery; R04 PostgreSQL/Worker/Document restart with parked responsibility; R05 relay publish-confirm/pre-outbox-COMMIT crash; R06 committed contention intent/pre-ACK Worker crash; R07 duplicate messages after completion; R08 blocked contention transaction proving no early ACK. The existing 14 independent probes are also rerun; only active I10 expectations change to the corrected delayed/parked behavior. Archived original I10 assertions and six-redelivery outputs remain unchanged.

## Run history

Initial Docker setup was blocked because Docker Desktop was stopped; the installed engine was started and the blocker recorded. Fix run1 compiled, installed and passed all eight units and the original 11 integrations, but all eight new wrappers failed because the old helper counted retained one-off Workers as regular services. Setup/cleanup failures are retained verbatim. The corrected helper selects regular service containers by the Compose oneoff label; application logic was unchanged between run1 and run2. Run2 passed 18/19 integration cases; its owner-crash probe killed both service instances through Compose and timed out. That failed probe is retained. The crash injection now targets only the verified owner ID, so the recovery peer stays alive. No application changes were needed for either harness correction. Run3 completed successfully with 8/8 units, 19/19 integrations and 14/14 independent probes.

## Remaining limits

This bounds application lock-contention scheduling, not every transport redelivery under arbitrary infrastructure failure. A live session holding the lock indefinitely remains parked intentionally; no lease TTL or unsafe ownership preemption was introduced. Recovery depends on the database and relay. Free-lock/reacquisition races can repark a delivery at a bounded inspection rate. PostgreSQL/TCP session-liveness detection governs crash ownership recovery, with no fixed partition-recovery SLO. Single-node storage/queues, production HA, disk-loss recovery, external effects, CPU preemption, B01/A01/B03 contracts and full FR/NFR/SLO compliance remain outside verified scope. No production-readiness or mathematical all-fault proof is claimed.

## Measured regression results — run3

The clean run passed 8/8 unit tests and 19/19 integration tests (11 existing plus 8 new). Raw machine-readable results are in ../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/unit.json and integration.json. All 14 independent probes passed; the final summary and safety/health records are written in the same directory.

| Case | Actual outcome | Evidence |
|---|---|---|
| R01 — PASS | 1 processing attempt and 1 result; no duplicate business effect | [raw record](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/regression-R01-results.json) |
| R02 — PASS | 4 conflict deliveries, 3 delayed retries, 0 broker redeliveries and 0 processing attempts while parked; stable over 2.2 seconds; after unlock, 1 attempt and 1 result | [raw record](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/regression-R02-results.json) |
| R03 — PASS | Owner exit 137; live peer recovered; 2 actual processing attempts, 1 result | [raw record](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/regression-R03-results.json) |
| R04 — PASS | Parked row and retries=3 survived PostgreSQL restart; 0 attempts before restart/resume, then 1 attempt and 1 result | [raw record](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/regression-R04-results.json) |
| R05 — PASS | Relay exit 88 after confirm; unpublished outbox retained; two queued copies after restart; 1 processing attempt and 1 result | [raw record](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/regression-R05-results.json) |
| R06 — PASS | Worker exit 87 after durable schedule/pre-ACK; 1 forced broker redelivery coalesced; total contention schedules remained 3; after unlock, 1 attempt and 1 result | [raw record](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/regression-R06-results.json) |
| R07 — PASS | 1 processing attempt and 1 result; no duplicate business effect | [raw record](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/regression-R07-results.json) |
| R08 — PASS | Blocked recovery INSERT retained broker unacknowledged=1 with no committed recovery row; after COMMIT and unlock, 1 result | [raw record](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/regression-R08-results.json) |

Each regression also captures SQL attempts/events/outbox/parking state, queue counters and relevant Worker/relay logs. The raw I10 and R02 measurements distinguish new delayed messages from broker redelivery; they are not an exactly-once transport claim.

## Final verification and before/after comparison

Verified on 22 December 2026 from the target only. [Command ledger](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/commands.json), [final summary](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/summary.json), [I01–I14 raw results](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/independent-results.json), [health](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/containers.json), [safety](../experiments/C01/evidence/target-20261222-nack-fix-075017-run3/safety.json).

| Command/check | Actual result |
|---|---|
| npm ci --no-audit --no-fund | PASS |
| npm run build | PASS |
| npm test | 8 passed, 0 failed |
| npm run test:integration | 19 passed, 0 failed (11 existing + 8 new) |
| Base/test Compose config --quiet | Both exit 0 |
| Docker image build/startup | PASS |
| Existing independent I01–I14 | 14 passed, 0 failed; active I10 expectation updated to bounded parking |
| Existing normal, crash, retry/DLQ, RabbitMQ restart/replacement | PASS in existing suite/probes |
| Service health after tests | Gateway, Document, Worker, PostgreSQL and RabbitMQ healthy |
| Runtime/config/test integrity during final run | 27 protected hashes unchanged |
| Cleanup | Only this run stopped; baseline volumes retained; no volume deletion |

| Held-lock measurement | Historical defect | Fixed R02 and I10 |
|---|---|---|
| Broker redelivery | x-delivery-count=6 observed | 0 automatic broker redeliveries |
| Application conflict deliveries | Repeated immediate NACK cycle | 4: original + 3 delayed messages |
| Scheduled contention retries | No independent budget | Exactly 3 |
| Processing attempts while locked | 0 | 0 |
| After exhaustion | Continued immediate redelivery possible | Durable PostgreSQL parking; no work/DLQ message for this parked job |
| Continued observation | No finite policy | Delivery count stable over an additional 2.2 seconds |
| After unlock | Previously one result | One processing attempt, one result |

The Worker pre-ACK crash intentionally generated one transport redelivery; it coalesced into the existing budget, leaving exactly three scheduled retries. This is expected at-least-once crash recovery. The relay pre-COMMIT crash produced two persistent copies with the same job ID and message ID; one attempt and one result remained. A real owner SIGKILL consumed its interrupted processing attempt and the peer completed attempt two with one result. PostgreSQL/relay/Worker restarts preserved durable recovery responsibility.

## Readiness and review scope

The original unbounded immediate lock-contention NACK loop is fixed and verified for the executed local scenarios. This is not a universal finite-delivery claim under all infrastructure faults or ownership churn. The limits above, external contracts and full product/SLO acceptance remain pending. No commit, push, merge or production-branch change was made. Review migration 002, src/contention.ts, Worker/relay/config changes, opt-in fault hooks, the additional tests and verification harness; docs and the evidence manifest record current and historical results separately.
