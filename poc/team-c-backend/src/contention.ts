import type { PoolClient } from 'pg';
import { pool } from './db.js';
import { config, WORK } from './config.js';
import { log } from './http.js';

export type ContendedEnvelope = { jobId: string; correlationId: string; generation: number; contentionVersion?: number };
export function contentionDelay(retry: number, base: number) { return Math.min(base * 2 ** (retry - 1), 10000); }

// The caller ACKs only after this transaction has committed recovery responsibility.
export async function deferContention(client: PoolClient, body: ContendedEnvelope, redelivered: boolean) {
  let crashAfterCommit = false;
  await client.query('BEGIN');
  try {
    const job = (await client.query('SELECT id,status,attempts,correlation_id,document FROM jobs WHERE id=$1', [body.jobId])).rows[0];
    if (!job || body.generation > job.attempts) {
      await client.query('ROLLBACK');
      return { diagnosis: job ? 'Future generation envelope' : 'Unknown job', crashAfterCommit };
    }
    const trace = job.correlation_id;
    const event = async (kind: string, details: object) => {
      await client.query('INSERT INTO events(job_id,correlation_id,kind,details) VALUES ($1,$2,$3,$4::jsonb)', [job.id,trace,kind,JSON.stringify(details)]);
      log.info({ jobId:job.id,correlationId:trace,...details },kind);
    };
    await event('contention_delivery', { generation:body.generation,version:body.contentionVersion??0,redelivered });
    if (['completed','failed'].includes(job.status) || (job.status==='pending' && body.generation<job.attempts)) {
      await event('duplicate_suppressed',{status:job.status,contended:true});
    } else {
      await client.query('INSERT INTO contention_recovery(job_id,generation,max_retries) VALUES ($1,$2,$3) ON CONFLICT DO NOTHING', [job.id,body.generation,config.contentionMaxRetries]);
      const row=(await client.query('SELECT * FROM contention_recovery WHERE job_id=$1 AND generation=$2 FOR UPDATE',[job.id,body.generation])).rows[0];
      // One durable version chain coalesces concurrent/redelivered duplicates.
      if ((body.contentionVersion??0)<row.retries || row.state==='parked') {
        await event('contention_coalesced',{retries:row.retries,state:row.state});
      } else if (row.retries<row.max_retries) {
        const retry=row.retries+1, backoff=contentionDelay(retry,config.contentionBaseMs);
        const payload={jobId:job.id,correlationId:trace,generation:body.generation,contentionVersion:retry};
        await client.query("INSERT INTO outbox(event_key,job_id,destination,payload,available_at) VALUES ($1,$2,$3,$4::jsonb,now()+$5*interval '1 millisecond') ON CONFLICT DO NOTHING",[job.id+':contention:'+body.generation+':'+retry,job.id,WORK,JSON.stringify(payload),backoff]);
        await client.query("UPDATE contention_recovery SET retries=$3,state='scheduled',updated_at=now() WHERE job_id=$1 AND generation=$2",[job.id,body.generation,retry]);
        await event('contention_scheduled',{generation:body.generation,retry,backoff});
        crashAfterCommit=config.testHooks && job.document.testHook==='crash-after-contention-schedule' && retry===1;
      } else {
        await client.query("UPDATE contention_recovery SET state='parked',available_at=now()+$3*interval '1 millisecond',updated_at=now() WHERE job_id=$1 AND generation=$2",[job.id,body.generation,config.contentionPollMs]);
        await event('contention_parked',{generation:body.generation,retries:row.retries});
      }
    }
    await client.query('COMMIT');
    return { crashAfterCommit };
  } catch(error) { await client.query('ROLLBACK'); throw error; }
}

// Parking is durable recovery responsibility, not job failure or business DLQ.
// Probe the same PostgreSQL lock; never publish while a valid owner holds it.
export async function recoverParked() {
  const client=await pool.connect();
  try {
    await client.query('BEGIN');
    const rows=(await client.query("SELECT * FROM contention_recovery WHERE state='parked' AND available_at<=now() ORDER BY available_at LIMIT 5 FOR UPDATE SKIP LOCKED")).rows;
    for(const row of rows) {
      const free=(await client.query('SELECT pg_try_advisory_xact_lock(hashtextextended($1,0)) AS locked',[row.job_id])).rows[0].locked;
      if(!free) {
        await client.query("UPDATE contention_recovery SET available_at=now()+$3*interval '1 millisecond' WHERE job_id=$1 AND generation=$2",[row.job_id,row.generation,config.contentionPollMs]);
        continue;
      }
      const job=(await client.query('SELECT * FROM jobs WHERE id=$1',[row.job_id])).rows[0];
      if(['completed','failed'].includes(job.status) || (job.status==='pending' && row.generation<job.attempts)) {
        await client.query("UPDATE contention_recovery SET state='resolved',updated_at=now() WHERE job_id=$1 AND generation=$2",[row.job_id,row.generation]);
        continue;
      }
      const sequence=row.releases+1;
      const payload={jobId:job.id,correlationId:job.correlation_id,generation:row.generation,contentionVersion:row.retries};
      await client.query('INSERT INTO outbox(event_key,job_id,destination,payload) VALUES ($1,$2,$3,$4::jsonb) ON CONFLICT DO NOTHING',[job.id+':contention:'+row.generation+':release:'+sequence,job.id,WORK,JSON.stringify(payload)]);
      await client.query("UPDATE contention_recovery SET state='released',releases=$3,updated_at=now() WHERE job_id=$1 AND generation=$2",[job.id,row.generation,sequence]);
      await client.query("INSERT INTO events(job_id,correlation_id,kind,details) VALUES ($1,$2,'contention_released',$3::jsonb)",[job.id,job.correlation_id,JSON.stringify({generation:row.generation,retries:row.retries,sequence})]);
      log.info({jobId:job.id,correlationId:job.correlation_id,retries:row.retries,sequence},'contention_released');
    }
    await client.query('COMMIT');
  } catch(error) { await client.query('ROLLBACK'); throw error; }
  finally { client.release(); }
}
