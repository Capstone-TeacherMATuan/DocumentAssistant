import { readFile, writeFile, readdir, mkdir } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';

export const root = 'evidence/reverification-20261222';
export const project = 'c01-reverify-20261222';
await mkdir(root, { recursive: true });
const hash = async path => createHash('sha256').update(await readFile(path)).digest('hex');
const protectedFiles = [
  ...(await readdir('src')).map(name => `src/${name}`),
  ...(await readdir('tests')).map(name => `tests/${name}`),
  ...(await readdir('migrations')).map(name => `migrations/${name}`),
  'compose.yaml', 'compose.test.yaml', '.env.example', 'Dockerfile',
  'package.json', 'package-lock.json', 'tsconfig.json', 'vitest.config.ts',
  'README.md', 'docs/C01-REPORT.md',
];
const files = Object.fromEntries(await Promise.all(protectedFiles.map(async path => [path, await hash(path)])));
const containers = JSON.parse(execFileSync('docker', ['ps','-a','--format','json'], { encoding: 'utf8' }).trim().split('\n').map(s => s.trim()).filter(Boolean).map(s => JSON.parse(s)).length ? JSON.stringify(execFileSync('docker', ['ps','-a','--format','json'], { encoding: 'utf8' }).trim().split('\n').filter(Boolean).map(s=>JSON.parse(s))) : '[]');
const existing = [];
for (const c of containers) {
  if (c.Names.startsWith(project)) throw new Error('Verification project already exists; refusing to reuse it');
  const data = JSON.parse(execFileSync('docker', ['inspect','--format', '{{json .}}', c.ID], { encoding: 'utf8' }));
  existing.push({ id: data.Id, name: data.Name, imageId: data.Image, startedAt: data.State.StartedAt, running: data.State.Running, restartCount: data.RestartCount, composeProject: data.Config.Labels?.['com.docker.compose.project'], mounts: data.Mounts.map(m=>({ type: m.Type, name: m.Name, destination: m.Destination })) });
}
await writeFile(`${root}/baseline.json`, JSON.stringify({ recordedAt: new Date().toISOString(), protectedFiles: files, containers: existing, volumes: execFileSync('docker',['volume','ls','--format','{{.Name}}'],{encoding:'utf8'}).trim().split('\n') }, null, 2));
await writeFile(`${root}/compose.override.yaml`, `services:
  postgres:
    ports: !override ["127.0.0.1:56432:5432"]
  rabbitmq:
    ports: !override ["127.0.0.1:56772:5672", "127.0.0.1:16672:15672"]
  gateway:
    ports: !override ["127.0.0.1:18080:3000"]
`);
let suite = await readFile('tests/integration.test.ts', 'utf8');
suite = suite.replace("const composeArgs = ['compose', '-p', 'c01-test', '-f', 'compose.yaml', '-f', 'compose.test.yaml'];", `const composeArgs = ['compose', '-p', '${project}', '-f', 'compose.yaml', '-f', 'compose.test.yaml', '-f', '${root}/compose.override.yaml'];`);
suite = suite.replace("'evidence/integration-results.json'", `'${root}/existing-integration-results.json'`).replace("'evidence/recovery.log'", `'${root}/existing-recovery.log'`);
await writeFile(`${root}/existing.integration.test.ts`, suite);
await writeFile(`${root}/adaptations.json`, JSON.stringify({ project, overrides: `${root}/compose.override.yaml`, changes: ['Compose project name and extra isolated-port override only', 'Evidence destinations only'], originalTestHash: files['tests/integration.test.ts'], copiedTestHash: await hash(`${root}/existing.integration.test.ts`) },null,2));
console.log(`Baseline captured. Isolated verification project: ${project}.`);
