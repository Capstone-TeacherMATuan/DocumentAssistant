import {readFile,writeFile} from 'node:fs/promises';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {root,project,composeArgs,testEnv,assertWorkspace} from './config.mjs';
assertWorkspace();
const exec=promisify(execFile);
await exec(process.execPath,['experiments/C01/verification/setup.mjs'],{env:testEnv});
const commands=[];
let started=false;
async function run(file,args,label){
  const row={startedAt:new Date().toISOString(),command:[file==='npm'?'npm':file===process.execPath?'node':file,...args],log:label+'.txt',status:'NOT VERIFIED'};commands.push(row);
  console.log('RUN '+label);
  try {
    const command=file==='npm'&&process.platform==='win32'?{file:'cmd.exe',args:['/d','/s','/c','npm '+args.join(' ')]}:{file,args};
    const r=await exec(command.file,command.args,{env:testEnv,timeout:600000,maxBuffer:32*1024*1024});
    await writeFile(root+'/'+row.log,r.stdout+r.stderr);row.exitCode=0;row.status='PASS';console.log('PASS '+label);return r.stdout;
  } catch(e){await writeFile(root+'/'+row.log,String(e.stdout??'')+String(e.stderr??''));row.exitCode=e.code??null;row.status='FAIL';console.log('FAIL '+label);throw e;}
  finally{row.finishedAt=new Date().toISOString();await writeFile(root+'/commands.json',JSON.stringify(commands,null,2));}
}
try{
  await run('npm',['ci','--no-audit','--no-fund'],'npm-ci');
  await run('npm',['run','build'],'typecheck-build');
  await run('npm',['test','--','--reporter=default','--reporter=json','--outputFile='+root+'/unit.json'],'unit-console');
  await run('docker',['compose','config','--quiet'],'compose-base-config');
  await run('docker',[...composeArgs,'config','--quiet'],'compose-test-config');
  await run('docker',['version'],'docker-version');
  await run('docker',['compose','version'],'compose-version');
  await run(process.execPath,['--version'],'node-version');
  await run('docker',[...composeArgs,'build'],'docker-build');
  started=true;
  await run('docker',[...composeArgs,'up','-d','--wait'],'startup');
  await run('npm',['run','test:integration','--','--reporter=json','--outputFile='+root+'/integration.json'],'integration-console');
  await run(process.execPath,['experiments/C01/verification/independent-probes.mjs'],'independent-console');
  const ps=await run('docker',[...composeArgs,'ps','--format','json'],'health');
  await writeFile(root+'/containers.json',JSON.stringify(ps.trim().split(/\r?\n/).filter(Boolean).map(JSON.parse),null,2));
  await run(process.execPath,['experiments/C01/verification/finalize.mjs'],'finalize');
}finally{
  if(started){
    // Leave the new project's containers and volumes intact; stop only this run.
    await run('docker',[...composeArgs,'stop'],'stop');
    await writeFile(root+'/cleanup.json',JSON.stringify({recordedAt:new Date().toISOString(),project,action:'Stopped only this verification project; all containers/volumes retained',noVolumeDeletion:true},null,2));
  }
}
console.log('Complete: '+root+'; bounded contention verification complete; see measured scope and limitations.');
