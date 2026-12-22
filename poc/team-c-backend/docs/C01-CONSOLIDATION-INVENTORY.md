# C01 consolidation inventory

Every source file outside .git, node_modules and dist is accounted for below. SHA-256 source and destination checksums are in [the machine-readable inventory](../experiments/C01/evidence/consolidation-source-inventory.json). Raw historical files are byte-identical; existing target adaptations are retained.

| Source-relative file | Target-relative destination | Treatment |
|---|---|---|
| `.dockerignore` | `.dockerignore` | existing integrated implementation with documented path/configuration adaptations |
| `.env.example` | `.env.example` | existing integrated implementation with documented path/configuration adaptations |
| `.gitignore` | `.gitignore` | existing integrated implementation with documented path/configuration adaptations |
| `compose.test.yaml` | `compose.test.yaml` | existing integrated implementation with documented path/configuration adaptations |
| `compose.yaml` | `compose.yaml` | existing integrated implementation with documented path/configuration adaptations |
| `Dockerfile` | `Dockerfile` | existing integrated implementation with documented path/configuration adaptations |
| `package-lock.json` | `package-lock.json` | existing integrated implementation with documented path/configuration adaptations |
| `package.json` | `package.json` | existing integrated implementation with documented path/configuration adaptations |
| `README.md` | `experiments/C01/evidence/source-final-20261222/README.md` | byte-identical final source snapshot |
| `tsconfig.json` | `tsconfig.json` | existing integrated implementation with documented path/configuration adaptations |
| `vitest.config.ts` | `vitest.config.ts` | existing integrated implementation with documented path/configuration adaptations |
| `tests/integration.test.ts` | `tests/integration.test.ts` | existing integrated implementation with documented path/configuration adaptations |
| `tests/unit.test.ts` | `tests/unit.test.ts` | existing integrated implementation with documented path/configuration adaptations |
| `src/broker.ts` | `src/broker.ts` | existing integrated implementation with documented path/configuration adaptations |
| `src/config.ts` | `src/config.ts` | existing integrated implementation with documented path/configuration adaptations |
| `src/db.ts` | `src/db.ts` | existing integrated implementation with documented path/configuration adaptations |
| `src/document.ts` | `src/document.ts` | existing integrated implementation with documented path/configuration adaptations |
| `src/gateway.ts` | `src/gateway.ts` | existing integrated implementation with documented path/configuration adaptations |
| `src/http.ts` | `src/http.ts` | existing integrated implementation with documented path/configuration adaptations |
| `src/migrate.ts` | `src/migrate.ts` | existing integrated implementation with documented path/configuration adaptations |
| `src/openapi.ts` | `src/openapi.ts` | existing integrated implementation with documented path/configuration adaptations |
| `src/outbox.ts` | `src/outbox.ts` | existing integrated implementation with documented path/configuration adaptations |
| `src/processing.ts` | `src/processing.ts` | existing integrated implementation with documented path/configuration adaptations |
| `src/worker.ts` | `src/worker.ts` | existing integrated implementation with documented path/configuration adaptations |
| `scripts/smoke.mjs` | `scripts/smoke.mjs` | existing integrated implementation with documented path/configuration adaptations |
| `migrations/001_initial.sql` | `migrations/001_initial.sql` | existing integrated implementation with documented path/configuration adaptations |
| `evidence/build-console.txt` | `experiments/C01/evidence/source-final-20261222/evidence/build-console.txt` | byte-identical final source snapshot |
| `evidence/default-containers.json` | `experiments/C01/evidence/source-final-20261222/evidence/default-containers.json` | byte-identical final source snapshot |
| `evidence/default-smoke.json` | `experiments/C01/evidence/source-final-20261222/evidence/default-smoke.json` | byte-identical final source snapshot |
| `evidence/default-startup.txt` | `experiments/C01/evidence/source-final-20261222/evidence/default-startup.txt` | byte-identical final source snapshot |
| `evidence/dependency-audit.json` | `experiments/C01/evidence/source-final-20261222/evidence/dependency-audit.json` | byte-identical final source snapshot |
| `evidence/integration-console.txt` | `experiments/C01/evidence/source-final-20261222/evidence/integration-console.txt` | byte-identical final source snapshot |
| `evidence/integration-results.json` | `experiments/C01/evidence/source-final-20261222/evidence/integration-results.json` | byte-identical final source snapshot |
| `evidence/local-build.txt` | `experiments/C01/evidence/source-final-20261222/evidence/local-build.txt` | byte-identical final source snapshot |
| `evidence/local-stop.txt` | `experiments/C01/evidence/source-final-20261222/evidence/local-stop.txt` | byte-identical final source snapshot |
| `evidence/recovery.log` | `experiments/C01/evidence/source-final-20261222/evidence/recovery.log` | byte-identical final source snapshot |
| `evidence/unit-console.txt` | `experiments/C01/evidence/source-final-20261222/evidence/unit-console.txt` | byte-identical final source snapshot |
| `evidence/vitest-integration.json` | `experiments/C01/evidence/source-final-20261222/evidence/vitest-integration.json` | byte-identical final source snapshot |
| `evidence/vitest-unit.json` | `experiments/C01/evidence/source-final-20261222/evidence/vitest-unit.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/adaptations.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/adaptations.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/baseline.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/baseline.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/build.txt` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/build.txt` | byte-identical final source snapshot |
| `evidence/reverification-20261222/compose.override.yaml` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/compose.override.yaml` | byte-identical final source snapshot |
| `evidence/reverification-20261222/correlated-log-excerpts.txt` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/correlated-log-excerpts.txt` | byte-identical final source snapshot |
| `evidence/reverification-20261222/environment.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/environment.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/existing-console.txt` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/existing-console.txt` | byte-identical final source snapshot |
| `evidence/reverification-20261222/existing-integration-results.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/existing-integration-results.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/existing-recovery.log` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/existing-recovery.log` | byte-identical final source snapshot |
| `evidence/reverification-20261222/existing-vitest.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/existing-vitest.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/existing.integration.test.ts` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/existing.integration.test.ts` | byte-identical final source snapshot |
| `evidence/reverification-20261222/finalize.mjs` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/finalize.mjs` | byte-identical final source snapshot |
| `evidence/reverification-20261222/first-probe-commands.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/first-probe-commands.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/first-probe-observations.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/first-probe-observations.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/independent-commands.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/independent-commands.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/independent-console.txt` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/independent-console.txt` | byte-identical final source snapshot |
| `evidence/reverification-20261222/independent-probes.mjs` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/independent-probes.mjs` | byte-identical final source snapshot |
| `evidence/reverification-20261222/independent-recovery.log` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/independent-recovery.log` | byte-identical final source snapshot |
| `evidence/reverification-20261222/independent-results.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/independent-results.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/interrupted-probe-recovered.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/interrupted-probe-recovered.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/probe-lib.mjs` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/probe-lib.mjs` | byte-identical final source snapshot |
| `evidence/reverification-20261222/recover-interrupted-probe.mjs` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/recover-interrupted-probe.mjs` | byte-identical final source snapshot |
| `evidence/reverification-20261222/safety-and-cleanup.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/safety-and-cleanup.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/setup.mjs` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/setup.mjs` | byte-identical final source snapshot |
| `evidence/reverification-20261222/startup.txt` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/startup.txt` | byte-identical final source snapshot |
| `evidence/reverification-20261222/summary.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/summary.json` | byte-identical final source snapshot |
| `evidence/reverification-20261222/unit.json` | `experiments/C01/evidence/source-final-20261222/evidence/reverification-20261222/unit.json` | byte-identical final source snapshot |
| `docs/ARCHITECTURE.md` | `experiments/C01/evidence/source-final-20261222/docs/ARCHITECTURE.md` | byte-identical final source snapshot |
| `docs/C01-RE-VERIFICATION-REPORT.md` | `experiments/C01/evidence/source-final-20261222/docs/C01-RE-VERIFICATION-REPORT.md` | byte-identical final source snapshot |
| `docs/C01-REPORT.md` | `experiments/C01/evidence/source-final-20261222/docs/C01-REPORT.md` | byte-identical final source snapshot |
| `docs/IMPLEMENTATION-LOG.md` | `experiments/C01/evidence/source-final-20261222/docs/IMPLEMENTATION-LOG.md` | byte-identical final source snapshot |

Excluded: .git metadata, node_modules, generated dist output; no .env was found or copied. All source evidence files, including previously excluded local-build/local-stop logs, initial failed probes, command captures, safety inventories and every latest verification script, are now retained. These logs establish original build/cleanup provenance and are not scratch files needed at runtime.

New runnable harness: experiments/C01/verification/{config,setup,probe-lib,independent-probes,recover-interrupted-probe,run,finalize}.mjs and README.md. The original finalize/setup/copy of integration tests are preserved in the historical snapshot. Source worker code, processing policy and NACK/requeue behavior were not changed.

The earlier integrated/ and source/ evidence directories were retained unchanged. source-final-20261222 contains the completed historical source run, including all 14 probes; target-20261222-consolidation-01 retains the Windows reserved-port startup blocker; target-20261222-consolidation-02 is the fresh target-only rerun. Their results must not be merged into one run.
