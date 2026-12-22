import { randomUUID } from 'node:crypto';
import { writeFile } from 'node:fs/promises';
import {
  assert,delay,root,project,base,pool,records,docker,compose,until,api,submit,job,terminal,event,
  queues,work,settledWork,snapshot,published,container,inspectOwn,send,peek,ready,lockTable,blockedInsert,probe,persist,redact,
} from './probe-lib.mjs';

await ready();
const initialWorker=await container('worker');
// Only this newly created worker: keep it stopped at crash hooks for inspection.
await docker('update','--restart=no',initialWorker.id);

await probe('I01 happy path and persisted result',async data=>{
  const j=await submit();data.submission=j;
  await terminal(j.id);
  data.database=await snapshot(j.id);data.queues=await settledWork({messages_ready:0,messages_unacknowledged:0});
  data.statusResponse=await api(`/api/jobs/${j.id}`);
  data.resultResponse=await api(`/api/jobs/${j.id}/result`);
  assert.equal(data.database.resultCount,1);
  assert.equal(data.database.job.attempts,1);
  assert.equal(data.resultResponse.status,200);
  assert.deepEqual(data.resultResponse.body.result,data.database.results[0].data);
  assert.equal(data.resultResponse.body.result.words,5);
  assert.ok(data.database.events.every(e=>e.correlation_id===j.trace));
  assert.equal(work(data.queues).messages_ready,0);assert.equal(work(data.queues).messages_unacknowledged,0);
});

await probe('I02 concurrent HTTP idempotency and duplicate delivery',async data=>{
  const key=randomUUID(),trace='reverify-'+randomUUID();
  const submitted=await Promise.all(Array.from({length:6},()=>submit({},key,trace)));
  data.submissions=submitted;const j=submitted[0];
  assert.equal(new Set(submitted.map(s=>s.id)).size,1);
  await terminal(j.id);data.beforeDuplicate=await snapshot(j.id);
  await send({jobId:j.id,correlationId:j.trace,generation:0},{messageId:'independent-duplicate',correlationId:j.trace});
  await event(j.id,'duplicate_suppressed');
  data.afterDuplicate=await snapshot(j.id);data.queues=await queues();
  assert.equal((await pool.query('SELECT count(*)::int AS n FROM jobs WHERE idempotency_key=$1',[key])).rows[0].n,1);
  assert.equal(data.afterDuplicate.resultCount,1);assert.equal(data.afterDuplicate.job.attempts,1);
  assert.equal(data.afterDuplicate.events.filter(e=>e.kind==='result_committed').length,1);
  data.conflict=await api('/api/documents/process',{method:'POST',headers:{'content-type':'application/json','idempotency-key':key},body:JSON.stringify({name:'different.txt',text:'Changed'})});
  assert.equal(data.conflict.status,409);
});

await probe('I03 transient timeout, successful retry, stale duplicate cannot skip backoff',async data=>{
  let temporary;
  await compose('stop','worker');
  try {
    const name=project+'-transient-worker';
    const id=(await compose('run','-d','--no-deps','--name',name,'-e','PROCESSING_TIMEOUT_MS=500','-e','RETRY_BASE_MS=3000','worker')).trim().split(/\s+/).pop();
    temporary=await inspectOwn(id);data.transientWorker=temporary;
    const j=await submit({testHook:'delay',delayMs:1000});data.submission=j;
    await event(j.id,'retry_scheduled');
    await docker('stop','-t','1',temporary.id);
    data.afterFirstFailure=await snapshot(j.id);
    assert.equal(data.afterFirstFailure.job.attempts,1);assert.equal(data.afterFirstFailure.job.status,'pending');
    assert.equal(data.afterFirstFailure.resultCount,0);
    // Immutable job payload; only the first worker's local timeout was shorter.
    await send({jobId:j.id,correlationId:j.trace,generation:0},{messageId:'stale-before-due',correlationId:j.trace});
    await compose('start','worker');
    await terminal(j.id);data.afterRecovery=await snapshot(j.id);
    data.queues=await queues();
    assert.equal(data.afterRecovery.job.attempts,2);assert.equal(data.afterRecovery.resultCount,1);
    assert.ok(data.afterRecovery.attempts[0].error.includes('aborted'));
    const retry=data.afterRecovery.outbox.find(o=>o.payload.generation===1);
    assert.ok(new Date(data.afterRecovery.attempts[1].started_at)>=new Date(retry.available_at));
    assert.ok(data.afterRecovery.events.some(e=>e.kind==='duplicate_suppressed'));
    assert.ok(data.afterRecovery.job.attempts<=data.afterRecovery.job.max_attempts);
  } finally {
    if(temporary) {await docker('stop','-t','1',temporary.id).catch(()=>{});await docker('rm',temporary.id);}
    await compose('start','worker');
  }
});

