import { writeFile } from 'node:fs/promises';
import { assert,delay,root,project,pool,records,docker,compose,until,submit,terminal,event,queues,work,settledWork,snapshot,published,container,inspectOwn,send,peek,ready,lockTable,blockedInsert,probe,persist,redact } from './probe-lib.mjs';
const peers=[];
async function recovery(id) { return (await pool.query('SELECT * FROM contention_recovery WHERE job_id=$1 ORDER BY generation',[id])).rows; }
async function capture(id) { return { ...await snapshot(id), contention:await recovery(id) }; }
async function parked(id) { return until(()=>recovery(id),rows=>rows.some(r=>r.state==='parked')); }
async function duplicate(j) { return send({jobId:j.id,correlationId:j.trace,generation:0},{messageId:'contention-duplicate-'+j.id,correlationId:j.trace}); }
async function lockJob(j) { const c=await pool.connect();c.on('error',()=>{});await c.query('SELECT pg_advisory_lock(hashtextextended($1,0))',[j.id]);return c; }
async function release(c,j) { await c.query('SELECT pg_advisory_unlock(hashtextextended($1,0))',[j.id]);c.release(); }
async function peer(name) {
  const id=(await compose('run','-d','--no-deps','--name',project+'-'+name,'worker')).trim().split(/\s+/).pop();
  const p=await inspectOwn(id);peers.push(p);
  await until(()=>queues(),q=>work(q).consumers===2);
  await docker('stop','-t','1',p.id);
  return p;
}
function counts(s) { return {deliveries:s.events.filter(e=>e.kind==='contention_delivery').length,brokerRedeliveries:s.events.filter(e=>e.kind==='contention_delivery'&&e.details.redelivered).length,scheduled:s.events.filter(e=>e.kind==='contention_scheduled').length,processingAttempts:s.job.attempts,resultCount:s.resultCount,retries:s.contention[0]?.retries,parkingState:s.contention[0]?.state}; }
const cases={
R01: async d=>{
  const p=await peer('normal-peer');let unlock=await lockTable('results');
  try {
    const j=await submit();d.submission=j;await blockedInsert('results');
    await docker('start',p.id);await duplicate(j);
    await until(()=>recovery(j.id),r=>r.length>0&&r[0].retries>=1);
    d.activeOwner=await capture(j.id);
    assert.equal(d.activeOwner.job.status,'processing');assert.equal(d.activeOwner.job.attempts,1);assert.equal(d.activeOwner.resultCount,0);
    await unlock();unlock=undefined;
    await terminal(j.id);await settledWork({messages_ready:0,messages_unacknowledged:0});
    d.final=await capture(j.id);d.queues=await queues();d.counts=counts(d.final);
    assert.equal(d.final.resultCount,1);assert.equal(d.final.job.attempts,1);
    assert.equal(d.counts.brokerRedeliveries,0);assert.ok(d.counts.scheduled<=3);
  } finally {if(unlock)await unlock();}
},
R02: async d=>{
  await compose('stop','worker');let c;let j;
  try {
    j=await submit();d.submission=j;await published(j.id);c=await lockJob(j);
    await compose('start','worker');await parked(j.id);
    d.atExhaustion=await capture(j.id);d.queuesAtExhaustion=await settledWork({messages_ready:0,messages_unacknowledged:0});
    await delay(2200);d.afterObservation=await capture(j.id);d.counts=counts(d.afterObservation);
    assert.equal(d.counts.deliveries,4);assert.equal(d.counts.scheduled,3);assert.equal(d.counts.retries,3);
    assert.equal(d.counts.brokerRedeliveries,0);assert.equal(d.counts.processingAttempts,0);assert.equal(d.counts.resultCount,0);
    assert.equal(counts(d.atExhaustion).deliveries,d.counts.deliveries);assert.equal(d.counts.parkingState,'parked');
    d.dlqForJob=(await peek('c01.dlq')).filter(m=>m.body.jobId===j.id);assert.equal(d.dlqForJob.length,0);
    for(const e of d.afterObservation.events.filter(e=>e.kind==='contention_delivery'&&e.details.version>0)){
      const o=d.afterObservation.outbox.find(o=>o.payload.contentionVersion===e.details.version);
      assert.ok(new Date(e.created_at)>=new Date(o.available_at),'Contention retry must respect persisted due time');
    }
    await release(c,j);c=undefined;await terminal(j.id);d.final=await capture(j.id);d.queuesAfter=await settledWork({messages_ready:0,messages_unacknowledged:0});
    assert.equal(d.final.job.attempts,1);assert.equal(d.final.resultCount,1);
  } finally {if(c)c.release(true);}
},
R03: async d=>{
  const p=await peer('crash-peer');const owner=await container('worker');await docker('update','--restart=no',owner.id);
  let unlock=await lockTable('results');
  try {
    const j=await submit();d.submission=j;await blockedInsert('results');await docker('start',p.id);await duplicate(j);
    await until(()=>recovery(j.id),r=>r.length>0);d.beforeKill=await capture(j.id);
    await docker('kill','--signal','SIGKILL',owner.id);d.ownerAfterKill=await container('worker');assert.equal(d.ownerAfterKill.exitCode,137);
    await unlock();unlock=undefined;await terminal(j.id);d.final=await capture(j.id);d.queues=await settledWork({messages_ready:0,messages_unacknowledged:0});
    assert.equal(d.final.job.attempts,2);assert.equal(d.final.resultCount,1);
    assert.ok(d.final.events.some(e=>e.kind==='retry_scheduled'&&e.details.reason.includes('interrupted')));
  } finally {if(unlock)await unlock();}
},
R04: async d=>{
  await compose('stop','worker');let c;
  try {
    const j=await submit();d.submission=j;await published(j.id);c=await lockJob(j);await compose('start','worker');await parked(j.id);
    d.beforeRestart=await capture(j.id);await compose('stop','worker','document');
    await compose('restart','postgres');c.release(true);c=undefined;
    d.afterRestart=await until(()=>capture(j.id),s=>s.contention[0]?.state==='parked');
    assert.equal(d.afterRestart.job.attempts,0);assert.equal(d.afterRestart.contention[0].retries,3);
    await compose('start','document','worker');await ready();await terminal(j.id);
    d.final=await capture(j.id);d.queues=await settledWork({messages_ready:0,messages_unacknowledged:0});
    assert.equal(d.final.job.attempts,1);assert.equal(d.final.resultCount,1);
  } finally {if(c)c.release(true);}
},
R05: async d=>{
  await compose('stop','worker');const relay=await container('document');await docker('update','--restart=no',relay.id);
  const j=await submit({testHook:'relay-crash-after-publish'});d.submission=j;await event(j.id,'relay_crash_after_publish');
  d.crashedRelay=await until(()=>container('document'),c=>!c.running&&c.exitCode===88);
  d.afterConfirmBeforeCommit=await capture(j.id);d.queueBeforeRestart=await settledWork({messages_ready:1,messages_unacknowledged:0});
  assert.equal(d.afterConfirmBeforeCommit.outbox[0].published_at,null);
  await compose('start','document');await ready();await published(j.id);
  d.queueAfterRepublish=await settledWork({messages_ready:2,messages_unacknowledged:0});d.envelopes=await peek('c01.work');
  assert.equal(d.envelopes.filter(m=>m.body.jobId===j.id).length,2);
  await compose('start','worker');await terminal(j.id);await event(j.id,'duplicate_suppressed');
  d.final=await capture(j.id);d.queues=await settledWork({messages_ready:0,messages_unacknowledged:0});
  assert.equal(d.final.job.attempts,1);assert.equal(d.final.resultCount,1);
},
R06: async d=>{
  await compose('stop','worker');const worker=await container('worker');await docker('update','--restart=no',worker.id);let c;
  try {
    const j=await submit({testHook:'crash-after-contention-schedule'});d.submission=j;await published(j.id);c=await lockJob(j);
    await compose('start','worker');d.crashedWorker=await until(()=>container('worker'),w=>!w.running&&w.exitCode===87);
    d.afterCommitBeforeAck=await capture(j.id);d.queuesAtCrash=await queues();
    assert.equal(d.afterCommitBeforeAck.contention[0].retries,1);assert.equal(d.afterCommitBeforeAck.job.attempts,0);
    assert.ok(d.afterCommitBeforeAck.outbox.some(o=>o.payload.contentionVersion===1));
    await compose('start','worker');await parked(j.id);d.afterRecovery=await capture(j.id);d.counts=counts(d.afterRecovery);
    assert.equal(d.counts.scheduled,3);assert.equal(d.counts.retries,3);assert.equal(d.counts.processingAttempts,0);
    assert.ok(d.counts.brokerRedeliveries>=1);assert.ok(d.afterRecovery.events.some(e=>e.kind==='contention_coalesced'));
    await release(c,j);c=undefined;await terminal(j.id);d.final=await capture(j.id);
    assert.equal(d.final.job.attempts,1);assert.equal(d.final.resultCount,1);
  } finally {if(c)c.release(true);}
},
R07: async d=>{
  const j=await submit();d.submission=j;await terminal(j.id);
  for(let n=0;n<3;n++)await duplicate(j);
  await until(()=>capture(j.id),s=>s.events.filter(e=>e.kind==='duplicate_suppressed').length>=3);
  d.final=await capture(j.id);d.queues=await settledWork({messages_ready:0,messages_unacknowledged:0});
  assert.equal(d.final.job.attempts,1);assert.equal(d.final.resultCount,1);
},
R08: async d=>{
  await compose('stop','worker');let c;let unlock;
  try {
    const j=await submit();d.submission=j;await published(j.id);c=await lockJob(j);unlock=await lockTable('contention_recovery');
    await compose('start','worker');d.blocked=await blockedInsert('contention_recovery');
    d.beforeCommit=await capture(j.id);d.queueBeforeCommit=await settledWork({messages_unacknowledged:1});
    assert.equal(d.beforeCommit.contention.length,0);assert.equal(d.beforeCommit.job.attempts,0);
    await unlock();unlock=undefined;await parked(j.id);d.afterCommit=await capture(j.id);d.queueAfterCommit=await settledWork({messages_ready:0,messages_unacknowledged:0});
    await release(c,j);c=undefined;await terminal(j.id);d.final=await capture(j.id);
    assert.equal(d.final.resultCount,1);assert.equal(d.final.job.attempts,1);
  } finally {if(unlock)await unlock();if(c)c.release(true);}
}
};
const names={R01:'two actual workers respect active ownership and complete once',R02:'prolonged contention has exactly three delayed retries then durable parking',R03:'actual owner SIGKILL releases ownership and peer recovers',R04:'PostgreSQL and service restart preserve parked recovery',R05:'relay confirmed publish then crash before outbox commit safely republishes',R06:'Worker crash after durable retry before ACK coalesces redelivery',R07:'duplicates after completion have no additional business effect',R08:'blocked contention transaction retains unACKed delivery until durable recovery'};
const selected=process.env.C01_CONTENTION_CASE;
try {
 await compose('start','postgres','rabbitmq','document','worker','gateway');await ready();
 for(const [id,fn] of Object.entries(cases)) {
  if(selected&&id!==selected)continue;
  try {await probe(id+' '+names[id],fn);}
  finally {
    for(const p of peers){await docker('stop','-t','1',p.id).catch(()=>{});await writeFile(root+'/'+(process.env.C01_PROBE_PREFIX??'contention')+'-'+p.id.slice(0,12)+'-worker.log',redact(await docker('logs','--timestamps',p.id)));}
    for(const service of ['worker','document']){const c=await container(service);await docker('update','--restart=unless-stopped',c.id);}
    await compose('start','postgres','rabbitmq','document','worker','gateway');await ready();
  }
 }
 await writeFile(root+'/'+(process.env.C01_PROBE_PREFIX??'contention')+'-recovery.log',redact(await compose('logs','--no-color','--timestamps')));
 await persist();
}finally{await pool.end();}
if(selected)assert.ok(selected in cases,'Unknown contention case');
console.log(JSON.stringify({pass:records.filter(r=>r.status==='PASS').length,fail:records.filter(r=>r.status==='FAIL').length}));
