import path from 'node:path';
export const runId = process.env.C01_RUN_ID ?? '20261222-nack-fix-075017-run3';
if (!/^[a-z0-9][a-z0-9-]{0,50}$/.test(runId)) throw new Error('Invalid C01_RUN_ID');
export const root = 'experiments/C01/evidence/target-' + runId;
export const project = 'documentassistant-c01-verify-' + runId;
export const base = 'http://localhost:38080';
export const override = root + '/compose.override.yaml';
export const composeArgs = ['compose', '-p', project, '-f', 'compose.yaml', '-f', 'compose.test.yaml', '-f', override];
export const testEnv = { ...process.env, POSTGRES_PASSWORD: '', RABBITMQ_PASSWORD: '', TEST_API_URL: base, TEST_DATABASE_URL: 'postgres://c01:c01-local-only@localhost:38432/c01', TEST_AMQP_URL: 'amqp://c01:c01-local-only@localhost:38772', C01_TEST_PROJECT: project, C01_COMPOSE_OVERRIDE: override, C01_EVIDENCE_DIR: root };
export function assertWorkspace() {
  if (path.resolve('.').replaceAll('\\', '/').endsWith('/poc/team-c-backend') === false) throw new Error('Run from poc/team-c-backend');
}
