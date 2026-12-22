import { writeFile } from 'node:fs/promises';
import { pool,until,root,snapshot } from './probe-lib.mjs';

const ids=(await pool.query("SELECT id FROM jobs WHERE status IN ('pending','processing')")).rows.map(r=>r.id);
await until(async()=>(await pool.query("SELECT count(*)::int AS n FROM jobs WHERE status IN ('pending','processing')")).rows[0].n,n=>n===0);
await writeFile(`${root}/interrupted-probe-recovered.json`,JSON.stringify({recordedAt:new Date().toISOString(),jobs:await Promise.all(ids.map(snapshot))},null,2));
console.log('All interrupted verification jobs recovered.');
await pool.end();
