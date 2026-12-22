# Target-only C01 verification

Run from poc/team-c-backend with Node.js 24 and Docker Compose. The complete runner uses only this target workspace and installed dependencies:

~~~powershell
node experiments/C01/verification/run.mjs
~~~

The default C01_RUN_ID is 20261222-nack-fix-075017-run3. It creates experiments/C01/evidence/target-20261222-nack-fix-075017-run1 and project documentassistant-c01-verify-20261222-nack-fix-075017-run1. A rerun requires a new ID:

~~~powershell
$env:C01_RUN_ID = 'my-new-run-02'
node experiments/C01/verification/run.mjs
~~~

The setup refuses an existing output directory, existing project containers or matching volumes. Ports 38080 (Gateway), 38432 (PostgreSQL), 38772 (AMQP), 38672 (RabbitMQ management) must be unused; all bind to loopback. If occupied, choose different loopback ports consistently in config.mjs and setup.mjs before starting a fresh run. No existing service should be stopped to free a port.

The runner installs the lockfile, compiles TypeScript, runs the unit tests, validates base/test Compose configurations, builds images, starts its own project, runs npm run test:integration (the original suite plus eight real-container contention regressions), runs all 14 independent probes, records versions/health/safety/commands and stops only that project. It retains its containers and volumes, including after a failed stage where startup was attempted. It never deletes a volume. Each command and exit status is recorded in the run's commands.json, with full console output alongside it. Historical evidence directories are never output destinations.

Independent scripts were transferred from the source harness. The archived originals are unchanged. This authorized fix changes Worker/recovery logic and the active I10 assertion to verify bounded contention; the other original independent scenarios remain. probe-lib.mjs now imports isolated paths/project/ports from config.mjs; setup.mjs and finalize.mjs were adapted for target-only output and safe stop-based cleanup. The original finalize.mjs and setup.mjs remain byte-identical in the historical snapshot. finalize.mjs derives target summaries from actual current outputs.

For staged troubleshooting, setup.mjs prepares the new run; use its generated override with the same project and config exports. independent-probes.mjs requires a running test stack at those exact endpoints. It intentionally changes only its new worker's restart policy to no, holds/relinquishes SQL locks and stops/kills/restarts/replaces containers in that project. recover-interrupted-probe.mjs can inspect unfinished jobs in the same configured project. Prefer run.mjs so endpoints, project name and evidence destinations stay consistent.

## Fixed contention policy and evidence

Three delayed contention retries (300/600/1200 ms in tests; 1/2/4 seconds by default) precede durable PostgreSQL parking. Conflicts do not consume processing attempts. The relay probes the same ownership lock and resumes work after release. The original historical NACK finding and both failed harness attempts are retained; the current measured report is [C01-NACK-FIX-REPORT.md](../../../docs/C01-NACK-FIX-REPORT.md).

The integration command includes eight independent real-Docker regression cases in tests/contention.integration.test.ts. Their records are regression-R01-results.json through regression-R08-results.json in the run directory, with per-case command and Worker-log output. The active I10 now verifies the fixed policy rather than requiring the old NACK loop; its archived original remains unchanged. Use run.mjs for a fresh project and consistent endpoints. The runner stops only its own project and retains volumes.

No universal production/SLO or all-fault finite-redelivery claim is made. A valid session lock can remain parked indefinitely; DB/relay recovery and session-liveness detection are required.
