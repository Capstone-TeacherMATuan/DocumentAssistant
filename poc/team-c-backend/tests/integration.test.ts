import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { randomUUID } from 'node:crypto';
import { mkdir, writeFile } from 'node:fs/promises';
import { setTimeout as delay } from 'node:timers/promises';
import pg from 'pg';
import amqp from 'amqplib';

const exec = promisify(execFile);
const base = process.env.TEST_API_URL ?? 'http://localhost:28080';
const pool = new pg.Pool({ connectionString: process.env.TEST_DATABASE_URL ?? 'postgres://c01:c01-local-only@localhost:57432/c01', connectionTimeoutMillis: 3000 });
pool.on('error', () => {}); // PostgreSQL restart deliberately invalidates pooled connections.
const composeArgs = ['compose', '-p', process.env.C01_TEST_PROJECT ?? 'documentassistant-c01-test', '-f', 'compose.yaml', '-f', 'compose.test.yaml'];
if (process.env.C01_COMPOSE_OVERRIDE) composeArgs.push('-f', process.env.C01_COMPOSE_OVERRIDE);
const evidenceDir = process.env.C01_EVIDENCE_DIR ?? 'experiments/C01/evidence/integrated';
const records: object[] = [];
async function compose(...args: string[]) {
  return exec('docker', [...composeArgs, ...args], { timeout: 180000, maxBuffer: 8 * 1024 * 1024 });
}
async function until<T>(fn: () => Promise<T>, accepts: (value: T) => boolean, timeout = 60000): Promise<T> {
  const end = Date.now() + timeout;
  let last: unknown;
  while (Date.now() < end) {
    try { const value = await fn(); if (accepts(value)) return value; last = value; } catch (err) { last = String(err); }
    await delay(200);
  }
  throw new Error(`Condition timed out: ${JSON.stringify(last)}`);
}
async function submit(testHook?: string, delayMs?: number, key = randomUUID(), trace = 'test-' + randomUUID()) {
  const response = await fetch(`${base}/api/documents/process`, {
    method: 'POST', headers: { 'content-type': 'application/json', 'idempotency-key': key, 'x-correlation-id': trace },
    body: JSON.stringify({ name: 'acceptance.txt', text: 'Document Assistant\nreliable processing', ...(testHook ? { testHook } : {}), ...(delayMs !== undefined ? { delayMs } : {}) }),
  });
  expect(response.status).toBe(202);
  expect(response.headers.get('x-correlation-id')).toBe(trace);
  const body = await response.json() as { jobId: string; correlationId: string };
  return { ...body, key, trace };
}
async function completed(id: string, status = 'completed') {
  return until(async () => (await pool.query('SELECT * FROM jobs WHERE id=$1', [id])).rows[0], j => j?.status === status);
}
async function event(id: string, kind: string) {
  return until(async () => (await pool.query('SELECT * FROM events WHERE job_id=$1 AND kind=$2', [id, kind])).rows, rows => rows.length > 0);
}
async function capture(label: string, id: string) {
  const [jobs, events, results, attempts, outbox] = await Promise.all(['jobs','events','results','attempts','outbox'].map(table => pool.query(`SELECT * FROM ${table} WHERE ${table === 'jobs' ? 'id' : 'job_id'}=$1`, [id])));
  records.push({ label, job: jobs!.rows[0], events: events!.rows, resultCount: results!.rowCount, attempts: attempts!.rows, outbox: outbox!.rows });
}
describe.sequential('real PostgreSQL + RabbitMQ + service failure acceptance', () => {
  beforeAll(async () => {
    await until(async () => (await fetch(`${base}/ready`)).status, status => status === 200, 90000);
  }, 100000);
  afterAll(async () => {
    await compose('start', 'worker', 'document', 'postgres', 'rabbitmq').catch(() => {});
    await mkdir(evidenceDir, { recursive: true });
    await writeFile(evidenceDir + '/integration-results.json', JSON.stringify({ recordedAt: new Date().toISOString(), records }, null, 2));
    const logs = await compose('logs', '--no-color', '--timestamps').catch(() => ({ stdout: 'Could not collect logs', stderr: '' }));
    await writeFile(evidenceDir + '/recovery.log', logs.stdout + logs.stderr);
    await pool.end();
  }, 60000);

  it('TC01/TC08 normal processing, gateway routing and end-to-end trace', async () => {
    const job = await submit();
    await completed(job.jobId);
    const status = await (await fetch(`${base}/api/jobs/${job.jobId}`)).json();
    expect(status.correlationId).toBe(job.trace);
    const result = await (await fetch(`${base}/api/jobs/${job.jobId}/result`)).json();
    expect(result.result.words).toBe(4);
    const events = await pool.query('SELECT DISTINCT correlation_id FROM events WHERE job_id=$1', [job.jobId]);
    expect(events.rows).toEqual([{ correlation_id: job.trace }]);
    await capture('normal_and_trace', job.jobId);
  });

  it('TC03 concurrent idempotency and conflicting reuse', async () => {
    const key = randomUUID();
    const jobs = await Promise.all(Array.from({ length: 8 }, () => submit(undefined, undefined, key)));
    expect(new Set(jobs.map(j => j.jobId)).size).toBe(1);
    const response = await fetch(`${base}/api/documents/process`, { method: 'POST', headers: { 'content-type': 'application/json', 'idempotency-key': key }, body: JSON.stringify({ name: 'different', text: 'changed' }) });
    expect(response.status).toBe(409);
    await completed(jobs[0]!.jobId);
    await capture('request_idempotency', jobs[0]!.jobId);
  });

  it('TC03 duplicate broker delivery suppresses business side effects', async () => {
    const job = await submit(); await completed(job.jobId);
    const conn = await amqp.connect(process.env.TEST_AMQP_URL ?? 'amqp://c01:c01-local-only@localhost:57772');
    try {
      const ch = await conn.createConfirmChannel();
      ch.sendToQueue('c01.work', Buffer.from(JSON.stringify({ jobId: job.jobId, correlationId: job.trace, generation: 0 })), { persistent: true });
      await ch.waitForConfirms();
    } finally { await conn.close(); }
    await event(job.jobId, 'duplicate_suppressed');
    expect((await pool.query('SELECT count(*)::int AS n FROM results WHERE job_id=$1', [job.jobId])).rows[0].n).toBe(1);
    expect((await completed(job.jobId)).attempts).toBe(1);
    await capture('duplicate_delivery', job.jobId);
  });

  it('TC02 crash before result commit redelivers and recovers', async () => {
    const job = await submit('crash-before-commit');
    const final = await completed(job.jobId);
    expect(final.attempts).toBe(2);
    const deliveries = await pool.query("SELECT details FROM events WHERE job_id=$1 AND kind='delivery'", [job.jobId]);
    expect(deliveries.rows.some(r => r.details.redelivered)).toBe(true);
    await capture('crash_before_commit', job.jobId);
  }, 90000);

  it('TC02/TC03 crash after commit before ACK suppresses redelivery', async () => {
    const job = await submit('crash-after-commit');
    await event(job.jobId, 'duplicate_suppressed');
    expect((await completed(job.jobId)).attempts).toBe(1);
    expect((await pool.query('SELECT count(*)::int AS n FROM results WHERE job_id=$1', [job.jobId])).rows[0].n).toBe(1);
    const deliveries = await pool.query("SELECT details FROM events WHERE job_id=$1 AND kind='delivery'", [job.jobId]);
    expect(deliveries.rows.some(r => r.details.redelivered)).toBe(true);
    await capture('crash_after_commit_before_ack', job.jobId);
  }, 90000);

  it('TC04 timeout cancels processing and retries only to the limit', async () => {
    const job = await submit('timeout');
    const final = await completed(job.jobId, 'failed');
    expect(final.attempts).toBe(final.max_attempts);
    expect((await pool.query('SELECT * FROM results WHERE job_id=$1', [job.jobId])).rowCount).toBe(0);
    await capture('timeout', job.jobId);
  });

  it('TC05/TC06 repeated failures stop at limit and reach actual DLQ', async () => {
    const job = await submit('fail');
    const final = await completed(job.jobId, 'failed');
    expect(final.attempts).toBe(3);
    const timing = await pool.query(`SELECT a.number, a.started_at >= o.available_at AS respected_delay
      FROM attempts a JOIN outbox o ON o.event_key = a.job_id::text || ':' || (a.number-1)::text
      WHERE a.job_id=$1 AND a.number>1`, [job.jobId]);
    expect(timing.rows).toHaveLength(2);
    expect(timing.rows.every(r => r.respected_delay)).toBe(true);
    await until(async () => (await pool.query("SELECT published_at FROM outbox WHERE job_id=$1 AND destination='c01.dlq'", [job.jobId])).rows[0], row => !!row?.published_at);
    const conn = await amqp.connect(process.env.TEST_AMQP_URL ?? 'amqp://c01:c01-local-only@localhost:57772');
    try {
      const ch = await conn.createChannel();
      let matched = false;
      for (let n = 0; n < 100; n++) {
        const msg = await ch.get('c01.dlq', { noAck: false });
        if (!msg) break;
        const body = JSON.parse(msg.content.toString());
        if (body.jobId === job.jobId) {
          expect(body.exhausted).toBe(true); expect(body.attempt).toBe(3);
          expect(body.correlationId).toBe(job.trace); matched = true;
          records.push({ label: 'actual_dlq_message', body, persistent: msg.properties.deliveryMode });
        }
        // Leave every DLQ message intact for independent review on connection close.
      }
      expect(matched).toBe(true);
    } finally { await conn.close(); }
    await delay(1200);
    expect((await completed(job.jobId, 'failed')).attempts).toBe(3);
    await capture('retry_exhaustion_dlq', job.jobId);
  });

  it('TC02/TC07 external SIGKILL during processing recovers after worker restart', async () => {
    const job = await submit('delay', 1500);
    await event(job.jobId, 'processing_started');
    await compose('kill', '-s', 'SIGKILL', 'worker');
    await compose('start', 'worker');
    expect((await completed(job.jobId)).attempts).toBe(2);
    const deliveries = await pool.query("SELECT details FROM events WHERE job_id=$1 AND kind='delivery'", [job.jobId]);
    expect(deliveries.rows.some(r => r.details.redelivered)).toBe(true);
    await capture('external_worker_kill', job.jobId);
  }, 90000);

  it('TC07 durable queued job survives RabbitMQ and Document Service restart', async () => {
    await compose('stop', 'worker');
    const job = await submit();
    await until(async () => (await pool.query('SELECT published_at FROM outbox WHERE job_id=$1', [job.jobId])).rows[0], row => !!row?.published_at);
    await compose('restart', 'rabbitmq', 'document');
    await until(async () => (await fetch(`${base}/ready`)).status, s => s === 200, 90000);
    // Also verify replacement of the container, retaining the named volume
    // and stable RabbitMQ node identity, before allowing consumption.
    await compose('up', '-d', '--no-deps', '--force-recreate', 'rabbitmq');
    await until(async () => (await fetch(`${base}/ready`)).status, s => s === 200, 90000);
    await compose('start', 'worker');
    await completed(job.jobId);
    await capture('broker_and_service_restart', job.jobId);
  }, 180000);

  it('TC07 PostgreSQL restart retains pending job and outbox', async () => {
    await compose('stop', 'worker', 'rabbitmq');
    // Submission remains durable even with broker offline; readiness is degraded.
    const job = await submit();
    await compose('restart', 'postgres', 'document');
    await compose('start', 'rabbitmq', 'worker');
    await completed(job.jobId);
    await capture('postgres_and_unpublished_outbox_restart', job.jobId);
  }, 180000);

  it('validates API errors and serves OpenAPI', async () => {
    expect((await fetch(`${base}/api/jobs/not-a-uuid`)).status).toBe(400);
    expect((await fetch(`${base}/api/jobs/${randomUUID()}`)).status).toBe(404);
    expect((await fetch(`${base}/api/documents/process`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{}' })).status).toBe(400);
    expect((await fetch(`${base}/openapi.json`)).status).toBe(200);
  });
});
