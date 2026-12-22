import { pool } from '../db.js';
import type { PoolClient } from 'pg';
export const query=(sql:string,args:unknown[]=[])=>pool.query(sql,args);
export async function transaction<T>(fn:(c:PoolClient)=>Promise<T>){const c=await pool.connect();try{await c.query('BEGIN');const v=await fn(c);await c.query('COMMIT');return v;}catch(e){await c.query('ROLLBACK');throw e;}finally{c.release();}}
export type Context={userId?:string;tenantId?:string;sessionId?:string;trace:string};
export async function audit(ctx:Context,action:string,target:string|null,outcome:'allow'|'deny',client?:PoolClient){await (client??pool).query('INSERT INTO c02_audit(actor_id,tenant_id,action,target,outcome,correlation_id) VALUES ($1,$2,$3,$4,$5,$6)',[ctx.userId??null,ctx.tenantId??null,action,target,outcome,ctx.trace]);}
