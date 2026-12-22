import express, {type Request, type Response, type NextFunction} from 'express';
import {randomUUID} from 'node:crypto';
import {z,ZodError} from 'zod';
import swaggerUi from 'swagger-ui-express';
import type {PoolClient} from 'pg';
import {pool} from '../db.js';
import {documentSchema,payloadHash} from '../processing.js';
import {WORK,config} from '../config.js';
import {correlation} from '../http.js';
import {secret,digest,hashPassword,verifyPassword,can,type Role} from './security.js';
import {query,transaction,audit,type Context} from './store.js';
import {installOidc} from './oidc.js';
import {openapi} from './openapi.js';
export class ApiError extends Error{constructor(public status:number,public code:string){super(code);}}
export const reject=(status:number,code:string):never=>{throw new ApiError(status,code);};
export const app=express();app.disable('x-powered-by');
app.use((req,res,next)=>{res.locals.ctx={trace:correlation(req.header('x-correlation-id'))} satisfies Context;res.setHeader('X-Correlation-ID',res.locals.ctx.trace);res.setHeader('Cache-Control','no-store');next();});
app.use(express.json({limit:'128kb'}));
export const ctx=(res:Response)=>res.locals.ctx as Context;
export async function authenticate(req:Request,res:Response,c?:PoolClient){
 const header=req.header('authorization');if(!header||!/^Bearer [A-Za-z0-9_-]{43}$/.test(header))reject(401,'UNAUTHENTICATED');
 const row=(await (c??pool).query("SELECT s.id AS session_id,u.id,u.email FROM c02_sessions s JOIN c02_users u ON u.id=s.user_id WHERE s.token_hash=$1 AND NOT s.revoked AND s.expires_at>now() AND NOT u.locked"+(c?' FOR SHARE OF s,u':''),[digest(header!.slice(7))])).rows[0];
 if(!row)reject(401,'UNAUTHENTICATED');ctx(res).userId=row.id;ctx(res).sessionId=row.session_id;return row;
}
const auth=async(req:Request,res:Response,next:NextFunction)=>{try{await authenticate(req,res);next();}catch(e){next(e);}};
export async function issueSession(userId:string,c?:PoolClient){const token=secret();await (c??pool).query("INSERT INTO c02_sessions(id,user_id,token_hash,expires_at) VALUES ($1,$2,$3,now()+interval '1 hour')",[randomUUID(),userId,digest(token)]);return token;}
const email=z.string().email().max(254).transform(v=>v.toLowerCase());const password=z.string().min(12).max(128);const uuid=(s:unknown)=>z.uuid().parse(s);
const dummy=await hashPassword(secret());
app.get('/health',(_req,res)=>res.json({status:'ok',profile:'C02'}));
app.get('/ready',async(_req,res)=>{await query('SELECT 1');const upstream=await fetch((process.env.DOCUMENT_URL??'http://document:3000')+'/ready',{signal:AbortSignal.timeout(3000)});res.status(upstream.ok?200:503).json({ready:upstream.ok});});
app.get('/openapi.json',(_req,res)=>res.json(openapi));app.use('/docs',swaggerUi.serve,swaggerUi.setup(openapi));
app.post('/api/auth/register',async(req,res)=>{const b=z.object({email,password}).strict().parse(req.body);const id=randomUUID();const hash=await hashPassword(b.password);const token=await transaction(async c=>{await c.query('INSERT INTO c02_users(id,email,password_hash) VALUES ($1,$2,$3)',[id,b.email,hash]);ctx(res).userId=id;await audit(ctx(res),'registration',id,'allow',c);return issueSession(id,c);});res.status(201).json({userId:id,token});});
app.post('/api/auth/login',async(req,res)=>{
 const b=z.object({email,password:z.string().min(1).max(128)}).strict().parse(req.body);
 const user=(await query('SELECT * FROM c02_users WHERE email=$1',[b.email])).rows[0];
 const valid=await verifyPassword(b.password,user?.password_hash??dummy);
 if(!user||!valid||user.locked||(user.login_blocked_until&&new Date(user.login_blocked_until)>new Date())){
  if(user){ctx(res).userId=user.id;await query("UPDATE c02_users SET failures=failures+1,login_blocked_until=CASE WHEN failures+1>=5 THEN now()+interval '5 minutes' ELSE login_blocked_until END WHERE id=$1",[user.id]);}
  await audit(ctx(res),'login',null,'deny');reject(401,'INVALID_CREDENTIALS');
 }
 const token=await transaction(async c=>{const fresh=(await c.query('SELECT * FROM c02_users WHERE id=$1 FOR UPDATE',[user.id])).rows[0];if(fresh.locked||(fresh.login_blocked_until&&new Date(fresh.login_blocked_until)>new Date()))reject(401,'INVALID_CREDENTIALS');await c.query('UPDATE c02_users SET failures=0,login_blocked_until=NULL WHERE id=$1',[user.id]);ctx(res).userId=user.id;await audit(ctx(res),'login',user.id,'allow',c);return issueSession(user.id,c);});res.json({userId:user.id,token});
});
app.post('/api/auth/logout',auth,async(_req,res)=>{await query('UPDATE c02_sessions SET revoked=true WHERE id=$1',[ctx(res).sessionId]);await audit(ctx(res),'logout',ctx(res).userId!,'allow');res.sendStatus(204);});
app.get('/api/auth/me',auth,async(_req,res)=>res.json({userId:ctx(res).userId,memberships:(await query('SELECT tenant_id,role FROM c02_memberships WHERE user_id=$1 AND active',[ctx(res).userId])).rows}));

