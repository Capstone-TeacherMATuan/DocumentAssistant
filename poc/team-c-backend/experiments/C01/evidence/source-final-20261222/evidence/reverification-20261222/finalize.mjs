import { readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import assert from 'node:assert/strict';

const exec=promisify(execFile);
const root='evidence/reverification-20261222';
const project='c01-reverify-20261222';
const read=async path=>JSON.parse((await readFile(path,'utf8')).replace(/^\uFEFF/,''));
const baseline=await read(`${root}/baseline.json`);
const independent=await read(`${root}/independent-results.json`);
const unit=await read(`${root}/unit.json`);
const integration=await read(`${root}/existing-vitest.json`);
const environment=await read(`${root}/environment.json`);
const rows=independent.records;
assert.equal(rows.length,14,'Do not finalize an incomplete probe run');
const fileChecks=[];
for(const [path,before] of Object.entries(baseline.protectedFiles)){
  const after=createHash('sha256').update(await readFile(path)).digest('hex');
  fileChecks.push({path,before,after,unchanged:before===after});
}
assert.ok(fileChecks.every(r=>r.unchanged),'Protected application or configuration file changed');

const currentIds=(await exec('docker',['ps','-a','-q','--no-trunc'])).stdout.trim().split(/\s+/);
const preservation=[];
for(const before of baseline.containers){
  const raw=JSON.parse((await exec('docker',['inspect',before.id])).stdout)[0];
  preservation.push({name:before.name,id:before.id,stillExists:currentIds.includes(before.id),sameStartedAt:before.startedAt===raw.State.StartedAt,sameRestartCount:before.restartCount===raw.RestartCount,runningBefore:before.running,runningAfter:raw.State.Running,composeProject:before.composeProject});
}
const originalC01=preservation.filter(r=>['c01','c01-test'].includes(r.composeProject));
assert.ok(originalC01.every(r=>r.stillExists&&r.sameStartedAt&&r.sameRestartCount&&r.runningBefore===r.runningAfter),'Existing C01 stack changed during verification');
const volumesBeforeCleanup=(await exec('docker',['volume','ls','--format','{{.Name}}'])).stdout.trim().split(/\r?\n/);
assert.ok(baseline.volumes.every(v=>volumesBeforeCleanup.includes(v)),'An existing volume is missing');
const cleanupArgs=['compose','-p',project,'-f','compose.yaml','-f','compose.test.yaml','-f',`${root}/compose.override.yaml`,'down','--remove-orphans'];
// Verify cleanup ownership against the baseline before changing any container.
const owned=JSON.parse((await exec('docker',['ps','-a','--filter',`label=com.docker.compose.project=${project}`,'--format','json'])).stdout.trim().split('\n').filter(Boolean).map(s=>s.trim()).length ? JSON.stringify((await exec('docker',['ps','-a','--filter',`label=com.docker.compose.project=${project}`,'--format','json'])).stdout.trim().split('\n').filter(Boolean).map(s=>JSON.parse(s))) : '[]');
assert.ok(owned.every(c=>!baseline.containers.some(b=>b.id.startsWith(c.ID))),'Cleanup includes pre-existing container');
const cleaned=await exec('docker',cleanupArgs,{timeout:90000});
const remaining=(await exec('docker',['ps','-a','--filter',`label=com.docker.compose.project=${project}`,'-q'])).stdout.trim();
assert.equal(remaining,'','Verification containers remain after cleanup');
const finalVolumes=(await exec('docker',['volume','ls','--format','{{.Name}}'])).stdout.trim().split(/\r?\n/);
assert.ok(volumesBeforeCleanup.every(v=>finalVolumes.includes(v)),'Cleanup removed a volume');
const git=(await exec('git',['status','--short','--branch'])).stdout;
const safety={recordedAt:new Date().toISOString(),protectedFiles:fileChecks,existingContainers:preservation,existingC01ContainersUnchanged:true,allBaselineVolumesRetained:true,verificationVolumes:finalVolumes.filter(v=>v.startsWith(project+'_')),cleanup:{command:['docker',...cleanupArgs],exitCode:0,output:cleaned.stdout+cleaned.stderr,removedContainerCount:owned.length,remainingContainerCount:0,noVolumeRemoval:true},gitStatus:git};
await writeFile(`${root}/safety-and-cleanup.json`,JSON.stringify(safety,null,2));

const logs=await readFile(`${root}/independent-recovery.log`,'utf8');
const traces=rows.flatMap(r=>r.data.submissions??(r.data.submission?[r.data.submission]:[]));
const traceIds=new Set(traces.map(t=>t.trace));
const excerpts=logs.split('\n').filter(line=>[...traceIds].some(t=>line.includes(t)));
await writeFile(`${root}/correlated-log-excerpts.txt`,excerpts.join('\n')+'\n');
const summaryRows=rows.map(r=>{
  const d=r.data;
  const j=d.submission;
  const final=d.afterDuplicate??d.afterRecovery??d.afterObservation??d.recovered??d.afterCommit??d.afterExhaustion??d.afterUnlock??d.database;
  return {scenario:r.name,status:r.status,startedAt:r.startedAt,finishedAt:r.finishedAt,jobId:j?.id??d.submissions?.[0]?.id,correlationId:j?.trace??d.submissions?.[0]?.trace,finalStatus:final?.job?.status,attempts:final?.job?.attempts,resultCount:final?.resultCount};
});
await writeFile(`${root}/summary.json`,JSON.stringify({recordedAt:new Date().toISOString(),automated:{unitPassed:unit.numPassedTests,unitFailed:unit.numFailedTests,integrationPassed:integration.numPassedTests,integrationFailed:integration.numFailedTests},independent:summaryRows,globalBoundedRequeue:'FAIL: lock-contention NACK has no finite cap; observed six redeliveries with attempts zero',safety:{sourceUnchanged:true,existingC01Unchanged:true,noVolumesDeleted:true,temporaryContainersRemoved:true}},null,2));

const r=id=>rows.find(r=>r.name.startsWith(id+' ')).data;
const scenarioTable=summaryRows.map(s=>`| ${s.scenario.replaceAll('|','/')} | **${s.status}** | ${s.jobId?'`'+s.jobId+'`':'Aggregate / broker-only'} | ${s.attempts??'—'} | ${s.resultCount??'—'} |`).join('\n');
const identityTable=summaryRows.filter(s=>s.jobId).map(s=>`| ${s.scenario.split(' ')[0]} | \`${s.jobId}\` | \`${s.correlationId}\` |`).join('\n');
const date=value=>new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Saigon',dateStyle:'full',timeStyle:'long'}).format(new Date(value));
const i03=r('I03'),i04=r('I04'),i05=r('I05'),i06=r('I06'),i07=r('I07'),i08=r('I08'),i09=r('I09'),i10=r('I10'),i11=r('I11'),i12=r('I12'),i14=r('I14');
const lockEnvelope=i10.retainedEnvelopes.find(m=>m.body.jobId===i10.submission.id);
const work=qs=>qs.find(q=>q.name==='c01.work');
const retryTiming=i04.afterObservation.attempts.map(a=>({number:a.number,startedAt:a.started_at,finishedAt:a.finished_at,error:a.error,availableAt:i04.afterObservation.outbox.find(o=>o.payload.generation===a.number-1)?.available_at}));
const excerptsFor=id=>excerpts.filter(line=>line.includes(id)&&/processing_started|duplicate_suppressed|retry_exhausted|crash-after-commit|crash-before-commit|outbox_confirmed/.test(line)).slice(0,6).join('\n');

const report=`# C01 Backend Reliability Re-verification Report

## 1. Executive summary

**Assessment: PASS for the executed local crash/restart, business retry, DLQ and idempotent-result scenarios; FAIL for a universal bounded-requeue guarantee. The implementation should not receive an unconditional reliability sign-off.**

This was a new verification run against the current uncommitted branch \`poc/c01-backend-reliability\`, independent of the previous report's evidence. Repeated checks: TypeScript build **PASS**, **${unit.numPassedTests}/${unit.numTotalTests} unit tests PASS**, **${integration.numPassedTests}/${integration.numTotalTests} existing integration assertions PASS** in an isolated copy of the harness, and **${rows.filter(r=>r.status==='PASS').length}/14 independent container/database/broker probes PASS**. The 14 probe results describe their specific executed behavior, not universal coverage.

An additional finding remains **FAIL**: the worker's lock-contention branch can NACK/requeue indefinitely without consuming the persisted attempt budget. Under a held advisory lock, the broker reported \`x-delivery-count=${lockEnvelope.properties.headers['x-delivery-count']}\` while job \`attempts=${i10.whileLocked.job.attempts}\` and result count was zero. Releasing the lock allowed exactly one successful result. Thus bounded business attempts are verified, but all-cause bounded requeue is not implemented.

Verification baseline: ${date(baseline.recordedAt)}. Independent final run: ${date(rows[0].startedAt)} through ${date(rows.at(-1).finishedAt)}. UTC timestamps are retained verbatim in JSON/log evidence; user-facing dates here use Asia/Saigon.

No application source, original tests, migration, default Compose/configuration, package manifest/lockfile, README or prior technical report changed: SHA-256 comparison of **${fileChecks.length} original files PASS**. Existing \`c01\` and historical \`c01-test\` container IDs, start times, restart counts and running states were unchanged. No volume was deleted. Only the newly created verification project's containers/network were removed after evidence capture; its two volumes remain.

## 2. Environment and versions

| Item | Actual value |
|---|---|
| Workspace / branch | D:\\MAY\\Temp\\backend-document-assistant / poc/c01-backend-reliability; no commits |
| Host Node.js | 24.11.0 |
| Docker Engine / Compose | 29.2.1 / v5.0.2 |
| Application container Node.js | ${environment.runtimeVersions.node} |
| PostgreSQL | ${environment.runtimeVersions.postgres} |
| RabbitMQ | ${environment.runtimeVersions.rabbitmq} |
| Vitest | 4.1.12 (installed existing dependency) |
| Isolated Compose project | \`${project}\` |
| Loopback-only verification ports | Gateway 18080; PostgreSQL 56432; AMQP 56772; broker management 16672 |
| Processing policy | 3 maximum total attempts; test backoff base 300 ms; processing timeout 2000 ms |
| Fault hooks | Enabled only by the existing test override in the new project |

The requested \`docker-compose.yml\` does not exist; the implementation uses \`compose.yaml\` and \`compose.test.yaml\`. These actual files were inspected. The normal production/default-style \`c01\` stack remained running on its original ports throughout.

### Implementation inspection

- Available hooks: \`fail\` (permanent deterministic exception), \`timeout\` (abortable delay longer than timeout), \`delay\` with \`delayMs\`, \`crash-before-commit\`, and \`crash-after-commit\`. There is no fail-once processing hook. Default Document Service rejects test-hook fields.
- \`MAX_ATTEMPTS\` is captured in each job, default 3 and configured range 1–10. Backoff is \`min(RETRY_BASE_MS * 2^(attempt-1), 300000)\`. Retry/DLQ intents are database outbox rows with due timestamps; RabbitMQ TTL/retry queues are not used.
- \`c01.work\` and \`c01.dlq\` are durable quorum queues. Messages are persistent, mandatory publishes wait for publisher confirms, and consumers use manual ACK and prefetch 1. Work queue \`x-delivery-limit=-1\` disables the broker's independent limit. DLQ routing for business failure is explicit confirmed publication from the outbox, rather than a broker dead-letter-exchange policy.
- Before-result crash occurs after attempt reservation/computation and before the result transaction. After-result crash occurs after the result/status transaction commits and before ACK. A persisted per-job marker makes each hook fire once.
- Recovery uses broker reconnect loops, database-backed outbox scheduling, a stable RabbitMQ hostname, named volumes and the normal app restart policy. Direct database checks confirmed unique job idempotency keys, unique \`results.job_id\`, transactional result/status persistence, and per-job advisory locking.
- Baseline commands: \`npm run build\`, \`npm test\`, and \`npm run test:integration\`. Existing tests normally overwrite shared evidence paths and hard-code \`c01-test\`, so they were not invoked unchanged against an existing project.

## 3. Test scenarios and results

**PASS** = executed and verified successfully. **FAIL** = inspected/executed behavior violates the stated criterion. **BLOCKED** = execution prevented by an external constraint. **NOT VERIFIED** = evidence is insufficient or the scenario was not exercised. No requested local failure test was BLOCKED after isolation setup; untested guarantees are listed in section 8.

### Existing automated tests, repeated safely

The original integration source was preserved. Its temporary copy changed only Compose project/extra port-override arguments and evidence destinations. All scenario/assertion bodies remained identical. Test endpoints were supplied through the supported TEST_* environment variables. This is a re-run of the existing test logic with an isolated harness, not a claim that an unmodified hard-coded command targeted the new project.

Exact commands (workspace-relative paths):

\`\`\`powershell
node evidence/reverification-20261222/setup.mjs
docker compose -p ${project} -f compose.yaml -f compose.test.yaml -f ${root}/compose.override.yaml up -d --build --wait
npm run build
npm test -- --reporter=json --outputFile=${root}/unit.json
# Set TEST_API_URL, TEST_DATABASE_URL and TEST_AMQP_URL to the isolated stack.
# Connection credentials are intentionally omitted from this report.
.\\node_modules\\.bin\\vitest.cmd run ${root}/existing.integration.test.ts --reporter=verbose --reporter=json --outputFile=${root}/existing-vitest.json
node ${root}/independent-probes.mjs
node ${root}/finalize.mjs
\`\`\`

The build exited 0. Unit runner reported ${unit.numPassedTests} passed, ${unit.numFailedTests} failed. Integration runner reported ${integration.numPassedTests} passed, ${integration.numFailedTests} failed. Original assertion coverage includes normal processing/tracing, concurrent idempotency/conflict, broker duplicate, both crash points, timeout, permanent failure/DLQ, SIGKILL, broker restart/replacement, PostgreSQL/unpublished-outbox recovery, API validation and OpenAPI.

### Independent container-level probes

These new probes use public HTTP requests, PostgreSQL reads/controlled table or advisory locks, real AMQP messages/inspection, RabbitMQ queue counters, container inspection and actual Docker stop/kill/restart/replacement. They do not import application logic or mock the queue. They are scripted manual/container-level checks, separate from Vitest's original assertions.

| Independent probe | Status | Representative job ID | Final attempts | Result rows |
|---|---|---|---:|---:|
${scenarioTable}

I11 used three separate jobs; all three IDs are in the independent evidence, not just the representative ID above. I13 operates directly on a malformed broker envelope and has no job row. I14 is a database-wide consistency audit of the new project only.

## 4. Evidence for each test

Authoritative evidence folder: [../${root}](../${root}).

| Artifact | What it establishes |
|---|---|
| [baseline.json](../${root}/baseline.json) | Original file hashes, original container identities and volume inventory |
| [adaptations.json](../${root}/adaptations.json), copied test | Exact isolation changes and original/copied test hashes |
| [build.txt](../${root}/build.txt), [unit.json](../${root}/unit.json), [existing-vitest.json](../${root}/existing-vitest.json) | Fresh build and repeated automated runner outcomes |
| [existing-integration-results.json](../${root}/existing-integration-results.json) | Automated jobs, attempts, results, retry due times and real DLQ envelope |
| [independent-results.json](../${root}/independent-results.json) | Before/after snapshots, actual queue counts, unacknowledged messages, blocked SQL, container exits and inspected envelopes for each independent probe |
| [independent-commands.json](../${root}/independent-commands.json) | Exact Docker/SQL/queue-inspection commands with timestamps, output and exit status; connection data redacted |
| [correlated-log-excerpts.txt](../${root}/correlated-log-excerpts.txt) | Gateway, Document relay and Worker output matched to independent job correlation IDs |
| [independent-recovery.log](../${root}/independent-recovery.log) | Full redacted real-container logs captured before cleanup |
| [environment.json](../${root}/environment.json) | Image IDs, safe runtime policy values, actual versions, mounts and container states |
| [summary.json](../${root}/summary.json), [safety-and-cleanup.json](../${root}/safety-and-cleanup.json) | Final outcomes, source preservation and limited cleanup proof |

Job/correlation mapping:

| Probe | Job ID | Original correlation ID |
|---|---|---|
${identityTable}

Each per-job snapshot contains actual \`jobs\`, \`attempts\`, \`results\`, \`outbox\` and \`events\` rows. HTTP status alone was not used to declare processing or recovery PASS.

Selected actual correlated container-log excerpts (original UTC timestamps retained):

\`\`\`text
${excerptsFor(i06.submission.id)}
\`\`\`

### Initial probe errors preserved, not hidden

The first independent probe run passed I01–I04, then failed an immediate queue-counter assertion after the worker exited. A later read showed the messages still present. The next probe read the previous worker's exit state before its own job executed, causing a dependent assertion failure. The runner was stopped; initial observations are retained in \`first-probe-observations.json\` and \`first-probe-commands.json\`. These were probe synchronization failures, not evidence of verified application message loss. The corrected probe waits for the target job's crash event and settled broker counters, then reads the actual retained envelope with manual acknowledgement disabled. Interrupted jobs were recovered without deletion. Final PASS results refer to the complete corrected run; they do not erase the initial failed assertions.

## 5. Actual retry and DLQ behavior

**PASS — bounded business attempts.** Permanent failure job \`${i04.submission.id}\` ended \`failed\`, with ${i04.afterObservation.job.attempts} starts, ${i04.afterObservation.attempts.length} attempt rows and zero results. Attempts remained unchanged during an additional 2.5-second observation. Both retries started no earlier than their persisted outbox due timestamps. Test policy delays were 300 ms then 600 ms; the default policy remains 1000 ms then 2000 ms.

Actual attempt timing:

\`\`\`json
${JSON.stringify(retryTiming,null,2)}
\`\`\`

**PASS — transient recovery with immutable payload.** There is no fail-once hook. To test an actual temporary processing timeout without changing source or the job, I03 used a one-off worker with timeout 500 ms/backoff 3000 ms against an unchanged delay-1000-ms test document. It aborted on attempt 1. The ordinary verification worker (timeout 2000 ms) then completed attempt 2 with exactly one result. A stale generation-0 message sent while retry was pending was suppressed and did not start processing before the due timestamp. The one-off container was removed after the test. These process-local test settings did not affect default configuration or the existing stack.

**PASS — actual DLQ inspection.** The permanent failure envelope read from \`c01.dlq\` contained:

\`\`\`json
${JSON.stringify(i04.dlq[0],null,2)}
\`\`\`

The message had AMQP deliveryMode=2 and matching body/property correlation IDs. Inspection used manual ACK=false and closed the inspection connection without ACK; every inspected DLQ message was returned to the queue. No DLQ was purged. Failed HTTP result availability was not mistaken for proof of DLQ arrival; actual broker content and confirmed outbox state were inspected.

## 6. Crash, restart and ACK/NACK findings

| Check | Actual observation | Status |
|---|---|---|
| Before-result crash, I05 | Worker exit 86; job processing/attempt ${i05.atCrash.job.attempts}; ${i05.atCrash.resultCount} result rows; work ready=${work(i05.queuesAtCrash).messages_ready}, unacknowledged=${work(i05.queuesAtCrash).messages_unacknowledged}; original confirmed envelope inspected; restart completed attempt ${i05.recovered.job.attempts} with one result | **PASS** |
| After-result/pre-ACK crash, I06 | Worker exit 86; job completed/attempt ${i06.atCrash.job.attempts}; ${i06.atCrash.resultCount} result rows while work ready=${work(i06.queuesAtCrash).messages_ready}; restart delivered with redelivered=true and duplicate_suppressed; one result remained | **PASS** |
| Blocked successful result INSERT, I07 | pg_stat_activity showed Lock wait on INSERT INTO results; DB still processing/no result; broker unacknowledged=${work(i07.queuesBeforeCommit).messages_unacknowledged}. Releasing SHARE lock allowed commit, one result and unacknowledged=${work(i07.queuesAfterCommit).messages_unacknowledged} | **PASS** |
| Actual SIGKILL at blocked INSERT, I08 | Worker exit ${i08.killedWorker.exitCode}; unacknowledged=${work(i08.queuesBeforeKill).messages_unacknowledged} before kill and ready=${work(i08.queuesAfterKill).messages_ready} afterward; restart completed attempt ${i08.recovered.job.attempts}, one result | **PASS** |
| Blocked failed-attempt outbox INSERT, I09 | Job remained processing with only initial outbox visible; broker unacknowledged=${work(i09.queuesBeforeFailureCommit).messages_unacknowledged} while retry transaction waited on Lock. Release allowed durable retry disposition and eventual bounded exhaustion; no unacknowledged work remained | **PASS** |
| Three queued jobs, I11 | All three initial publishes confirmed; worker stopped; work ready=${work(i11.queuesBefore).messages_ready}; ready stayed ${work(i11.queuesAfterRestart).messages_ready} after broker restart and ${work(i11.queuesAfterReplacement).messages_ready} after replacement; all three persistent envelopes read; each completed once | **PASS** |
| Database, Document and Gateway restart with unpublished outbox, I12 | Broker/worker offline; accepted pending job, attempts=0 and published_at=null persisted. PostgreSQL/Document/Gateway restarted; job and unpublished outbox remained. Dependencies resumed; completed once. Completed result stayed identical after another Gateway/Document restart | **PASS** |
| Malformed envelope, I13 | Confirmed persistent DLQ envelope with reason Invalid envelope; work queue drained without repeated business attempts | **PASS** |
| Held advisory lock, I10 | attempts=0, results=0, redelivered=true, x-delivery-count=${lockEnvelope.properties.headers['x-delivery-count']}; release completed once | **PASS** for recovery; **FAIL** for a universal finite requeue cap |

RabbitMQ replacement changed container ID from \`${i11.brokerBefore.id}\` to \`${i11.brokerAfter.id}\` while hostname and volume mount identity remained unchanged. Thus this check distinguished real stored queue recovery from relay republishing: the initial outbox entries were already marked sent and their three envelopes remained queued before worker restart.

Independent crash probes temporarily set only the new verification worker's runtime restart policy to \`no\` so DB/queue state could be inspected before recovery, then used explicit start commands. The repeated existing automated suite separately exercised the normal \`unless-stopped\` app policy. No production/default restart policy was edited.

No tested business job was lost. Global audit: violations=${i14.violations.length}, unpublished outbox rows=${i14.unpublished.length}, work ready=${work(i14.queues).messages_ready}, work unacknowledged=${work(i14.queues).messages_unacknowledged}. Every completed job in the isolated database had exactly one result; failed jobs had no result; no job exceeded max_attempts. These are observations over the finite run, not a proof of every possible failure ordering.

## 7. Bugs, inconsistencies and missing coverage

1. **FAIL — no bounded lock-contention requeue policy.** \`src/worker.ts:36\` sleeps 200 ms then \`nack(msg,false,true)\` without changing job state/attempts or setting a contention deadline. Combined with \`x-delivery-limit=-1\`, a lock that never releases can cause indefinite redelivery. I10 directly observed ${lockEnvelope.properties.headers['x-delivery-count']} broker delivery failures with attempts=0, beyond the configured business max of 3, and recovered after release. No message loss or duplicate result was observed. This finding does not contradict the separately verified cap on actual processing starts. A long-lived external lock is required for this specific reproduction; ordinary worker death releases its lock.
2. **NOT VERIFIED — hard CPU deadline.** \`src/processing.ts:15\` uses AbortSignal.timeout, but synchronous computation cannot be preempted by that signal. Timeout tests verify the abortable delay path, not arbitrary future CPU-heavy document processing. Current inline text size is bounded. This was already acknowledged in the original report; no new hard-deadline claim is made.
3. **NOT VERIFIED — relay confirm/commit ambiguity crash window.** Outbox design and duplicate handling were inspected, but no deterministic relay crash was injected exactly after broker confirm and before outbox commit. Worker result/ACK crash windows were exercised directly.
4. **NOT VERIFIED — PostgreSQL loss during an active result transaction.** This run blocked result transactions and killed workers, and restarted PostgreSQL with a pending unpublished job. It did not restart PostgreSQL during a live result COMMIT or simulate ambiguous COMMIT acknowledgement.
5. **Harness isolation limitation.** Existing integration tests hard-code project \`c01-test\` and default evidence destinations. Endpoint environment variables alone do not isolate their Docker operations. The temporary copy made isolation explicit; original tests were preserved. A future approved change should make project/Compose paths configurable.
6. **Observation timing limitation.** Immediate RabbitMQ CLI counts after container exit were insufficient for a stable assertion in the first probe. Queue-counter polling plus actual retained-envelope inspection corrected that measurement issue. Single instantaneous queue reads should not be treated as proof of message loss.
7. **Evidence retention in Git.** Nested generated recovery .log files are ignored by the existing global *.log rule. They physically exist in this workspace, but a future review/commit must deliberately include required evidence or use an approved retention destination. No Git changes were made here.

## 8. Requirements not yet verified

| Requirement / guarantee | Status | Reason |
|---|---|---|
| Every possible requeue branch has a finite budget | **FAIL** | Lock-contention branch has no cap; runtime repeated redelivery observed |
| Absence of infinite loops under every infrastructure fault | **NOT VERIFIED** | Finite tests cannot establish this; source exposes the lock-contention gap |
| Publisher confirm failure, mandatory return and relay crash at every transaction boundary | **NOT VERIFIED** | Inspected, not all fault timings injected |
| Multi-worker simultaneous execution and scale-out | **NOT VERIFIED** | Verification used one active processing worker at a time; duplicate delivery was real but not a scale-out stress test |
| Max-attempt configurations 1 and 10; capped 300-second backoff | **NOT VERIFIED** | Runtime tested max=3 and ordinary exponential delays; unit test covers the cap calculation only |
| Broker force-kill, host/power loss, disk loss/corruption and multi-node quorum failover | **NOT VERIFIED** | Tested container restart/replacement with intact named volume on one broker node |
| Full application/container replacement, full stack teardown/recreate and backup restore | **NOT VERIFIED** | Broker replacement and service restarts were tested; no volume deletion or restore exercise |
| Production-mode failure execution with hooks disabled | **NOT VERIFIED** | Fault scenarios need the isolated opt-in hook configuration; original running stack was intentionally untouched |
| B01/A01/B03 compatibility and detailed FR/NFR/SLO compliance | **NOT VERIFIED** | Contracts and numeric targets were not supplied |
| Unavailable docker-compose.yml | **NOT VERIFIED** as that filename | Actual compose.yaml/compose.test.yaml were read and executed successfully |

No unavailable contract was invented and no unexecuted case was labeled PASS.

## 9. Final assessment against C01 acceptance criteria

| C01 criterion | Assessment |
|---|---|
| Three services and gateway routing/tracing | **PASS** in fresh isolated real-container tests |
| Queue-based async document processing and durable job/result state | **PASS** |
| Request idempotency and duplicate-result suppression | **PASS** for tested concurrent submissions, stale/completed deliveries and worker crash redelivery |
| Bounded business attempts and retry backoff | **PASS**, max=3 with persisted due-time checks |
| Exhausted jobs reach durable DLQ with diagnosis metadata | **PASS**, actual broker envelope read |
| Crash before commit and after commit/pre-ACK recovery | **PASS**, stopped-worker DB+queue snapshots plus recovery |
| Worker SIGKILL and worker/service restart recovery | **PASS** for the executed controlled points |
| RabbitMQ restart and container replacement | **PASS** with intact named volume and stable node identity |
| ACK after durable result or retry disposition | **PASS** for blocked-transaction and crash-window checks |
| No unintended infinite requeue in all branches | **FAIL** for persistent lock contention; broader guarantee NOT VERIFIED |
| Automated tests and evidence | **PASS** for this fresh run, with explicit scope/measurement limitations |
| Source/data safety | **PASS**: ${fileChecks.length} protected file hashes unchanged, original C01 containers unchanged, all volumes retained |

Recommendation: accept the tested reliability mechanisms as demonstrated, but keep an explicit open issue for lock-contention requeue control and do not claim universal bounded retries/requeues or full production reliability from these results.

## 10. Recommended next actions

1. In a separately approved code change, define a contention-age or contention-delivery policy with delayed retry/diagnosis and a finite cap; do not rely on the business attempt counter to cover pre-processing NACKs. Preserve recoverability rather than dropping a legitimately locked job.
2. Parameterize the existing integration harness's project name, Compose files and evidence directory to support safe independent runs without copying the harness.
3. Add controlled relay confirm/commit crash tests, PostgreSQL interruption during result COMMIT, multi-worker contention and max-attempt boundary tests. Distinguish publisher safety from consumer acknowledgement safety.
4. If real processing becomes CPU-heavy or external, implement an enforceable execution deadline and an idempotency protocol for those external effects.
5. Obtain B01/A01/B03 contracts and explicit FR/NFR/SLO targets before asserting integration, performance or availability compliance.
6. Preserve the evidence folder for review. Cleanup removed only this run's temporary containers/network; volumes \`${project}_postgres-data\` and \`${project}_rabbit-data\` were intentionally retained under the no-volume-deletion constraint. No commit or push occurred.
`;
await writeFile('docs/C01-RE-VERIFICATION-REPORT.md',report);
console.log(JSON.stringify({report:'docs/C01-RE-VERIFICATION-REPORT.md',unitPassed:unit.numPassedTests,integrationPassed:integration.numPassedTests,independentPassed:rows.filter(r=>r.status==='PASS').length,protectedFiles:fileChecks.length,existingC01Containers:originalC01.length,temporaryContainersRemoved:owned.length,boundedLockContentionRequeue:'FAIL'}));
