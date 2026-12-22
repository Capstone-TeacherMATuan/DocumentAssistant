> Current C01 update: bounded contention retries and durable parking are implemented and verified (8 units, 19 integrations, 14 independent probes). See [the fix report](docs/C01-NACK-FIX-REPORT.md). Earlier unresolved-finding text below is historical; full production compliance remains unverified.

> Consolidation update: **ISSUE FOUND — unresolved lock-contention NACK/requeue can repeat without consuming processing attempts.** Passing local suites do not establish full reliability compliance. See [current C01 evidence and status](experiments/C01/README.md). Earlier inventory/exclusion notes below describe the initial integration; the final consolidation now preserves the complete source evidence and verification harness.

# Technical feasibility report

## Requirements and scope

C01 (S002-04) demonstrates local asynchronous inline-text metadata jobs and backend recovery. Referenced FR2-D03-05, FR2-D07-21, FR2-D02-22, NFR-01, NFR-02, NFR-12, NFR-20 and SLO-41 remain pending definition and acceptance mapping; the shared requirement register has no populated rows. C02–C07 are outside this update.

## Alternatives and selection

Retain the source's Node.js 24/TypeScript/Express services, PostgreSQL 17/Drizzle and RabbitMQ 4.2 quorum queues. Transactional outbox closes the job-acceptance/publish gap; durable attempt scheduling and unique result keys support at-least-once delivery with idempotent DB effects. Shared PostgreSQL ownership is an explicit PoC tradeoff pending service contracts.

## Experiment results and evidence links

On 22 December 2026, the integrated target passed lockfile installation, strict TypeScript compilation, **7 unit tests and 11 real-container integration tests**. The integration suite reran the existing assertions and reported 63.92 seconds; this duration is not an SLO or throughput benchmark. Default-mode smoke separately verified processing, correlation and rejection of enabled fault fields. Both default and test stack inventories showed all five services healthy. Build and both Compose config validations passed; both new projects were stopped with volumes retained.

[C01 experiment](experiments/C01/README.md) contains commands, scenario outcomes and full limitations. [Runner results](experiments/C01/evidence/integrated/integration.json), [per-job records](experiments/C01/evidence/integrated/integration-results.json), [service recovery logs](experiments/C01/evidence/integrated/recovery.log) and [default smoke](experiments/C01/evidence/integrated/default-smoke.json) support these current target observations.

The source's original automated output and earlier independent probes are retained under [historical source evidence](experiments/C01/evidence/source/). They are historical evidence, not independent reruns on this target. No current target claim relies solely on the earlier probes. [Source hashes and copy map](experiments/C01/evidence/source-manifest.json) identify the source snapshot because its branch has no commits.

## Limitations and risks

B01/A01/B03 have only unstarted templates and no official contracts. External integration, FR/NFR acceptance, SLOs, performance, multi-node failover and disk-loss tolerance are unverified. No auth, tenant isolation, TLS, retention/quotas or production deployment is provided. Single-node queues/shared DB and bounded text processing limit extrapolation. Correlation IDs do not implement full distributed trace spans. See C01 for timeout, remote-side-effect and repeat-run DLQ limitations.

## Proposed architecture

Gateway validates and routes HTTP; Document commits job + outbox and relays confirmed messages; Worker reserves finite attempts under a per-job DB lock and atomically commits result/status or retry/DLQ intent before ACK. [Architecture diagrams](docs/ARCHITECTURE.md) describe recovery branches. Sources remain in src/, raw evidence in experiments/C01/.

## Effort and cost

Planning estimate: 3–5 engineer-days implementation/review plus 1–2 days contract/environment integration; this is not a measured timesheet. Local hosting adds no fee beyond existing hardware/electricity/licensing. Illustrative assumed USD 0.04–0.08/hour × 730 hours is USD 29.20–58.40/month before storage, backup, network and operational labor. No provider quote or validated capacity is claimed.

## Feasibility decision per requirement

C01 is feasible for the tested local reliability scenarios: normal completion/tracing, concurrent request keys, broker duplicates, crashes before/after result commit, bounded timeouts/failures, DLQ, external SIGKILL and broker/Document/PostgreSQL recovery. Formal requirement IDs remain pending definitions; B01/A01/B03 compatibility and production feasibility require separate acceptance. C02–C07 decisions are unchanged and not evaluated here.

## References

- [C01 experiment and reproduction](experiments/C01/README.md)
- [Operations](docs/C01-OPERATIONS.md)
- [Technical report draft](docs/C01-REPORT.md): retain under docs/ and submit separately on the docs branch, as the workspace requires. Link the eventual implementation commit, evidence and Trello card before formal submission.
- [Integration review notes](docs/C01-INTEGRATION.md)

No commit or push was performed. This implementation working tree belongs on a PR targeting poc; the formal report must follow the separate docs workflow.

## C02 — Identity and multi-tenant ACL

C02 reuses C01 PostgreSQL/RabbitMQ/Worker behind a separately selected authenticated Gateway. Migration 003 adds local identities, sessions, memberships, expiring invitations, external identity links, safe audit and tenant-owned document/job mappings. [ACL matrix](docs/C02-ACL-MATRIX.md) defines provisional tenant-wide reads, member-owner mutation and admin controls; debt is simulated pending C03.

Executed final C02 verification: 3 unit tests and 66 integration groups passed, containing 72 distinct negative checks and 12 positive workflow groups; zero unauthorized successes. Swagger and required audit generation passed (131 audit rows). Explicit code/PKCE/state/nonce/signature/claim/account-linking behavior passed against a controlled local provider. Real Google, production controls/SLOs and A03/B04/C03 contracts remain NOT VERIFIED. C01 compatibility rerun passed 8 units, 19 integrations and all 14 independent probes, with zero failures; [raw summary](experiments/C01/evidence/target-20261222-c02-regression-104837/summary.json).

[Technical report](docs/C02-REPORT.md), [provider notes](docs/C02-PROVIDER-NOTES.md) and [C02 evidence](experiments/C02/README.md). This is local feasibility evidence, not a production security certification. Historical C01 evidence and C03–C07 implementation are preserved.
