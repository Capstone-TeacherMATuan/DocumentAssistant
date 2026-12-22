import { readFile, writeFile, readdir, mkdir, access } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { root, project, assertWorkspace } from './config.mjs';
assertWorkspace();
try { await access(root); throw new Error('Evidence run already exists; choose a new C01_RUN_ID'); } catch (e) { if (e.code !== 'ENOENT') throw e; }
const run = args => execFileSync('docker', args, {encoding:'utf8',maxBuffer:16*1024*1024});
const existing = [];
for (const row of run(['ps','-a','--format','json']).trim().split(/\r?\n/).filter(Boolean).map(JSON.parse)) {
  const d = JSON.parse(run(['inspect',row.ID]))[0];
  if (d.Config.Labels?.['com.docker.compose.project'] === project) throw new Error('Project already exists');
  existing.push({id:d.Id,name:d.Name,startedAt:d.State.StartedAt,restartCount:d.RestartCount,running:d.State.Running,composeProject:d.Config.Labels?.['com.docker.compose.project']});
}
const volumes=run(['volume','ls','--format','{{.Name}}']).trim().split(/\r?\n/).filter(Boolean);
if(volumes.some(v=>v.startsWith(project+'_')))throw new Error('Existing project volumes; choose a new C01_RUN_ID');
const protectedFiles={};
for (const p of [...(await readdir('src',{recursive:true,withFileTypes:true})).filter(d=>d.isFile()).map(d=>(d.parentPath+'/'+d.name).replaceAll(String.fromCharCode(92),'/')),...(await readdir('tests')).map(n=>'tests/'+n),...(await readdir('migrations')).map(n=>'migrations/'+n),'Dockerfile','compose.yaml','compose.test.yaml','.env.example','package.json','package-lock.json','tsconfig.json','vitest.config.ts']) protectedFiles[p]=createHash('sha256').update(await readFile(p)).digest('hex');
await mkdir(root,{recursive:true});
await writeFile(root+'/baseline.json',JSON.stringify({recordedAt:new Date().toISOString(),project,protectedFiles,containers:existing,volumes},null,2));
await writeFile(root+'/compose.override.yaml','services:\n  postgres:\n    ports: !override ["127.0.0.1:38432:5432"]\n  rabbitmq:\n    ports: !override ["127.0.0.1:38772:5672", "127.0.0.1:38672:15672"]\n  gateway:\n    ports: !override ["127.0.0.1:38080:3000"]\n');
console.log('Prepared new isolated project '+project+'; historical evidence will not be overwritten.');
