import * as oidc from 'openid-client';
import type {Express,Request,Response} from 'express';
import {secret,digest} from './security.js';
import {query,transaction,audit} from './store.js';
import {authenticate,ctx,issueSession,reject,ApiError} from './server.js';
const issuer=process.env.C02_OIDC_ISSUER??'https://accounts.google.com';
const clientId=process.env.C02_OIDC_CLIENT_ID??'';
const appBase=process.env.C02_PUBLIC_URL??'http://localhost:48080';
const redirect=appBase+'/api/oidc/callback';
const mock=process.env.C02_OIDC_MODE==='mock';
let configuration:Promise<oidc.Configuration>|undefined;
function provider(){if(!clientId)reject(503,'OIDC_NOT_CONFIGURED');return configuration??=(async()=>{
 const url=new URL(issuer);if(url.protocol!=='https:'&&!(mock&&['oidc','127.0.0.1','localhost'].includes(url.hostname)))reject(503,'OIDC_HTTPS_REQUIRED');
 const execute=[oidc.enableNonRepudiationChecks];if(mock)execute.push(oidc.allowInsecureRequests);
 const c=await oidc.discovery(url,clientId,{...(process.env.C02_OIDC_CLIENT_SECRET?{client_secret:process.env.C02_OIDC_CLIENT_SECRET}:{}),id_token_signed_response_alg:'RS256'},undefined,{execute});c.timeout=5;return c;
})();}
function browser(req:Request){const raw=req.header('cookie')?.split(';').map(s=>s.trim()).find(s=>s.startsWith('c02_oidc='))?.slice(9);return raw&&/^[A-Za-z0-9_-]{43}$/.test(raw)?raw:undefined;}
export function installOidc(app:Express){
 const start=(mode:'login'|'link')=>async(req:Request,res:Response)=>{
  if(mode==='link')await authenticate(req,res);
  const state=oidc.randomState(),nonce=oidc.randomNonce(),verifier=oidc.randomPKCECodeVerifier(),binding=secret();
  const c=await provider();const challenge=await oidc.calculatePKCECodeChallenge(verifier);
  await query("INSERT INTO c02_oidc_transactions(state_hash,browser_hash,nonce,verifier,user_id,session_id,mode,expires_at) VALUES ($1,$2,$3,$4,$5,$6,$7,now()+interval '5 minutes')",[digest(state),digest(binding),nonce,verifier,ctx(res).userId??null,ctx(res).sessionId??null,mode]);
  res.cookie('c02_oidc',binding,{httpOnly:true,sameSite:'lax',secure:appBase.startsWith('https:'),maxAge:300000,path:'/api/oidc'});
  const url=oidc.buildAuthorizationUrl(c,{redirect_uri:redirect,scope:'openid email',state,nonce,code_challenge:challenge,code_challenge_method:'S256'});
  res.json({authorizationUrl:url.href});
 };
 app.post('/api/oidc/login',start('login'));app.post('/api/oidc/link',start('link'));
 app.get('/api/oidc/callback',async(req,res)=>{
  const state=typeof req.query.state==='string'?req.query.state:'';const binding=browser(req);
  if(!binding||!state)reject(400,'OIDC_INVALID');
  // Consume the browser-bound transaction once, including on rejected exchanges.
  const t=(await query('UPDATE c02_oidc_transactions SET used=true WHERE state_hash=$1 AND browser_hash=$2 AND NOT used AND expires_at>now() RETURNING *',[digest(state),digest(binding!)])).rows[0];if(!t)reject(400,'OIDC_INVALID');
  let claims:ReturnType<oidc.TokenEndpointResponseHelpers['claims']>;
  try{const c=await provider();const tokens=await oidc.authorizationCodeGrant(c,new URL(req.originalUrl,appBase),{pkceCodeVerifier:t.verifier,expectedState:state,expectedNonce:t.nonce,idTokenExpected:true});claims=tokens.claims();if(!claims?.sub)reject(400,'OIDC_INVALID');}catch{await audit(ctx(res),'oauth.validation',null,'deny');throw new ApiError(400,'OIDC_INVALID');}
  const identity=claims!;
  const result=await transaction(async c=>{
   if(t.mode==='link'){
    let current;
    if(req.header('authorization'))current=await authenticate(req,res,c);
    else {current=(await c.query('SELECT u.id,s.id AS session_id FROM c02_sessions s JOIN c02_users u ON u.id=s.user_id WHERE s.id=$1 AND NOT s.revoked AND s.expires_at>now() AND NOT u.locked FOR SHARE OF s,u',[t.session_id])).rows[0];if(!current)reject(401,'UNAUTHENTICATED');ctx(res).userId=current.id;ctx(res).sessionId=current.session_id;}
    if(current.id!==t.user_id||ctx(res).sessionId!==t.session_id)reject(401,'OIDC_LINK_SESSION_CHANGED');
    const existing=(await c.query('SELECT user_id FROM c02_external_identities WHERE issuer=$1 AND subject=$2',[issuer,identity.sub])).rows[0];
    if(existing)reject(409,'IDENTITY_ALREADY_LINKED');
    await c.query('INSERT INTO c02_external_identities(issuer,subject,user_id) VALUES ($1,$2,$3)',[issuer,identity.sub,current.id]);await audit(ctx(res),'oauth.link',current.id,'allow',c);return {linked:true};
   }
   const linked=(await c.query('SELECT u.id,u.locked FROM c02_external_identities i JOIN c02_users u ON u.id=i.user_id WHERE i.issuer=$1 AND i.subject=$2 FOR SHARE OF u',[issuer,identity.sub])).rows[0];
   // Never create or link an identity based on matching email, even if verified.
   if(!linked)reject(409,'EXPLICIT_LINK_REQUIRED');if(linked.locked)reject(401,'UNAUTHENTICATED');ctx(res).userId=linked.id;await audit(ctx(res),'login',linked.id,'allow',c);return {userId:linked.id,token:await issueSession(linked.id,c)};
  });
  res.clearCookie('c02_oidc',{path:'/api/oidc'});res.json(result);
 });
}
