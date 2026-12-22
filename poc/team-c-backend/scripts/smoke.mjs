import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { mkdir, writeFile } from 'node:fs/promises';
import { setTimeout as delay } from 'node:timers/promises';

const base = process.env.TEST_API_URL ?? 'http://localhost:28080';
const trace = 'default-smoke-' + randomUUID();
const headers = { 'content-type': 'application/json', 'idempotency-key': randomUUID(), 'x-correlation-id': trace };
assert.equal((await fetch(`${base}/ready`)).status, 200);
const response = await fetch(`${base}/api/documents/process`, { method: 'POST', headers, body: JSON.stringify({ name: 'default.txt', text: 'Default environment works' }) });
assert.equal(response.status, 202);
assert.equal(response.headers.get('x-correlation-id'), trace);
const accepted = await response.json();
let job;
for (let n = 0; n < 100; n++) {
  job = await (await fetch(`${base}/api/jobs/${accepted.jobId}`)).json();
  if (job.status === 'completed') break;
  await delay(200);
}
assert.equal(job.status, 'completed');
const result = await (await fetch(`${base}/api/jobs/${accepted.jobId}/result`)).json();
assert.equal(result.result.words, 3);
const hook = await fetch(`${base}/api/documents/process`, { method: 'POST', headers: { ...headers, 'idempotency-key': randomUUID() }, body: JSON.stringify({ name: 'forbidden.txt', text: 'x', testHook: 'fail' }) });
assert.equal(hook.status, 400);
const error = await hook.json();
assert.equal(error.error.code, 'TEST_HOOK_DISABLED');
await mkdir('experiments/C01/evidence/integrated', { recursive: true });
await writeFile('experiments/C01/evidence/integrated/default-smoke.json', JSON.stringify({ recordedAt: new Date().toISOString(), ready: true, accepted, job, result, disabledHookError: error }, null, 2));
console.log('Default Compose smoke passed: processing, tracing and disabled test hooks.');
