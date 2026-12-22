import { randomUUID } from 'node:crypto';
import { z } from 'zod';
import { config, WORK } from './config.js';
import { db, sql, type Job } from './db.js';
import { appBase, errors, HttpError, log } from './http.js';
import { documentSchema, payloadHash } from './processing.js';
import { relayState, runRelay } from './outbox.js';

const app = appBase();
app.get('/ready', async (_req, res) => {
  await db.execute(sql`SELECT 1`);
  res.status(relayState.ready ? 200 : 503).json({ ready: relayState.ready });
});
app.post('/api/documents/process', async (req, res) => {
  const key = z.string().regex(/^[a-zA-Z0-9._:-]{1,128}$/).parse(req.header('idempotency-key'));
  const document = documentSchema.parse(req.body);
  if (!config.testHooks && (document.testHook !== undefined || document.delayMs !== undefined)) throw new HttpError(400, 'TEST_HOOK_DISABLED', 'Test hooks are disabled');
  const hash = payloadHash(document);
  const id = randomUUID();
  const trace = res.locals.correlationId as string;
  const job = await db.transaction(async tx => {
    const inserted = await tx.execute(sql`INSERT INTO jobs(id,idempotency_key,payload_hash,correlation_id,document,max_attempts)
      VALUES (${id},${key},${hash},${trace},${JSON.stringify(document)}::jsonb,${config.maxAttempts}) ON CONFLICT (idempotency_key) DO NOTHING RETURNING *`);
    if (!inserted.rowCount) {
      const existing = (await tx.execute(sql`SELECT * FROM jobs WHERE idempotency_key=${key}`)).rows[0] as Job;
      if (existing.payload_hash !== hash) throw new HttpError(409, 'IDEMPOTENCY_CONFLICT', 'Key already used with a different document');
      return existing;
    }
    await tx.execute(sql`INSERT INTO outbox(event_key,job_id,destination,payload)
      VALUES (${id + ':0'},${id},${WORK},${JSON.stringify({ jobId: id, correlationId: trace, generation: 0 })}::jsonb)`);
    await tx.execute(sql`INSERT INTO events(job_id,correlation_id,kind) VALUES (${id},${trace},'accepted')`);
    return inserted.rows[0] as Job;
  });
  res.status(202).location(`/api/jobs/${job.id}`).json({ jobId: job.id, status: job.status, correlationId: job.correlation_id });
});
app.get('/api/jobs/:jobId', async (req, res) => {
  const id = z.uuid().parse(req.params.jobId);
  const job = (await db.execute(sql`SELECT id AS "jobId",status,attempts,max_attempts AS "maxAttempts",last_error AS "lastError",correlation_id AS "correlationId",created_at AS "createdAt",updated_at AS "updatedAt" FROM jobs WHERE id=${id}`)).rows[0];
  if (!job) throw new HttpError(404, 'JOB_NOT_FOUND', 'Job not found');
  res.json(job);
});
app.get('/api/jobs/:jobId/result', async (req, res) => {
  const id = z.uuid().parse(req.params.jobId);
  const job = (await db.execute(sql`SELECT status FROM jobs WHERE id=${id}`)).rows[0];
  if (!job) throw new HttpError(404, 'JOB_NOT_FOUND', 'Job not found');
  if (job.status !== 'completed') throw new HttpError(409, 'RESULT_NOT_READY', 'Job has no completed result');
  const result = (await db.execute(sql`SELECT data FROM results WHERE job_id=${id}`)).rows[0];
  res.json({ jobId: id, result: result!.data });
});
errors(app);
app.listen(config.port, () => log.info({ port: config.port }, 'document listening'));
void runRelay();
