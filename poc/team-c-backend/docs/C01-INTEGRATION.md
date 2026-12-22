> Current update — 22 December 2026: the immediate NACK lock-contention loop is fixed with bounded delayed outbox retries and durable parking. Target-only verification passed 8 units, 19 integrations and 14 independent probes. See [the measured fix report](C01-NACK-FIX-REPORT.md). The text below records the earlier pre-fix integration/consolidation/source results; its unresolved finding is historical. Production/SLO and external-contract acceptance remain unverified.

> Consolidation update: **ISSUE FOUND — unresolved lock-contention NACK/requeue can repeat without consuming processing attempts.** Passing local suites do not establish full reliability compliance. See [current C01 evidence and status](../experiments/C01/README.md). Earlier inventory/exclusion notes below describe the initial integration; the final consolidation now preserves the complete source evidence and verification harness.

# C01 integration review notes

Target branch: poc-team-c, tracking origin/poc-team-c. Checked-out HEAD/base: 7f2db44 (equal to origin/poc when fetched). The target working tree was clean before integration; no user changes were discarded. Source branch: poc/c01-backend-reliability, unborn HEAD (all files uncommitted); there is no source implementation commit. No commits, pushes or merges were performed.

## Copy map and changes

| Source | Team C destination |
|---|---|
| src/ | src/ (Gateway, Document, Worker and shared reliability modules) |
| migrations/ | migrations/ |
| tests/ | tests/ |
| scripts/smoke.mjs | scripts/smoke.mjs |
| package.json, package-lock.json, tsconfig.json, vitest.config.ts | Workspace root, unchanged |
| Dockerfile | Workspace root, unchanged; build context is the Team C directory |
| compose.yaml, compose.test.yaml | Workspace root; distinct project names and configurable host ports |
| .env.example, .gitignore, .dockerignore | Workspace root; blank password placeholders, ignored generated files and restricted Docker context |
| README.md | docs/C01-OPERATIONS.md, with target commands and links |
| docs/ | docs/, with explicit historical provenance and separate report submission notes |
| evidence/ | experiments/C01/evidence/source/, selected relevant outputs with local roots sanitized |
| Target verification output | experiments/C01/evidence/integrated/ |

[Source manifest](../experiments/C01/evidence/source-manifest.json) records individual hashes and destinations. Team C README, report.md and C01 README were updated; existing other experiment files were preserved. No edits were made outside Team C.

## Configuration adaptations

- Compose project names changed from c01/c01-test to documentassistant-c01/documentassistant-c01-test, avoiding existing source containers/volumes.
- Default Gateway/PostgreSQL/AMQP/management ports changed to 28080/57432/57772/17672 and made configurable. Host test URLs/config defaults follow these ports. All bindings remain loopback; Docker-internal service DNS and ports are unchanged.
- Integration tests support C01_TEST_PROJECT; default is the isolated test project. Fault-hook implementation, attempt budgets, ACK ordering, retries, migrations, idempotency and all assertions are retained.
- Test/smoke evidence paths now point to experiments/C01/evidence/integrated/. Ignore rules retain recovery logs and exclude .env, dependencies, compiled output and coverage.
- .env.example contains empty password placeholders. Compose/runtime/test literals are synthetic disposable demonstration credentials inherited from the source, not real credentials. Empty example values select those local defaults.
- Docker uses the Team C root build context, copies shared src/ and migrations/, compiles services/tests and runs migrations relative to /app. Named volumes have no host-machine path dependency. No B01/A01/B03 dependency was added.

## Intentionally excluded

Source .git metadata, .env, node_modules/, dist/, caches, local-* scratch logs, full machine/container baseline inventories and machine-specific prior probe command/harness files were not imported. They remain untouched in the source. Relevant historical runner JSON, per-job outcomes, recovery logs and independent result snapshots were retained. Prior independent harnesses are not presented as runnable target verification; the existing integrated test suite and smoke script provide target reproduction. Machine-local evidence root strings were sanitized, with original source hashes retained in the manifest. Docker Compose JSON-lines container inventories were normalized to JSON arrays.

## Verification and remaining work

[Experiment README](../experiments/C01/README.md) records actual commands/results, initial sandbox failures resolved with approved elevated retries, health inventories and limitations. No required check remains unrun. Final default/test services were all healthy before stopping just these two new projects. Containers and volumes were retained; no volume was deleted and no command targeted an unrelated/source project.

Ready for implementation review toward poc within the tested local scope. The user must review and commit before opening a PR because this task prohibits commits/pushes. Record that eventual code commit and Trello URL in the separate docs submission. Requirements and B01/A01/B03 contracts remain pending. The report draft is not a completed docs-branch submission and local success is not a production/SLO claim.