type Handler=(req:Request,res:Response,c:PoolClient,role:Role)=>Promise<unknown>;
function route(method:'get'|'post'|'patch'|'delete',suffix:string,action:string,fn:Handler){app[method]('/api/tenants/:tenantId'+suffix,auth,async(req,res)=>{
 const tenant=uuid(req.params.tenantId);ctx(res).tenantId=undefined;
 let status=200,payload:unknown,empty=false;const reply=Object.create(res) as Response;
 reply.status=(v:number)=>{status=v;return reply;};reply.json=(v:unknown)=>{payload=v;return reply;};reply.sendStatus=(v:number)=>{status=v;empty=true;return reply;};
 await transaction(async c=>{
  // Serialize membership changes with tenant operations; locking and session checks
  // are inside the action transaction so completed revocation takes effect immediately.
  const t=(await c.query('SELECT * FROM c02_tenants WHERE id=$1 FOR UPDATE',[tenant])).rows[0];
  await authenticate(req,res,c);
  const membership=(await c.query('SELECT role FROM c02_memberships WHERE tenant_id=$1 AND user_id=$2 AND active',[tenant,ctx(res).userId])).rows[0];
  if(t)ctx(res).tenantId=tenant;if(!t||!membership)reject(403,'TENANT_ACCESS_DENIED');
  if(!can(membership.role,action))reject(403,'FORBIDDEN');
  if(t.debt&&['create','manage-own','invite','roles'].includes(action))reject(402,'DEBT_RESTRICTED');
  await fn(req,reply,c,membership.role);
 });
 if(empty)res.sendStatus(status);else res.status(status).json(payload);
});}
async function resource(req:Request,res:Response,c:PoolClient,kind:'document'|'job'){
 const id=uuid(kind==='document'?req.params.documentId:req.params.jobId);
 const row=(await c.query('SELECT * FROM c02_documents WHERE '+(kind==='document'?'id':'job_id')+'=$1 AND tenant_id=$2 AND NOT deleted',[id,ctx(res).tenantId])).rows[0];if(!row)reject(404,'RESOURCE_NOT_FOUND');return row;
}
route('get','/documents','read',async(_req,res,c)=>res.json({documents:(await c.query('SELECT id,name,owner_id,job_id FROM c02_documents WHERE tenant_id=$1 AND NOT deleted',[ctx(res).tenantId])).rows}));
route('post','/documents/process','create',async(req,res,c)=>{
 const b=z.object({name:z.string().min(1).max(255),text:z.string().min(1).max(64000)}).strict().parse(req.body);
 const key=z.string().regex(/^[a-zA-Z0-9._:-]{1,128}$/).parse(req.header('idempotency-key'));
 const tenant=ctx(res).tenantId!, document=documentSchema.parse(b), hash=payloadHash(document), id=randomUUID(),docId=randomUUID();
 // Tenant namespace is server-derived, length-prefixed by UUID; the same key in
 // different validated tenants cannot collide with each other or legacy C01 keys.
 const scoped='c02:'+tenant+':'+digest(key);
 const inserted=await c.query('INSERT INTO jobs(id,idempotency_key,payload_hash,correlation_id,document,max_attempts) VALUES ($1,$2,$3,$4,$5::jsonb,$6) ON CONFLICT(idempotency_key) DO NOTHING RETURNING id',[id,scoped,hash,ctx(res).trace,JSON.stringify(document),config.maxAttempts]);
 if(!inserted.rowCount){const old=(await c.query('SELECT j.id,j.payload_hash,d.id AS document_id FROM jobs j JOIN c02_documents d ON d.job_id=j.id WHERE j.idempotency_key=$1 AND d.tenant_id=$2',[scoped,tenant])).rows[0];if(!old||old.payload_hash!==hash)reject(409,'IDEMPOTENCY_CONFLICT');res.status(202).json({jobId:old.id,documentId:old.document_id});return;}
 await c.query('INSERT INTO c02_documents(id,tenant_id,owner_id,job_id,name) VALUES ($1,$2,$3,$4,$5)',[docId,tenant,ctx(res).userId,id,b.name]);
 await c.query('INSERT INTO outbox(event_key,job_id,destination,payload) VALUES ($1,$2,$3,$4::jsonb)',[id+':0',id,WORK,JSON.stringify({jobId:id,correlationId:ctx(res).trace,generation:0})]);
 await c.query("INSERT INTO events(job_id,correlation_id,kind) VALUES ($1,$2,'accepted')",[id,ctx(res).trace]);await audit(ctx(res),'document.create',docId,'allow',c);res.status(202).json({jobId:id,documentId:docId});
});
route('get','/documents/:documentId','read',async(req,res,c)=>{const d=await resource(req,res,c,'document');res.json({id:d.id,name:d.name,jobId:d.job_id,ownerId:d.owner_id});});
route('patch','/documents/:documentId','manage-own',async(req,res,c,role)=>{const d=await resource(req,res,c,'document');if(!can(role,'manage-own',d.owner_id===ctx(res).userId))reject(403,'FORBIDDEN');const b=z.object({name:z.string().min(1).max(255)}).strict().parse(req.body);await c.query('UPDATE c02_documents SET name=$1 WHERE id=$2',[b.name,d.id]);res.sendStatus(204);});
route('delete','/documents/:documentId','manage-own',async(req,res,c,role)=>{const d=await resource(req,res,c,'document');if(!can(role,'manage-own',d.owner_id===ctx(res).userId))reject(403,'FORBIDDEN');await c.query('UPDATE c02_documents SET deleted=true WHERE id=$1',[d.id]);res.sendStatus(204);});
route('get','/jobs/:jobId','read',async(req,res,c)=>{const d=await resource(req,res,c,'job');const j=(await c.query('SELECT id,status,attempts,correlation_id FROM jobs WHERE id=$1',[d.job_id])).rows[0];res.json(j);});
route('get','/jobs/:jobId/result','read',async(req,res,c)=>{const d=await resource(req,res,c,'job');const r=(await c.query('SELECT data FROM results WHERE job_id=$1',[d.job_id])).rows[0];if(!r)reject(409,'RESULT_NOT_READY');res.json({jobId:d.job_id,result:r.data});});
route('get','/members','members',async(_req,res,c)=>res.json({members:(await c.query('SELECT m.user_id,u.email,m.role,m.active FROM c02_memberships m JOIN c02_users u ON u.id=m.user_id WHERE tenant_id=$1',[ctx(res).tenantId])).rows}));
route('post','/invitations','invite',async(req,res,c)=>{const b=z.object({email,role:z.enum(['member','viewer']),expiresInSeconds:z.number().int().min(60).max(604800).default(86400)}).strict().parse(req.body);const id=randomUUID(),token=secret();await c.query("INSERT INTO c02_invitations(id,tenant_id,email,role,token_hash,expires_at,created_by) VALUES ($1,$2,$3,$4,$5,now()+$6*interval '1 second',$7)",[id,ctx(res).tenantId,b.email,b.role,digest(token),b.expiresInSeconds,ctx(res).userId]);await audit(ctx(res),'invitation.create',id,'allow',c);res.status(201).json({id,token});});
route('delete','/invitations/:invitationId','revoke',async(req,res,c)=>{const id=uuid(req.params.invitationId);const r=await c.query('UPDATE c02_invitations SET revoked=true WHERE id=$1 AND tenant_id=$2 RETURNING id',[id,ctx(res).tenantId]);if(!r.rowCount)reject(404,'INVITATION_NOT_FOUND');await audit(ctx(res),'invitation.revoke',id,'allow',c);res.sendStatus(204);});
app.post('/api/invitations/accept',auth,async(req,res)=>{
 const b=z.object({token:z.string().regex(/^[A-Za-z0-9_-]{43}$/)}).strict().parse(req.body);
 await transaction(async c=>{const found=(await c.query('SELECT tenant_id FROM c02_invitations WHERE token_hash=$1',[digest(b.token)])).rows[0];if(!found)reject(400,'INVITATION_INVALID');
 const tenant=(await c.query('SELECT * FROM c02_tenants WHERE id=$1 FOR UPDATE',[found.tenant_id])).rows[0];if(tenant.debt)reject(402,'DEBT_RESTRICTED');const u=await authenticate(req,res,c);const inv=(await c.query('SELECT * FROM c02_invitations WHERE token_hash=$1 FOR UPDATE',[digest(b.token)])).rows[0];
 if(inv.revoked||inv.accepted_by||new Date(inv.expires_at)<=new Date()||inv.email!==u.email)reject(400,'INVITATION_INVALID');
 const existing=(await c.query('SELECT active FROM c02_memberships WHERE tenant_id=$1 AND user_id=$2',[inv.tenant_id,u.id])).rows[0];if(existing?.active)reject(409,'ALREADY_MEMBER');
 await c.query('INSERT INTO c02_memberships(tenant_id,user_id,role,active) VALUES ($1,$2,$3,true) ON CONFLICT(tenant_id,user_id) DO UPDATE SET active=true,role=EXCLUDED.role',[inv.tenant_id,u.id,inv.role]);
 await c.query('UPDATE c02_invitations SET accepted_by=$1 WHERE id=$2',[u.id,inv.id]);ctx(res).tenantId=inv.tenant_id;await audit(ctx(res),'invitation.accept',inv.id,'allow',c);});res.sendStatus(204);
});
async function target(req:Request,res:Response,c:PoolClient){const id=uuid(req.params.userId);const m=(await c.query('SELECT * FROM c02_memberships WHERE tenant_id=$1 AND user_id=$2',[ctx(res).tenantId,id])).rows[0];if(!m)reject(404,'MEMBER_NOT_FOUND');return m;}
async function preserveAdmin(c:PoolClient,res:Response,m:any){if(m.role==='admin'&&m.active){const n=(await c.query("SELECT count(*)::int AS n FROM c02_memberships WHERE tenant_id=$1 AND active AND role='admin'",[ctx(res).tenantId])).rows[0].n;if(n<=1)reject(409,'LAST_ADMIN');}}
route('delete','/members/:userId','revoke',async(req,res,c)=>{const m=await target(req,res,c);await preserveAdmin(c,res,m);await c.query('UPDATE c02_memberships SET active=false WHERE tenant_id=$1 AND user_id=$2',[ctx(res).tenantId,m.user_id]);await c.query('UPDATE c02_invitations SET revoked=true WHERE tenant_id=$1 AND email=(SELECT email FROM c02_users WHERE id=$2) AND accepted_by IS NULL',[ctx(res).tenantId,m.user_id]);await audit(ctx(res),'membership.revoke',m.user_id,'allow',c);res.sendStatus(204);});
route('patch','/members/:userId','roles',async(req,res,c)=>{const b=z.object({role:z.enum(['admin','member','viewer'])}).strict().parse(req.body);const m=await target(req,res,c);if(b.role!=='admin')await preserveAdmin(c,res,m);await c.query('UPDATE c02_memberships SET role=$3 WHERE tenant_id=$1 AND user_id=$2',[ctx(res).tenantId,m.user_id,b.role]);await audit(ctx(res),'membership.role',m.user_id,'allow',c);res.sendStatus(204);});
route('post','/members/:userId/lock','lock',async(req,res,c)=>{const b=z.object({locked:z.boolean()}).strict().parse(req.body);const m=await target(req,res,c);const n=(await c.query('SELECT count(*)::int AS n FROM c02_memberships WHERE user_id=$1 AND active',[m.user_id])).rows[0].n;if(!m.active||m.user_id===ctx(res).userId||m.role==='admin'||n!==1)reject(403,'LOCK_SCOPE_DENIED');await c.query('UPDATE c02_users SET locked=$2,failures=0,login_blocked_until=NULL WHERE id=$1',[m.user_id,b.locked]);if(b.locked)await c.query('UPDATE c02_sessions SET revoked=true WHERE user_id=$1',[m.user_id]);await audit(ctx(res),b.locked?'account.lock':'account.unlock',m.user_id,'allow',c);res.sendStatus(204);});
route('get','/audit','audit',async(_req,res,c)=>res.json({events:(await c.query('SELECT actor_id,tenant_id,action,target,outcome,correlation_id,created_at FROM c02_audit WHERE tenant_id=$1 ORDER BY id DESC LIMIT 200',[ctx(res).tenantId])).rows}));
installOidc(app);
app.use((_req,_res,next)=>next(new ApiError(404,'NOT_FOUND')));
app.use(async(err:any,req:Request,res:Response,_next:NextFunction)=>{const status=err instanceof ApiError?err.status:err instanceof ZodError||err.type==='entity.parse.failed'?400:err.code==='23505'?409:503;const code=err instanceof ApiError?err.code:status===400?'VALIDATION_ERROR':status===409?'CONFLICT':'UNAVAILABLE';try{await audit(ctx(res),status===401?'authentication.denied':'permission.denied',req.path.replace(/[A-Za-z0-9_-]{43}/g,'[redacted]'),'deny');}catch{}res.status(status).json({error:{code,correlationId:ctx(res).trace}});});
app.listen(config.port,()=>console.log('C02 authenticated gateway ready'));