await probe('I04 permanent failure, bounded attempts, actual persistent DLQ metadata',async data=>{
  const j=await submit({testHook:'fail'});data.submission=j;
  await terminal(j.id,'failed');await published(j.id,'c01.dlq');
  data.beforeObservation=await snapshot(j.id);data.queuesBefore=await queues();
  data.dlq=(await peek('c01.dlq')).filter(m=>m.body.jobId===j.id);
  assert.equal(data.dlq.length,1);
  const message=data.dlq[0];assert.equal(message.properties.deliveryMode,2);
  assert.equal(message.properties.correlationId,j.trace);assert.equal(message.body.correlationId,j.trace);
  assert.equal(message.body.exhausted,true);assert.equal(message.body.attempt,3);
  assert.equal(message.body.reason,'Deterministic processing failure');
  await delay(2500);data.afterObservation=await snapshot(j.id);data.queuesAfter=await settledWork({messages_ready:0,messages_unacknowledged:0});
  assert.equal(data.afterObservation.job.attempts,3);assert.equal(data.afterObservation.attempts.length,3);
  assert.equal(data.afterObservation.resultCount,0);
  assert.ok(data.afterObservation.outbox.every(o=>o.published_at));
  for(const a of data.afterObservation.attempts.slice(1)){
    const intent=data.afterObservation.outbox.find(o=>o.payload.generation===a.number-1);
    assert.ok(new Date(a.started_at)>=new Date(intent.available_at));
  }
  assert.equal(work(data.queuesAfter).messages_ready,0);assert.equal(work(data.queuesAfter).messages_unacknowledged,0);
});

await probe('I05 crash before result commit inspected while worker remains stopped',async data=>{
  assert.equal((await container('worker')).running,true);
  const j=await submit({testHook:'crash-before-commit'});data.submission=j;
  await event(j.id,'crash-before-commit');
  data.crashedWorker=await until(()=>container('worker'),c=>!c.running&&c.exitCode===86);
  data.atCrash=await snapshot(j.id);data.queuesAtCrash=await settledWork({messages_ready:1,messages_unacknowledged:0,consumers:0});
  data.retainedEnvelopes=await peek('c01.work');
  assert.ok(data.retainedEnvelopes.some(m=>m.body.jobId===j.id));
  assert.equal(data.atCrash.job.status,'processing');assert.equal(data.atCrash.job.attempts,1);assert.equal(data.atCrash.resultCount,0);
  assert.ok(data.atCrash.outbox[0].published_at);
  assert.equal(work(data.queuesAtCrash).messages_ready,1);assert.equal(work(data.queuesAtCrash).messages_unacknowledged,0);
  await compose('start','worker');await terminal(j.id);
  data.recovered=await snapshot(j.id);data.queuesAfter=await queues();
  assert.equal(data.recovered.job.attempts,2);assert.equal(data.recovered.resultCount,1);
  assert.ok(data.recovered.events.some(e=>e.kind==='delivery'&&e.details.redelivered===true));
});

await probe('I06 crash after commit before ACK inspected while worker remains stopped',async data=>{
  assert.equal((await container('worker')).running,true);
  const j=await submit({testHook:'crash-after-commit'});data.submission=j;
  await event(j.id,'crash-after-commit');
  data.crashedWorker=await until(()=>container('worker'),c=>!c.running&&c.exitCode===86);
  data.atCrash=await snapshot(j.id);data.queuesAtCrash=await settledWork({messages_ready:1,messages_unacknowledged:0,consumers:0});
  data.retainedEnvelopes=await peek('c01.work');
  assert.ok(data.retainedEnvelopes.some(m=>m.body.jobId===j.id));
  assert.equal(data.atCrash.job.status,'completed');assert.equal(data.atCrash.job.attempts,1);assert.equal(data.atCrash.resultCount,1);
  assert.equal(work(data.queuesAtCrash).messages_ready,1);assert.equal(work(data.queuesAtCrash).messages_unacknowledged,0);
  await compose('start','worker');await event(j.id,'duplicate_suppressed');
  data.recovered=await snapshot(j.id);data.queuesAfter=await settledWork({messages_ready:0,messages_unacknowledged:0});
  assert.equal(data.recovered.job.attempts,1);assert.equal(data.recovered.resultCount,1);
  assert.ok(data.recovered.events.some(e=>e.kind==='delivery'&&e.details.redelivered===true));
  assert.equal(work(data.queuesAfter).messages_ready,0);assert.equal(work(data.queuesAfter).messages_unacknowledged,0);
});

