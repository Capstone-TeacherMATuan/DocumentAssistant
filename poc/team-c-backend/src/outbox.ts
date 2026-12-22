import { recoverParked } from './contention.js';
import { config } from './config.js';
import { setTimeout as delay } from 'node:timers/promises';
import { db, sql } from './db.js';
import { connectBroker, publish, type Broker } from './broker.js';
import { log } from './http.js';

export const relayState = { ready: false };
export async function runRelay() {
  let broker: Broker | undefined;
  let nextRecoveryScan = 0;
  for (;;) {
    try {
      if (!broker?.alive) {
        if (broker) await broker.connection.close().catch(() => {});
        broker = await connectBroker();
      }
      if (Date.now() >= nextRecoveryScan) {
        await recoverParked();
        nextRecoveryScan = Date.now() + config.contentionPollMs;
      }
      const active = broker;
      const sent = await db.transaction(async tx => {
        const row = (await tx.execute(sql`SELECT o.*, j.correlation_id, j.document FROM outbox o JOIN jobs j ON j.id=o.job_id
          WHERE o.published_at IS NULL AND o.available_at <= now() ORDER BY o.id LIMIT 1 FOR UPDATE OF o SKIP LOCKED`)).rows[0];
        if (!row) return false;
        await publish(active, String(row.destination), row.payload, String(row.event_key), String(row.correlation_id));
        // Persist the fault marker on a separate connection before abrupt exit.
        // The outbox transaction remains uncommitted, forcing confirmed republish.
        if (config.testHooks && (row.document as { testHook?: string }).testHook === 'relay-crash-after-publish') {
          const marked = await db.execute(sql`UPDATE jobs SET hook_fired=true WHERE id=${row.job_id} AND hook_fired=false RETURNING id`);
          if (marked.rowCount) {
            await db.execute(sql`INSERT INTO events(job_id,correlation_id,kind) VALUES (${row.job_id},${row.correlation_id},'relay_crash_after_publish')`);
            log.info({jobId:row.job_id,correlationId:row.correlation_id},'relay_crash_after_publish');
            process.exit(88);
          }
        }
        await tx.execute(sql`UPDATE outbox SET published_at=now() WHERE id=${row.id}`);
        log.info({ jobId: row.job_id, correlationId: row.correlation_id, destination: row.destination, eventKey: row.event_key }, 'outbox_confirmed');
        return true;
      });
      relayState.ready = active.alive;
      if (!sent) await delay(100);
    } catch (err) {
      relayState.ready = false;
      log.warn({ err }, 'relay reconnecting');
      if (broker) await broker.connection.close().catch(() => {});
      broker = undefined;
      await delay(1000);
    }
  }
}
