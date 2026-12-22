import pg from 'pg';
import amqp from 'amqplib';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { writeFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { setTimeout as delay } from 'node:timers/promises';
import assert from 'node:assert/strict';

export { assert, delay };
import { root, project, base, composeArgs, assertWorkspace } from './config.mjs';
export { root, project, base };
assertWorkspace();
const execute = promisify(execFile);
export const commands = [];
export const records = [];
export const pool = new pg.Pool({ connectionString: process.env.TEST_DATABASE_URL ?? 'postgres://c01:c01-local-only@localhost:38432/c01', connectionTimeoutMillis: 3000, max: 10 });
pool.on('error', error => console.log('Verification client reconnected after database interruption:', error.message));
export function redact(value) {
  return String(value).replace(/(?:postgres(?:ql)?|amqps?):\/\/[^\s]+/g, '[REDACTED_CONNECTION_URL]').replaceAll('c01-local-only', '[REDACTED]');
}
export async function docker(...args) {
  const row = { at: new Date().toISOString(), command: ['docker', ...args] };
  commands.push(row);
  try {
    const result = await execute('docker', args, { timeout: 180000, maxBuffer: 16 * 1024 * 1024 });
    row.exitCode = 0;
    row.stdout = redact(result.stdout);
    row.stderr = redact(result.stderr);
    return result.stdout;
  } catch (error) {
    row.exitCode = error.code;
    row.stdout = redact(error.stdout ?? ''); row.stderr = redact(error.stderr ?? '');
    throw new Error(`Docker operation failed: ${redact(error.message)}`);
  }
}
export async function compose(...args) {
  return docker(...composeArgs, ...args);
}
export async function until(fn, predicate, timeout = 90000) {
  const end = Date.now() + timeout;
  let last;
  while (Date.now() < end) {
    try { const result = await fn(); if (predicate(result)) return result; last = result; }
    catch (error) { last = redact(error.message); }
    await delay(100);
  }
  throw new Error('Condition timed out: ' + JSON.stringify(last));
}
export async function api(path, options) {
  const response = await fetch(base + path, { ...options, signal: AbortSignal.timeout(5000) });
  const text = await response.text();
  return { status: response.status, headers: Object.fromEntries(response.headers.entries()), body: JSON.parse(text) };
}
export async function submit(extra = {}, key = randomUUID(), trace = 'reverify-' + randomUUID()) {
  const document = { name: 'reverify.txt', text: 'Independent reliability verification\nDocument Assistant', ...extra };
  const response = await api('/api/documents/process', {
    method: 'POST', headers: { 'content-type': 'application/json', 'idempotency-key': key, 'x-correlation-id': trace }, body: JSON.stringify(document),
  });
  assert.equal(response.status, 202);
  assert.equal(response.headers['x-correlation-id'], trace);
  assert.equal(response.body.correlationId, trace);
  return { id: response.body.jobId, trace, key, document, response };
}
export async function job(id) { return (await pool.query('SELECT * FROM jobs WHERE id=$1', [id])).rows[0]; }
export async function terminal(id, status = 'completed') { return until(() => job(id), j => j?.status === status); }
export async function event(id, kind) {
  return until(async () => (await pool.query('SELECT * FROM events WHERE job_id=$1 AND kind=$2 ORDER BY id', [id,kind])).rows, rows=>rows.length>0);
}
export async function queues() {
  const output = await compose('exec','-T','rabbitmq','rabbitmqctl','list_queues','name','type','durable','arguments','messages_ready','messages_unacknowledged','consumers','--formatter=json');
  return JSON.parse(output);
}
export function work(state) { return state.find(q=>q.name==='c01.work'); }
export async function settledWork(expected) {
  return until(()=>queues(),state=>Object.entries(expected).every(([key,value])=>work(state)?.[key]===value),30000);
}
export async function snapshot(id) {
  const [j,a,r,o,e] = await Promise.all([
    job(id), pool.query('SELECT * FROM attempts WHERE job_id=$1 ORDER BY number',[id]),
    pool.query('SELECT * FROM results WHERE job_id=$1',[id]),
    pool.query('SELECT * FROM outbox WHERE job_id=$1 ORDER BY id',[id]),
    pool.query('SELECT * FROM events WHERE job_id=$1 ORDER BY id',[id]),
  ]);
  return { at: new Date().toISOString(), job:j, attempts:a.rows, results:r.rows, resultCount:r.rowCount, outbox:o.rows, events:e.rows };
}
export async function published(id, destination = 'c01.work') {
  return until(async () => (await pool.query('SELECT * FROM outbox WHERE job_id=$1 AND destination=$2 ORDER BY id DESC',[id,destination])).rows[0], row=>!!row?.published_at);
}
export async function container(service) {
  const ids = (await compose('ps','-a','-q',service)).trim().split(/\s+/).filter(Boolean);
  const candidates = await Promise.all(ids.map(inspectOwn));
  const services = candidates.filter(c => !c.oneoff);
  assert.equal(services.length,1,`Expected one regular ${service} container`);
  return services[0];
}
export async function inspectOwn(id) {
  const data = JSON.parse(await docker('inspect',id))[0];
  assert.equal(data.Config.Labels['com.docker.compose.project'],project, 'Refuse operation on unrelated container');
  return {
    oneoff:String(data.Config.Labels['com.docker.compose.oneoff']).toLowerCase()==='true',
    id:data.Id,name:data.Name,state:data.State.Status,running:data.State.Running,exitCode:data.State.ExitCode,
    startedAt:data.State.StartedAt,finishedAt:data.State.FinishedAt,restartCount:data.RestartCount,
    restartPolicy:data.HostConfig.RestartPolicy,hostname:data.Config.Hostname,image:data.Image,
    mounts:data.Mounts.map(m=>({name:m.Name,destination:m.Destination,type:m.Type})),
    configuration:data.Config.Env.filter(e=>/^(TEST_HOOKS|MAX_ATTEMPTS|RETRY_BASE_MS|PROCESSING_TIMEOUT_MS)=/.test(e)),
  };
}
export async function send(body, properties = {}) {
  const conn = await amqp.connect(process.env.TEST_AMQP_URL ?? 'amqp://c01:c01-local-only@localhost:38772');
  try {
    const ch = await conn.createConfirmChannel();
    ch.sendToQueue('c01.work',Buffer.from(typeof body === 'string' ? body : JSON.stringify(body)),{persistent:true,contentType:'application/json',...properties});
    await ch.waitForConfirms();
  } finally { await conn.close(); }
}
export async function peek(queue) {
  const conn = await amqp.connect(process.env.TEST_AMQP_URL ?? 'amqp://c01:c01-local-only@localhost:38772');
  const rows=[];
  try {
    const ch = await conn.createChannel();
    for(let n=0;n<200;n++) {
      const msg=await ch.get(queue,{noAck:false});
      if(!msg) break;
      let body;
      try {body=JSON.parse(msg.content.toString());} catch {body=msg.content.toString();}
      rows.push({body,fields:msg.fields,properties:msg.properties});
    }
  } finally { await conn.close(); }
  return rows; // Connection close returns every inspected message to its queue.
}
export async function ready() { return until(()=>api('/ready'),r=>r.status===200); }
export async function lockTable(table) {
  assert.ok(['results','outbox','contention_recovery'].includes(table));
  const client=await pool.connect();
  await client.query('BEGIN');
  await client.query(`LOCK TABLE ${table} IN SHARE MODE`);
  return async () => { await client.query('ROLLBACK');client.release(); };
}
export async function blockedInsert(table) {
  return until(async()=> (await pool.query("SELECT pid,state,wait_event_type,wait_event,left(query,500) AS query FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid() AND wait_event_type='Lock' AND query ILIKE $1",[`%INSERT INTO ${table}%`])).rows, rows=>rows.length>0);
}
export async function persist() {
  await writeFile(`${root}/${process.env.C01_PROBE_PREFIX ?? 'independent'}-results.json`,JSON.stringify({ recordedAt:new Date().toISOString(),project,records },null,2));
  await writeFile(`${root}/${process.env.C01_PROBE_PREFIX ?? 'independent'}-commands.json`,JSON.stringify(commands,null,2));
}
export async function probe(name,fn) {
  const row={name,startedAt:new Date().toISOString(),status:'NOT VERIFIED',data:{}};
  records.push(row);
  try { await fn(row.data);row.status='PASS'; }
  catch(error) { row.status='FAIL';row.error=redact(error.stack ?? error.message); }
  row.finishedAt=new Date().toISOString();
  await persist();
  console.log(`${row.status}: ${name}${row.error ? '\n'+row.error : ''}`);
  if(row.status==='FAIL') throw new Error('Stopped independent probes after failed assertion; see recorded evidence.');
}