await probe('I07 result insert blocked: broker retains unACKed delivery until commit',async data=>{
  let unlock=await lockTable('results');
  try {
    const j=await submit();data.submission=j;
    data.blockedActivity=await blockedInsert('results');
    data.beforeCommit=await snapshot(j.id);data.queuesBeforeCommit=await settledWork({messages_unacknowledged:1});
    assert.equal(data.beforeCommit.job.status,'processing');assert.equal(data.beforeCommit.resultCount,0);
    assert.equal(work(data.queuesBeforeCommit).messages_unacknowledged,1);
    await unlock();unlock=undefined;
    await terminal(j.id);data.afterCommit=await snapshot(j.id);data.queuesAfterCommit=await settledWork({messages_ready:0,messages_unacknowledged:0});
    assert.equal(data.afterCommit.resultCount,1);assert.equal(data.afterCommit.job.attempts,1);
    assert.equal(work(data.queuesAfterCommit).messages_unacknowledged,0);
  } finally {if(unlock)await unlock();}
});

await probe('I08 external SIGKILL at blocked result insert: no loss or duplicate effect',async data=>{
  let unlock=await lockTable('results');
  try {
    const j=await submit();data.submission=j;
    data.blockedActivity=await blockedInsert('results');
    data.beforeKill=await snapshot(j.id);data.queuesBeforeKill=await settledWork({messages_unacknowledged:1});
    assert.equal(work(data.queuesBeforeKill).messages_unacknowledged,1);assert.equal(data.beforeKill.resultCount,0);
    await compose('kill','-s','SIGKILL','worker');
    data.killedWorker=await container('worker');assert.equal(data.killedWorker.exitCode,137);
    data.queuesAfterKill=await settledWork({messages_ready:1,messages_unacknowledged:0});assert.equal(work(data.queuesAfterKill).messages_ready,1);
    await unlock();unlock=undefined;
    await compose('start','worker');await terminal(j.id);
    data.recovered=await snapshot(j.id);data.queuesAfter=await queues();
    assert.equal(data.recovered.job.attempts,2);assert.equal(data.recovered.resultCount,1);
    assert.ok(data.recovered.events.some(e=>e.kind==='delivery'&&e.details.redelivered===true));
  } finally {if(unlock)await unlock();await compose('start','worker');}
});

await probe('I09 retry transaction blocked: failed delivery stays unACKed until durable retry intent',async data=>{
  let unlock;
  try {
    const j=await submit({testHook:'timeout'});data.submission=j;
    await event(j.id,'processing_started');
    unlock=await lockTable('outbox');data.blockedActivity=await blockedInsert('outbox');
    data.beforeFailureCommit=await snapshot(j.id);data.queuesBeforeFailureCommit=await settledWork({messages_unacknowledged:1});
    assert.equal(data.beforeFailureCommit.job.status,'processing');assert.equal(data.beforeFailureCommit.outbox.length,1);
    assert.equal(work(data.queuesBeforeFailureCommit).messages_unacknowledged,1);
    await unlock();unlock=undefined;
    await terminal(j.id,'failed');await published(j.id,'c01.dlq');
    data.afterExhaustion=await snapshot(j.id);data.queuesAfter=await settledWork({messages_ready:0,messages_unacknowledged:0});
    assert.equal(data.afterExhaustion.job.attempts,3);assert.equal(data.afterExhaustion.resultCount,0);
    assert.equal(work(data.queuesAfter).messages_unacknowledged,0);
  } finally {if(unlock)await unlock();}
});

