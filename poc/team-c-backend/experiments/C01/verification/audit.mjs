import {readFile,writeFile,readdir,stat,access} from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {assertWorkspace} from './config.mjs';
assertWorkspace();
const base='experiments/C01/evidence';
const sha=b=>createHash('sha256').update(b).digest('hex');
const inv=JSON.parse(await readFile(base+'/consolidation-source-inventory.json','utf8'));
const entries=[];
function purpose(name){
 if(name.endsWith('.mjs'))return 'Archived verification harness / utility';
 if(name.endsWith('.ts'))return 'Archived isolated integration test harness';
 if(/RE-VERIFICATION-REPORT/.test(name))return 'Final historical report; 14 probes and unresolved NACK finding';
 if(/C01-REPORT/.test(name))return 'Original technical report';
 if(/known-nack-issue/.test(name))return 'Actual lock-contention envelope/attempt counters; unresolved issue';
 if(/independent-results/.test(name))return 'Per-probe HTTP/SQL/AMQP/container observations';
 if(/first-probe-observations/.test(name))return 'Failed preliminary probe assertions retained for transparency';
 if(/first-probe-commands/.test(name))return 'Original failed-probe command trace';
 if(/independent-commands|commands.json/.test(name))return 'Commands, times, raw outputs or exit status';
 if(/recovery.log/.test(name))return 'Timestamped real-container recovery trace';
 if(/correlated-log/.test(name))return 'Service logs selected by job/correlation ID';
 if(/integration-results/.test(name))return 'Per-job attempts, results, outbox and DLQ records';
 if(/vitest|unit.json|integration.json/.test(name))return 'Machine-readable automated test runner results';
 if(/baseline/.test(name))return 'Protected file hashes, existing containers and volume inventory';
 if(/safety|cleanup|stop/.test(name))return 'Preservation / limited cleanup or stopping proof';
 if(/environment|version|containers|health/.test(name))return 'Environment, service/container health or versions';
 if(/compose.*config/.test(name))return 'Compose validation console output (empty on success)';
 if(/override.yaml/.test(name))return 'Isolated loopback port override';
 if(/build|startup|npm-ci/.test(name))return 'Build, install or startup command output';
 if(/summary/.test(name))return 'Scenario summary, safety and bounded-requeue assessment';
 if(/audit/.test(name))return 'Historical dependency audit';
 if(/smoke/.test(name))return 'Default processing/tracing/disabled-hook smoke evidence';
 if(/blocker/.test(name))return 'Recorded Windows reserved-port startup blocker';
 if(/manifest|inventory|adaptations/.test(name))return 'Integrity, transfer inventory or adaptation provenance';
 if(/console/.test(name))return 'Raw runner console output';
 return 'Historical documentation, configuration or recovery-support artifact';
}
function status(rel,s,obj){
 if(/first-probe-observations/.test(rel))return 'FAIL — preliminary assertion failures retained';
 if(/known-nack-issue/.test(rel))return obj?.unresolved===false?'PASS — bounded delay/parking verified within documented scope':'ISSUE FOUND — historical NACK/requeue FAIL';
 if(/blocker/.test(rel)||(/target-20261222-consolidation-01/.test(rel)&&/startup/.test(rel)))return 'BLOCKED — Windows reserved AMQP port';
 if(obj?.numTotalTests!==undefined)return (obj.numFailedTests?'FAIL':'PASS')+' — '+obj.numPassedTests+'/'+obj.numTotalTests+' automated assertions';
 if(obj?.records?.some(r=>r.status)){const pass=obj.records.filter(r=>r.status==='PASS').length;const fail=obj.records.filter(r=>r.status==='FAIL').length;return (fail?'FAIL':'PASS')+' — '+pass+' probe records passed, '+fail+' failed; NACK cap assessed separately';}
 if(obj?.boundedRequeue?.unresolved===false)return 'PASS — bounded contention and recovery; production NOT VERIFIED';
 if(obj?.globalBoundedRequeue||obj?.boundedRequeue||/RE-VERIFICATION-REPORT/.test(rel))return 'ISSUE FOUND — historical NACK/requeue finding';
 if(obj?.status==='FAIL')return 'FAIL — retained verification/harness failure';
 if(/\.mjs$|\.ts$/.test(rel))return 'NOT VERIFIED — archived original; use adapted target harness';
 return 'PASS — artifact retained/readable; scenario conclusions are in linked reports';
}
for(const rel0 of (await readdir(base,{recursive:true})).sort()){
 const rel=rel0.replaceAll('\\','/');if(rel==='manifest.md')continue;
 const p=base+'/'+rel;if(!(await stat(p)).isFile())continue;
 const b=await readFile(p),s=b.toString('utf8');let obj=null;try{obj=JSON.parse(s);}catch{}
 const origin=rel.startsWith('source-final-')?'original source — final byte-identical snapshot':rel.startsWith('source/')?'original source — earlier sanitized snapshot':rel.startsWith('integrated/')?'target re-verification — initial integration':rel.startsWith('target-')?(rel.includes('nack-fix')?'target re-verification — NACK fix':'target re-verification — consolidation'):'consolidation provenance';
 const date=obj?.recordedAt?.slice?.(0,10)??(obj?.startTime?new Date(obj.startTime).toISOString().slice(0,10):s.match(/2026-12-22/)?.[0]??'2026-12-22');
 let scenario=/regression-R/.test(rel)?'R01–R08 contention/crash/ACK regressions':/independent|correlated|environment/.test(rel)?'I01–I14; I10 NACK issue':/first-probe/.test(rel)?'Initial I01–I06; synchronization failures':/integration|recovery.log/.test(rel)?'TC01–TC08 reliability/API':/unit/.test(rel)?'Unit processing/policy':/nack/.test(rel)?'I10 lock contention':/smoke/.test(rel)?'Default-mode smoke':/blocker/.test(rel)?'Environment/startup':'Setup/provenance; no independent requirement claim';
 entries.push({path:rel,purpose:purpose(rel),origin,date,scenario,status:status(rel,s,obj),sha256:sha(b)});
}
let changes={files:[]};try{changes=JSON.parse(await readFile(base+'/nack-fix-change-inventory.json','utf8'));}catch{}
const declared=new Map(changes.files.map(f=>[f.path,f.afterSha256]));
const mismatches=[];
for(const i of inv.files){const after=sha(await readFile(i.target));if(after!==i.targetSha256&&declared.get(i.target)!==after)mismatches.push(i.target);}
if(mismatches.length)throw new Error('Mapped target files changed: '+mismatches.join(', '));
const rows=['# C01 evidence manifest','','Generated from target files only on '+new Date().toISOString()+'. Paths below are relative to this evidence directory. SHA-256 values cover the complete bytes of every listed artifact. Historical raw roots in source-final-20261222 are provenance, not runtime dependencies. Earlier sanitized/partial source evidence remains separately preserved.','','PASS here distinguishes a retained readable artifact or an executed assertion; it does not mean C01 satisfies every reliability requirement. FAIL and ISSUE FOUND retain the historical lock-contention defect and failed preliminary/harness runs. The new NACK-fix run is assessed separately; it does not overwrite historical conclusions. BLOCKED identifies the superseded Windows-port attempt. External contracts/SLOs and unexercised failure timings remain NOT VERIFIED. The manifest excludes its own checksum to avoid a self-reference.','','| Relative path | Purpose | Origin | Date | Scenario | Verification status | SHA-256 |','|---|---|---|---|---|---|---|',...entries.map(e=>'| ['+e.path+']('+e.path+') | '+e.purpose+' | '+e.origin+' | '+e.date+' | '+e.scenario+' | '+e.status.replaceAll('|','/')+' | '+e.sha256+' |'),'','## Runnable verification scripts','','These live outside evidence at ../verification. Archived originals remain in the final source snapshot. Checksums below describe the target adaptations, not the original source scripts.','','| Target script | Purpose / status | SHA-256 |','|---|---|---|'];
for(const f of (await readdir('experiments/C01/verification')).sort()){
 const p='experiments/C01/verification/'+f;if(!(await stat(p)).isFile())continue;
 rows.push('| ['+f+'](../verification/'+f+') | Adapted target-only harness; execution results in target run commands/summary. Recovery-only utility is NOT VERIFIED unless explicitly used. | '+sha(await readFile(p))+' |');
}
rows.push('','## Completeness and exclusions','','All '+inv.files.length+' relevant source files are mapped in [consolidation-source-inventory.json](consolidation-source-inventory.json). Original source evidence/scripts/reports are byte-identical; target runtime adaptations are documented. Excluded .git metadata, node_modules and generated dist output are reproducible or irrelevant to the C01 artifact. No .env or actual deployment credential is included. Original evidence includes already-redacted connection URLs; code examples use disposable local demonstration defaults.','','The source consolidation inventory is historical. Authorized subsequent Worker/recovery changes and current hashes are recorded in nack-fix-change-inventory.json; archived original evidence remains unchanged. No production/SLO sign-off is inferred.','');
await writeFile(base+'/manifest.md',rows.join('\n'));
console.log(JSON.stringify({artifacts:entries.length,sourceFilesMapped:inv.files.length,mappedHashesValid:true}));
