import { deferContention } from './contention.js';
import { once } from 'node:events';
import { setTimeout as delay } from 'node:timers/promises';
import { drizzle } from 'drizzle-orm/node-postgres';
import type { ConsumeMessage } from 'amqplib';
import { z } from 'zod';
import { config, WORK, DLQ } from './config.js';
import { pool, sql, type Job } from './db.js';
import { connectBroker, publish, type Broker } from './broker.js';
import { appBase, errors, log } from './http.js';
import { processDocument, retryDelay } from './processing.js';

let ready = false;
const app = appBase();
app.get('/ready', async (_req, res) => {
  await pool.query('SELECT 1');
  res.status(ready ? 200 : 503).json({ ready });
});
errors(app);
app.listen(config.port);
const envelope = z.object({ jobId: z.uuid(), correlationId: z.string().min(1).max(128), generation: z.number().int().nonnegative(), contentionVersion: z.number().int().nonnegative().optional() });

async function handle(broker: Broker, msg: ConsumeMessage) {
  let body: z.infer<typeof envelope>;
  try { body = envelope.parse(JSON.parse(msg.content.toString())); }
  catch {
    await publish(broker, DLQ, { reason: 'Invalid envelope', raw: msg.content.toString().slice(0, 2048) }, 'invalid:' + (msg.properties.messageId ?? 'unknown'), msg.properties.correlationId ?? 'unknown');
    broker.channel.ack(msg);
    return;
  }
  const client = await pool.connect();
  let locked = false;
  let destroyed = false;
  try {
    const lock = await client.query('SELECT pg_try_advisory_lock(hashtextextended($1,0)) AS locked', [body.jobId]);
    locked = Boolean(lock.rows[0].locked);
    if (!locked) {
      const disposition = await deferContention(client, body, msg.fields.redelivered);
      if (disposition.diagnosis) {
        await publish(broker, DLQ, { ...body, reason: disposition.diagnosis }, 'invalid:' + body.jobId, body.correlationId);
      }
      if (disposition.crashAfterCommit) process.exit(87); // Opt-in persisted-intent/pre-ACK fault.
      broker.channel.ack(msg); // Committed delayed intent / parking or confirmed diagnosis.
      return;
    }
    const store = drizzle(client);
    const job = (await store.execute(sql`SELECT * FROM jobs WHERE id=${body.jobId}`)).rows[0] as Job | undefined;
    if (!job) {
      await publish(broker, DLQ, { ...body, reason: 'Unknown job' }, 'unknown:' + body.jobId, body.correlationId);
      broker.channel.ack(msg); return;
    }
    const trace = job.correlation_id;
    const event = async (kind: string, details: unknown = {}) => {
      await store.execute(sql`INSERT INTO events(job_id,correlation_id,kind,details) VALUES (${job.id},${trace},${kind},${JSON.stringify(details)}::jsonb)`);
      log.info({ jobId: job.id, correlationId: trace, ...details as object }, kind);
    };
    await event('delivery', { redelivered: msg.fields.redelivered, generation: body.generation });
    if (job.status === 'completed' || job.status === 'failed' || body.generation < job.attempts && job.status === 'pending') {
      await event('duplicate_suppressed', { status: job.status });
      broker.channel.ack(msg); return;
    }
    if (body.generation > job.attempts) {
      await publish(broker, DLQ, { ...body, reason: 'Future generation envelope' }, 'invalid-generation:' + job.id, trace);
      broker.channel.ack(msg); return;
    }
    const fail = async (attempt: number, reason: string) => {
      const exhausted = attempt >= job.max_attempts;
      const backoff = exhausted ? 0 : retryDelay(attempt, config.retryBaseMs);
      await store.transaction(async tx => {
        await tx.execute(sql`UPDATE attempts SET error=${reason},finished_at=now() WHERE job_id=${job.id} AND number=${attempt}`);
        await tx.execute(sql`UPDATE jobs SET status=${exhausted ? 'failed' : 'pending'},last_error=${reason},updated_at=now() WHERE id=${job.id}`);
        await tx.execute(sql`INSERT INTO outbox(event_key,job_id,destination,payload,available_at)
          VALUES (${job.id + ':' + attempt},${job.id},${exhausted ? DLQ : WORK},
          ${JSON.stringify({ jobId: job.id, correlationId: trace, generation: attempt, attempt, reason, exhausted })}::jsonb,
          now() + ${backoff} * interval '1 millisecond') ON CONFLICT (event_key) DO NOTHING`);
      });
      await event(exhausted ? 'retry_exhausted' : 'retry_scheduled', { attempt, reason, backoff });
    };
    // A prior process died with a committed attempt reservation. Charge that
    // interrupted attempt to the finite budget and schedule the next generation.
    if (job.status === 'processing') {
      await fail(job.attempts, 'Previous worker interrupted before result commit');
      broker.channel.ack(msg); return;
    }
    const attempt = job.attempts + 1;
    if (attempt > job.max_attempts) throw new Error('Attempt invariant violated');
    await store.transaction(async tx => {
      await tx.execute(sql`UPDATE jobs SET status='processing',attempts=${attempt},updated_at=now() WHERE id=${job.id}`);
      await tx.execute(sql`INSERT INTO attempts(job_id,number) VALUES (${job.id},${attempt})`);
    });
    await event('processing_started', { attempt });
    let result;
    try { result = await processDocument(job.document, config.timeoutMs, config.testHooks); }
    catch (error) {
      await fail(attempt, error instanceof Error ? error.message : String(error));
      broker.channel.ack(msg); return;
    }
    const hook = async (point: string) => {
      if (config.testHooks && job.document.testHook === point && !job.hook_fired) {
        await store.execute(sql`UPDATE jobs SET hook_fired=true WHERE id=${job.id}`);
        await event(point, { attempt });
        // Abrupt exit: intentionally no AMQP close, ACK, or cleanup.
        process.exit(86);
      }
    };
    await hook('crash-before-commit');
    await store.transaction(async tx => {
      await tx.execute(sql`INSERT INTO results(job_id,data) VALUES (${job.id},${JSON.stringify(result)}::jsonb) ON CONFLICT (job_id) DO NOTHING`);
      await tx.execute(sql`UPDATE jobs SET status='completed',last_error=NULL,updated_at=now() WHERE id=${job.id}`);
      await tx.execute(sql`UPDATE attempts SET finished_at=now() WHERE job_id=${job.id} AND number=${attempt}`);
      await tx.execute(sql`INSERT INTO events(job_id,correlation_id,kind) VALUES (${job.id},${trace},'result_committed')`);
    });
    await hook('crash-after-commit');
    log.info({ jobId: job.id, correlationId: trace, attempt }, 'result_committed_ack');
    broker.channel.ack(msg);
  } finally {
    if (locked) {
      try { await client.query('SELECT pg_advisory_unlock(hashtextextended($1,0))', [body.jobId]); }
      catch { client.release(true); destroyed = true; }
    }
    // Destroyed clients were already released above.
    if (!destroyed) client.release();
  }
}

for (;;) {
  let broker: Broker | undefined;
  try {
    broker = await connectBroker();
    const active = broker;
    await active.channel.prefetch(1);
    await active.channel.consume(WORK, msg => {
      if (!msg) { void active.connection.close().catch(() => {}); return; }
      void handle(active, msg).catch(err => {
        log.error({ err, messageId: msg.properties.messageId }, 'delivery interrupted; reconnect for redelivery');
        ready = false;
        void active.connection.close().catch(() => {});
      });
    }, { noAck: false });
    ready = true;
    log.info('worker consuming');
    await once(active.connection, 'close');
  } catch (err) { log.warn({ err }, 'worker reconnecting'); }
  finally {
    ready = false;
    if (broker) await broker.connection.close().catch(() => {});
  }
  await delay(1000);
}