await probe('I10 bounded delayed contention parks without processing attempts and resumes after unlock',async data=>{
  let client;
  await compose('stop','worker');
  try {
    const j=await submit();data.submission=j;await published(j.id);
    client=await pool.connect();await client.query('SELECT pg_advisory_lock(hashtextextended($1,0))',[j.id]);
    await compose('start','worker');
    const readRecovery=async()=> (await pool.query('SELECT * FROM contention_recovery WHERE job_id=$1',[j.id])).rows[0];
    data.parked=await until(readRecovery,r=>r?.state==='parked');
    data.whileLocked=await snapshot(j.id);data.queuesWhileLocked=await settledWork({messages_ready:0,messages_unacknowledged:0});
    await delay(2200);data.afterObservation=await snapshot(j.id);
    data.measurements={contentionDeliveries:data.afterObservation.events.filter(e=>e.kind==='contention_delivery').length,scheduledRetries:data.afterObservation.events.filter(e=>e.kind==='contention_scheduled').length,brokerRedeliveries:data.afterObservation.events.filter(e=>e.kind==='contention_delivery'&&e.details.redelivered).length,processingAttempts:data.afterObservation.job.attempts};
    assert.equal(data.measurements.contentionDeliveries,4);assert.equal(data.measurements.scheduledRetries,3);assert.equal(data.measurements.brokerRedeliveries,0);
    assert.equal(data.measurements.processingAttempts,0);assert.equal(data.afterObservation.resultCount,0);assert.equal(data.parked.retries,3);
    assert.equal(data.whileLocked.events.filter(e=>e.kind==='contention_delivery').length,4);
    await client.query('SELECT pg_advisory_unlock(hashtextextended($1,0))',[j.id]);client.release();client=undefined;
    await terminal(j.id);data.afterUnlock=await snapshot(j.id);
    assert.equal(data.afterUnlock.job.attempts,1);assert.equal(data.afterUnlock.resultCount,1);
    data.note='Corrected I10 expectation: durable bounded delay/parking replaces immediate NACK redelivery; historical original assertion/output remains archived.';
  } finally {if(client)client.release(true);await compose('start','worker');}
});

await probe('I11 three confirmed jobs survive broker restart and container replacement',async data=>{
  await compose('stop','worker');
  try {
    const jobs=await Promise.all(Array.from({length:3},()=>submit()));data.submissions=jobs;
    for(const j of jobs)await published(j.id);
    data.before=await Promise.all(jobs.map(j=>snapshot(j.id)));data.queuesBefore=await settledWork({messages_ready:3,messages_unacknowledged:0});data.brokerBefore=await container('rabbitmq');
    assert.equal(work(data.queuesBefore).messages_ready,3);assert.equal(work(data.queuesBefore).messages_unacknowledged,0);
    await compose('restart','rabbitmq');await ready();data.queuesAfterRestart=await settledWork({messages_ready:3,messages_unacknowledged:0});
    assert.equal(work(data.queuesAfterRestart).messages_ready,3);
    await compose('up','-d','--no-deps','--force-recreate','rabbitmq');await ready();
    data.brokerAfter=await container('rabbitmq');data.queuesAfterReplacement=await settledWork({messages_ready:3,messages_unacknowledged:0});
    assert.notEqual(data.brokerBefore.id,data.brokerAfter.id);assert.equal(data.brokerBefore.hostname,data.brokerAfter.hostname);
    assert.deepEqual(data.brokerBefore.mounts,data.brokerAfter.mounts);
    assert.equal(work(data.queuesAfterReplacement).messages_ready,3);
    data.envelopes=await peek('c01.work');
    assert.deepEqual(data.envelopes.map(m=>m.body.jobId).sort(),jobs.map(j=>j.id).sort());
    assert.ok(data.envelopes.every(m=>m.properties.deliveryMode===2));
    await compose('start','worker');for(const j of jobs)await terminal(j.id);
    data.after=await Promise.all(jobs.map(j=>snapshot(j.id)));data.queuesAfter=await settledWork({messages_ready:0,messages_unacknowledged:0});
    assert.ok(data.after.every(s=>s.job.attempts===1&&s.resultCount===1));assert.equal(work(data.queuesAfter).messages_ready,0);
  } finally {await compose('start','rabbitmq','worker');}
});

