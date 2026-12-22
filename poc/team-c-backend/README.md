> Current C01 update: bounded contention retries and durable parking are implemented and verified (8 units, 19 integrations, 14 independent probes). See [the fix report](docs/C01-NACK-FIX-REPORT.md). Earlier unresolved-finding text below is historical; full production compliance remains unverified.

> Consolidation update: **ISSUE FOUND — unresolved lock-contention NACK/requeue can repeat without consuming processing attempts.** Passing local suites do not establish full reliability compliance. See [current C01 evidence and status](experiments/C01/README.md). Earlier inventory/exclusion notes below describe the initial integration; the final consolidation now preserves the complete source evidence and verification harness.

# Team C backend PoC workspace

C01 implementation is integrated for review. C02–C07 remain unchanged.

## Experiments
- [x] [C01 — P0 — Async microservices](experiments/C01/README.md): local reliability PoC; external contracts and requirement acceptance remain pending.
- [ ] C02 — P0 — Multi-tenant authorization
- [ ] C03 — P0 — Subscription quota payment
- [ ] C04 — P0 — Realtime communication
- [ ] C05 — P1 — Calendar notification meeting
- [ ] C06 — P1 — Academic crawler
- [ ] C07 — P0 — Deployment load cost

Shared services live in [src/](src/). The Dockerfile, Compose files, package manifest/lockfile, migrations, tests and smoke script run from this directory. C01 raw evidence lives in [experiments/C01/evidence/](experiments/C01/evidence/). [Operations](docs/C01-OPERATIONS.md) and [architecture](docs/ARCHITECTURE.md) describe the implementation.

Run commands from this directory. Node.js 24 and Docker Compose are required. The default project is documentassistant-c01; its fault-test project is documentassistant-c01-test. Ports default to 28080 (Gateway), 57432 (PostgreSQL), 57772 (AMQP), 17672 (RabbitMQ management), all loopback. Override them in a local .env; the example contains empty password placeholders that select disposable local defaults. These projects are separate from the standalone source stacks.

See [C01 reproduction commands](experiments/C01/README.md#reproduction-commands). Reports in [docs/](docs/) are drafts for a separate docs-branch PR as required by the workspace. Submit implementation PRs to poc. Formal report publication follows the separate docs workflow; use the reviewed implementation commit and evidence links in that submission.
