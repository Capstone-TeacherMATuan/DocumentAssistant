import {readFile,writeFile,readdir,mkdir,access} from 'node:fs/promises';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {randomBytes,createHash} from 'node:crypto';
import net from 'node:net';
const exec=promisify(execFile);
const id=process.env.C02_RUN_ID??"20261222-c02-lockscope-110037";
if(!/^[a-z0-9-]{1,45}$/.test(id))throw Error('Invalid C02_RUN_ID');
const root='experiments/C02/evidence/'+id,project='documentassistant-'+id;
try{await access(root);throw Error('Evidence exists; choose a fresh C02_RUN_ID');}catch(e){if(e.code!=='ENOENT')throw e;}
const compose=['compose','-p',project,'-f','compose.yaml','-f','experiments/C02/compose.c02.yaml','-f','experiments/C02/compose.oidc-test.yaml'];
const password=randomBytes(32).toString('base64url');
const env={...process.env,POSTGRES_PASSWORD:'',RABBITMQ_PASSWORD:'',C02_FIXTURE_PASSWORD:password,C02_EVIDENCE_DIR:root,C02_DATABASE_URL:'postgres://c01:c01-local-only@localhost:48432/c01',DATABASE_URL:'postgres://c01:c01-local-only@localhost:48432/c01'};
const commands=[];
const redact=s=>String(s).replaceAll(password,'[REDACTED_FIXTURE_PASSWORD]').replace(/eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+/g,'[REDACTED_JWT]');
async function run(file,args,label){console.log('RUN '+label);const row={command:[file===process.execPath?'node':file,...args],startedAt:new Date().toISOString(),status:'NOT VERIFIED'};commands.push(row);try{const actual=file==='npm'&&process.platform==='win32'?['cmd.exe',['/d','/s','/c','npm '+args.join(' ')]]:[file,args];const r=await exec(actual[0],actual[1],{env,timeout:600000,maxBuffer:32*1024*1024});row.exitCode=0;row.status='PASS';await writeFile(root+'/'+label+'.txt',redact(r.stdout+r.stderr));console.log('PASS '+label);return r.stdout;}catch(e){row.exitCode=e.code;row.status='FAIL';await writeFile(root+'/'+label+'.txt',redact((e.stdout??'')+(e.stderr??'')));throw Error('Verification failed at '+label+'; inspect preserved output');}finally{row.finishedAt=new Date().toISOString();await writeFile(root+'/commands.json',JSON.stringify(commands,null,2));}}
const docker=async args=>(await exec('docker',args,{maxBuffer:16*1024*1024})).stdout;
const existing=JSON.parse('['+(await docker(['ps','-a','--format','json'])).trim().split(/\r?\n/).filter(Boolean).join(',')+']');
if(existing.some(c=>c.Labels.includes('com.docker.compose.project='+project+',')))throw Error('Project already exists');
const volumes=(await docker(['volume','ls','--format','{{.Name}}'])).trim().split(/\r?\n/);
if(volumes.some(v=>v.startsWith(project+'_')))throw Error('Project volumes already exist');
for(const port of [48080,48081,48432,48772,48672]){const s=net.createServer();await new Promise((ok,no)=>{s.once('error',no);s.listen(port,'127.0.0.1',ok);});await new Promise(ok=>s.close(ok));}
await mkdir(root,{recursive:true});
await writeFile(root+'/baseline.json',JSON.stringify({recordedAt:new Date().toISOString(),project,existingContainers:existing.map(c=>({id:c.ID,name:c.Names})),volumes},null,2));
let started=false;
try{
 await run('npm',['ci','--no-audit','--no-fund'],'npm-ci');await run('npm',['run','build'],'build');
 await run('npm',['run','test:c02:unit','--','--reporter=default','--reporter=json','--outputFile='+root+'/unit.json'],'unit-console');
 await run('docker',['compose','config','--quiet'],'base-config');await run('docker',[...compose,'config','--quiet'],'c02-config');
 await run('docker',['version'],'docker-version');await run('docker',['compose','version'],'compose-version');await run(process.execPath,['--version'],'node-version');
 await run('docker',[...compose,'build'],'docker-build');started=true;await run('docker',[...compose,'up','-d','--wait'],'startup');
 const fixture=await run(process.execPath,['dist/src/c02/fixtures.js'],'fixture-console');await writeFile(root+'/fixtures.json',JSON.stringify(JSON.parse(fixture),null,2));
 await run('npm',['run','test:c02','--','--reporter=json','--outputFile='+root+'/integration.json'],'integration-console');
 const ps=await run('docker',[...compose,'ps','--format','json'],'health');await writeFile(root+'/containers.json',JSON.stringify(ps.trim().split(/\r?\n/).filter(Boolean).map(JSON.parse),null,2));
 const negatives=JSON.parse(await readFile(root+'/negative-results.json','utf8'));
 const runner=JSON.parse(await readFile(root+'/integration.json','utf8'));
 if(negatives.negativeCases<30||negatives.unauthorizedSuccesses!==0||runner.numFailedTests!==0)throw Error('C02 acceptance threshold not met');
 await writeFile(root+'/summary.json',JSON.stringify({recordedAt:new Date().toISOString(),project,profile:'C02 with controlled local OIDC provider',realGoogleVerified:false,negativeCases:negatives.negativeCases,unauthorizedSuccesses:negatives.unauthorizedSuccesses,integrationPassed:runner.numPassedTests,integrationFailed:runner.numFailedTests,positiveGroups:negatives.positiveCases,fixtures:{tenants:2,primaryUsers:3},productionCompliance:'NOT VERIFIED'},null,2));
}finally{
 if(started){await run('docker',[...compose,'logs','--no-color','--timestamps'],'services');await run('docker',[...compose,'stop'],'stop');await writeFile(root+'/cleanup.json',JSON.stringify({project,stopped:true,volumesRetained:true,noVolumeDeletion:true},null,2));}
}
console.log('C02 evidence: '+root);