await probe('I12 broker offline, unpublished outbox survives database and service restarts',async data=>{
  await compose('stop','worker','rabbitmq');
  try {
    const j=await submit();data.submission=j;
    data.beforeRestart=await snapshot(j.id);data.degradedReadiness=await api('/ready');
    assert.equal(data.beforeRestart.job.status,'pending');assert.equal(data.beforeRestart.job.attempts,0);
    assert.equal(data.beforeRestart.outbox[0].published_at,null);
    await compose('restart','postgres','document','gateway');
    await until(()=>api('/health'),r=>r.status===200);
    data.afterRestart=await until(()=>snapshot(j.id),s=>s.job?.status==='pending');
    assert.equal(data.afterRestart.outbox[0].published_at,null);
    await compose('start','rabbitmq','worker');await ready();await terminal(j.id);
    data.recovered=await snapshot(j.id);data.resultBeforeRestart=await api(`/api/jobs/${j.id}/result`);
    await compose('restart','gateway','document');await ready();
    data.resultAfterRestart=await api(`/api/jobs/${j.id}/result`);data.statusAfterRestart=await api(`/api/jobs/${j.id}`);
    assert.deepEqual(data.resultBeforeRestart.body,data.resultAfterRestart.body);
    assert.equal(data.statusAfterRestart.body.correlationId,j.trace);
    assert.equal(data.recovered.resultCount,1);assert.equal(data.recovered.job.attempts,1);
    data.queuesAfter=await queues();
  } finally {await compose('start','postgres','rabbitmq','document','gateway','worker');await ready();}
});

await probe('I13 malformed envelope reaches DLQ and does not loop in work queue',async data=>{
  const token='invalid-'+randomUUID();
  await send(token,{messageId:token,correlationId:token});
  data.dlq=await until(()=>peek('c01.dlq'),rows=>rows.some(m=>m.body.raw===token));
  data.message=data.dlq.find(m=>m.body.raw===token);
  assert.equal(data.message.body.reason,'Invalid envelope');assert.equal(data.message.properties.deliveryMode,2);
  assert.equal(data.message.properties.correlationId,token);
  await delay(1200);data.queuesAfter=await settledWork({messages_ready:0,messages_unacknowledged:0});
  assert.equal(work(data.queuesAfter).messages_ready,0);assert.equal(work(data.queuesAfter).messages_unacknowledged,0);
});

// Global invariants on this new project's database; no existing database is queried or changed.
await probe('I14 database and queue consistency after all probes',async data=>{
  data.violations=(await pool.query(`SELECT j.id,j.status,j.attempts,j.max_attempts,count(r.job_id)::int AS result_count
    FROM jobs j LEFT JOIN results r ON r.job_id=j.id GROUP BY j.id
    HAVING j.attempts>j.max_attempts OR (j.status='completed' AND count(r.job_id)<>1)
      OR (j.status<>'completed' AND count(r.job_id)<>0) OR j.status IN ('pending','processing')`)).rows;
  data.unpublished=(await pool.query('SELECT id,job_id,destination FROM outbox WHERE published_at IS NULL')).rows;
  data.statusCounts=(await pool.query('SELECT status,count(*)::int AS jobs FROM jobs GROUP BY status ORDER BY status')).rows;
  data.queues=await settledWork({messages_ready:0,messages_unacknowledged:0});
  assert.equal(data.violations.length,0);assert.equal(data.unpublished.length,0);
  assert.equal(work(data.queues).messages_ready,0);assert.equal(work(data.queues).messages_unacknowledged,0);
});

await compose('start','worker','document','gateway','postgres','rabbitmq');
await ready();
await writeFile(`${root}/independent-recovery.log`,redact(await compose('logs','--no-color','--timestamps')));
const configuration={};
for(const service of ['gateway','document','worker','postgres','rabbitmq'])configuration[service]=await container(service);
configuration.runtimeVersions={node:(await compose('exec','-T','worker','node','--version')).trim(),postgres:(await compose('exec','-T','postgres','psql','-U','c01','-d','c01','-Atc','SHOW server_version')).trim(),rabbitmq:(await compose('exec','-T','rabbitmq','rabbitmqctl','version')).trim()};
await writeFile(`${root}/environment.json`,JSON.stringify(configuration,null,2));
await persist();await pool.end();
console.log(JSON.stringify({pass:records.filter(r=>r.status==='PASS').length,fail:records.filter(r=>r.status==='FAIL').length}));
process.exitCode=records.some(r=>r.status==='FAIL')?1:0;
