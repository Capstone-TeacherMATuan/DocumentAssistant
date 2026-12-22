> Current update — 22 December 2026: the immediate NACK lock-contention loop is fixed with bounded delayed outbox retries and durable parking. Target-only verification passed 8 units, 19 integrations and 14 independent probes. See [the measured fix report](C01-NACK-FIX-REPORT.md). The text below records the earlier pre-fix integration/consolidation/source results; its unresolved finding is historical. Production/SLO and external-contract acceptance remain unverified.

# Final C01 consolidation and target-only verification

Completed 22 December 2026 on poc-team-c; no commits, pushes, merges or repository deletion. All changes remain unstaged. C02–C07 and source files were not modified.

## Completeness

All 70 relevant source files are accounted for in [the complete transfer map](C01-CONSOLIDATION-INVENTORY.md) and [machine-readable inventory](../experiments/C01/evidence/consolidation-source-inventory.json). Forty-five original documentation/evidence files were archived byte for byte under experiments/C01/evidence/source-final-20261222, including all 27 files in the latest verification directory. The unchanged source implementation remains represented by the existing target implementation and its documented integration adaptations. The final source snapshot contains all 14 independent probe records, full logs, environment/safety metadata, command captures, preliminary failures, copied integration harness, setup/finalize/probe utilities and the latest report. Earlier partial/sanitized source and integrated-target evidence were retained unchanged.

Excluded: source .git metadata (no commits), node_modules, 15 generated dist paths, and any .env/real credential file (none found). These exclusions do not remove unique implementation or evidence. Full relevant local build/stop outputs are included as historical evidence.

## Actual target verification

The fresh run [target-20261222-consolidation-02](../experiments/C01/evidence/target-20261222-consolidation-02/) executed entirely from this target directory. Commands/exit statuses are in [commands.json](../experiments/C01/evidence/target-20261222-consolidation-02/commands.json).

| Check | Result |
|---|---|
| npm ci --no-audit --no-fund | PASS |
| npm run build | PASS |
| npm test | PASS — 7/7 assertions |
| npm run test:integration | PASS — 11/11 assertions |
| Base and isolated test Compose config | PASS |
| Docker image build | PASS |
| Independent real Docker/SQL/AMQP probes | PASS — 14/14 specific probes |
| Post-test health | Gateway, Document, Worker, PostgreSQL and RabbitMQ all healthy |
| Protected source/config/test hashes during run | PASS — 24 target files unchanged |
| Existing source/default/prior-test C01 containers | Unchanged identities, start times, restart counters and running states |
| Volumes | All baseline volumes retained; no deletion |

Independent target probe interval: 2026-12-22T07:31:28.096Z through 2026-12-22T07:34:11.774Z UTC (Asia/Saigon is UTC+7). Fresh run output is separate from all historical source evidence. The first consolidation attempt was BLOCKED by Windows-reserved AMQP port 58772 after install/build/unit/config/image checks passed. Its failed startup and successful stop are retained in target-20261222-consolidation-01. The successful retry uses 38080/38432/38772/38672, all loopback, in a new project. Both newly created run projects were stopped; all containers and volumes remain.

## Open NACK/requeue issue

Status: **ISSUE FOUND; universal bounded-requeue criterion FAIL; unresolved.** Target I10 observed deliveryCount=6 while attempts=0 and results=0 under a held advisory lock. Unlock completed one attempt with exactly one result. This passes I10's recovery assertions but fails a finite all-cause requeue guarantee. Worker source is byte-identical to the source; no processing/retry/NACK policy was changed. [Measured target issue](../experiments/C01/evidence/target-20261222-consolidation-02/known-nack-issue.json), [historical report](C01-RE-VERIFICATION-REPORT.md).

NOT VERIFIED: production compliance, FR/NFR/SLO acceptance, unavailable B01/A01/B03 contracts, unexercised relay/DB commit ambiguity, host/disk loss and multi-node failover. There is no unconditional reliability sign-off.

## Reproduction and source-removal assessment

[Target-only harness](../experiments/C01/verification/README.md): node experiments/C01/verification/run.mjs from poc/team-c-backend. Choose a fresh C01_RUN_ID for another run. Source paths are absent from active service/test/verification scripts. Archived original logs/reports intentionally retain historical absolute strings; those are provenance, not read/build dependencies. The original source scripts remain archived and are not the supported target entry point.

No necessary source artifact or target verification is missing after consolidation. For C01 completeness and reproducibility, the standalone source folder can be archived or removed without being a runtime dependency. Since this task leaves the target changes unstaged and uncommitted, preserve them in a reviewed commit or durable backup before permanent source removal. Neither repository was deleted. Formal report submission still follows the separate docs workflow after the user commits the implementation and supplies its reference.

The [evidence manifest](../experiments/C01/evidence/manifest.md) records each artifact's purpose, origin, date, scenario, status and SHA-256. Regenerate it from target only with node experiments/C01/verification/audit.mjs after intentional evidence changes.
