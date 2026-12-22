import { describe, it } from 'vitest';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
const exec=promisify(execFile);
describe.sequential('independent Docker contention regression',()=>{
  for(const id of ['R01','R02','R03','R04','R05','R06','R07','R08']) {
    it(id+' verifies real containers and durable database/broker state',async()=>{
      await exec(process.execPath,['experiments/C01/verification/contention-probes.mjs'],{
        env:{...process.env,C01_CONTENTION_CASE:id,C01_PROBE_PREFIX:'regression-'+id},timeout:150000,maxBuffer:8*1024*1024,
      });
    },160000);
  }
});
