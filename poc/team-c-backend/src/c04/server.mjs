import express from 'express';
import {randomUUID, createHmac} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import pg from 'pg';
import {WebSocketServer} from 'ws';
import {AccessToken} from 'livekit-server-sdk';

const env = process.env;
const app = express();
app.disable('x-powered-by');
const sfuOrigin=env.C04_SFU_URL ? new URL(env.C04_SFU_URL).origin : '';
const sfuHttp=sfuOrigin.replace(/^ws/,'http');
const wsOrigin=env.C04_WEB_DOMAIN ? 'wss://'+env.C04_WEB_DOMAIN : 'ws://127.0.0.1:18084 ws://localhost:18084';
app.use((_req,res,next)=>{
  res.set('Content-Security-Policy', `default-src 'self'; connect-src 'self' ${wsOrigin} ${sfuOrigin} ${sfuHttp}; media-src 'self' blob:; object-src 'none'; frame-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`);
  next();
});
const pool = new pg.Pool({connectionString: env.DATABASE_URL});
await pool.query(await readFile(new URL('./schema.sql', import.meta.url), 'utf8'));
const actors = new Map();
for (const [id, org] of [['alice','a'], ['bob','a'], ['carol','a'], ['outsider','b']]) {
  const token = env['C04_' + id.toUpperCase()];
  if (!token || token.length < 20 || actors.has(token)) throw new Error('Set distinct C04 fixture tokens (20+ characters)');
  actors.set(token, {id, org});
}
const benchTokens = env.C04_BENCH_TOKENS
  ? env.C04_BENCH_TOKENS.split(',')
  : env.C04_BENCH==='1' ? Array.from({length:50},(_,i)=>'local-c04-benchmark-token-'+i) : [];
const benchRoom = env.C04_BENCH_TOKENS ? 'bench' : 'group';
if (benchTokens.length) {
  if (benchTokens.length!==50 || new Set(benchTokens).size!==50 ||
      benchTokens.some(token=>token.length<20 || actors.has(token))) throw Error('Invalid C04 load fixture tokens');
  if (benchRoom==='bench') await pool.query(`INSERT INTO rooms VALUES ('bench','a','group','Load fixture') ON CONFLICT DO NOTHING`);
  for (const [i, token] of benchTokens.entries()) {
    const id = 'bench'+i;
    actors.set(token, {id, org:'a'});
    await pool.query('INSERT INTO members VALUES ($1,$2) ON CONFLICT DO NOTHING',[benchRoom,id]);
  }
}
const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;
const cursor = /^(0|[1-9][0-9]{0,17})$/;
const allowedMime = new Set(['image/jpeg','image/png','image/webp','application/pdf','text/plain','text/markdown','application/octet-stream']);
const error = (status, code) => Object.assign(new Error(code), {status, code});
function auth(req, res, next) {
  req.actor = actors.get(/^Bearer (\S+)$/.exec(req.get('authorization') || '')?.[1]);
  if (!req.actor) return next(error(401,'unauthorized'));
  next();
}
async function roomAccess(room, actor) {
  if (typeof room !== 'string' || room.length > 80) throw error(404,'room_not_found');
  const {rows} = await pool.query(
    'SELECT r.* FROM rooms r JOIN members m ON m.room=r.id WHERE r.id=$1 AND r.org=$2 AND m.actor=$3',
    [room,actor.org,actor.id]);
  if (!rows.length) throw error(404,'room_not_found');
  return rows[0];
}
function history(room, after, count) {
  if (typeof after!=='string' || !cursor.test(after)) throw error(400,'invalid_cursor');
  return pool.query('SELECT * FROM messages WHERE room=$1 AND id>$2 ORDER BY id LIMIT $3',[room,after,count]);
}
app.get('/healthz', async (_req,res) => {
  await pool.query('SELECT 1');
  res.json({ok:true});
});
app.get('/api/rooms', auth, async (req,res) => {
  const {rows} = await pool.query('SELECT r.* FROM rooms r JOIN members m ON m.room=r.id WHERE r.org=$1 AND m.actor=$2 ORDER BY r.id',
    [req.actor.org,req.actor.id]);
  res.json({actor:req.actor.id, rooms:rows});
});
app.get('/api/rooms/:room/history',auth,async (req,res) => {
  await roomAccess(req.params.room,req.actor);
  const {rows} = await history(req.params.room,req.query.after ?? '0',100);
  res.json(rows);
});
app.post('/api/rooms/:room/attachments',auth,express.raw({type:()=>true,limit:5242880}),async (req,res) => {
  const {room} = req.params;
  await roomAccess(room,req.actor);
  const mime = (req.get('content-type') || '').split(';')[0];
  const filename = (req.get('x-filename') || 'attachment').replace(/[^a-zA-Z0-9._-]/g,'_').slice(0,100);
  if (!allowedMime.has(mime) || !Buffer.isBuffer(req.body) || !req.body.length) throw error(400,'invalid_attachment');
  const {rows:[file]} = await pool.query(
    'INSERT INTO attachments(room,owner,filename,mime,data) VALUES ($1,$2,$3,$4,$5) RETURNING id,filename',
    [room,req.actor.id,filename,mime,req.body]);
  res.status(201).json(file);
});
app.get('/api/attachments/:id',auth,async (req,res) => {
  if (!uuid.test(req.params.id)) throw error(404,'attachment_not_found');
  const {rows:[file]} = await pool.query(`SELECT a.* FROM attachments a JOIN rooms r ON r.id=a.room
    JOIN members m ON m.room=r.id WHERE a.id=$1 AND r.org=$2 AND m.actor=$3
    AND (a.owner=$3 OR EXISTS(SELECT 1 FROM messages WHERE attachment=a.id))`,
    [req.params.id,req.actor.org,req.actor.id]);
  if (!file) throw error(404,'attachment_not_found');
  res.set('X-Content-Type-Options','nosniff').set('Cache-Control','private, no-store')
    .attachment(file.filename).type('application/octet-stream').send(file.data);
});
function roomIceServers(actorId) {
  const iceServers = (env.C04_STUN_URLS || '').split(',').filter(Boolean).map(urls=>({urls}));
  if (env.C04_TURN_URLS && env.C04_TURN_SECRET) {
    const username = `${Math.floor(Date.now()/1000)+300}:${actorId}`;
    const credential = createHmac('sha1',env.C04_TURN_SECRET).update(username).digest('base64');
    iceServers.push({urls:env.C04_TURN_URLS.split(','),username,credential});
  }
  return iceServers;
}
app.get('/api/rooms/:room/ice',auth,async (req,res) => {
  await roomAccess(req.params.room,req.actor);
  res.set('Cache-Control','no-store').json({iceServers:roomIceServers(req.actor.id)});
});
app.post('/api/rooms/:room/sfu',auth,async (req,res) => {
  await roomAccess(req.params.room,req.actor);
  if (!env.C04_SFU_URL || !env.C04_SFU_KEY || !env.C04_SFU_SECRET) throw error(503,'sfu_unconfigured');
  const access = new AccessToken(env.C04_SFU_KEY,env.C04_SFU_SECRET,{identity:req.actor.id,ttl:'5m'});
  access.addGrant({roomJoin:true,room:'c04-'+req.params.room,canPublish:true,canSubscribe:true,canPublishData:false});
  const grant = {url:env.C04_SFU_URL,token:await access.toJwt()};
  if (env.C04_SFU_FORCE_TURN === '1') {
    const iceServers = roomIceServers(req.actor.id).filter(server=>server.credential);
    if (!iceServers.length) throw error(503,'sfu_turn_unconfigured');
    grant.rtcConfig = {iceServers,iceTransportPolicy:'relay'};
  }
  res.set('Cache-Control','no-store').json(grant);
});
app.get('/vendor/livekit.js',(_req,res) => res.sendFile(fileURLToPath(new URL('./node_modules/livekit-client/dist/livekit-client.umd.js',import.meta.url))));
app.use(express.static(fileURLToPath(new URL('./web',import.meta.url))));
app.use((err,_req,res,_next) => {
  const status = err.status || 500;
  res.status(status).json({error:status===500?'internal_error':err.code || (status===413?'attachment_too_large':'bad_request')});
});

const server = app.listen(Number(env.PORT || 8080),'0.0.0.0');
const wss = new WebSocketServer({server,path:'/ws',maxPayload:65536});
const queues = new Map();
const calls = new Map();
function serialize(room, fn) {
  const work = (queues.get(room) || Promise.resolve()).then(fn);
  const tail = work.catch(()=>{});
  queues.set(room,tail);
  tail.then(()=>{if (queues.get(room) === tail) queues.delete(room);});
  return work;
}
function send(ws, event) {
  if (ws.readyState!==1) return;
  if (ws.bufferedAmount > 1024*1024) return ws.close(1013,'reconnect and replay');
  ws.send(JSON.stringify(event));
}
function leave(ws) {
  if (!ws.call) return;
  const peers = calls.get(ws.call);
  peers.delete(ws.peer);
  for (const peer of peers.values()) send(peer,{type:'peer-left',peer:ws.peer});
  if (!peers.size) calls.delete(ws.call);
  ws.call=null;
}
async function handle(ws, msg) {
  if (!ws.actor) {
    if (msg.type!=='auth' || !actors.has(msg.token)) return ws.close(1008,'unauthorized');
    ws.actor=actors.get(msg.token);
    send(ws,{type:'ready',actor:ws.actor.id});
    return;
  }
  if (msg.type==='leave') return leave(ws);
  if (msg.type==='unsubscribe') { ws.rooms.delete(msg.room); return; }
  if (!['subscribe','send','received','join','signal'].includes(msg.type)) throw error(400,'invalid_event');
  const room = (await roomAccess(msg.room,ws.actor)).id;
  if (msg.type==='subscribe') {
    await serialize(room,async()=>{
      const {rows} = await history(room,msg.after ?? '0',101);
      if (ws.readyState!==1) return;
      if (rows.length<=100) ws.rooms.add(room);
      send(ws,{type:'history',room,items:rows.slice(0,100),more:rows.length>100});
    });
  } else if (msg.type==='send') {
    const body = typeof msg.body==='string'?msg.body.trim():'';
    const attachment = msg.attachment ?? null;
    if (typeof msg.op!=='string' || !uuid.test(msg.op) || body.length>2000 ||
        (!body && attachment===null) ||
        (attachment!==null && (typeof attachment!=='string' || !uuid.test(attachment)))) throw error(400,'invalid_message');
    const op = msg.op.toLowerCase();
    const file = attachment?.toLowerCase() ?? null;
    await serialize(room,async()=>{
      if (file && !(await pool.query('SELECT 1 FROM attachments WHERE id=$1 AND room=$2 AND owner=$3',[file,room,ws.actor.id])).rowCount)
        throw error(404,'attachment_not_found');
      const key = [room,ws.actor.id,op];
      const {rows:[inserted]} = await pool.query(`INSERT INTO messages(room,sender,op,body,attachment)
        VALUES ($1,$2,$3,$4,$5) ON CONFLICT (room,sender,op) DO NOTHING RETURNING *`,[...key,body,file]);
      const row = inserted || (await pool.query('SELECT * FROM messages WHERE room=$1 AND sender=$2 AND op=$3',key)).rows[0];
      if (row.body!==body || row.attachment!==file) throw error(409,'idempotency_conflict');
      if (inserted) {
        const {rows} = await pool.query('SELECT actor FROM members WHERE room=$1',[room]);
        const permitted = new Set(rows.map(row=>row.actor));
        for (const client of wss.clients) if (client.rooms.has(room) && permitted.has(client.actor?.id))
          send(client,{type:'message',room,item:row});
      }
      send(ws,{type:'stored',room,id:row.id,op});
    });
  } else if (msg.type==='received') {
    if (!ws.rooms.has(room) || typeof msg.id!=='string' || !cursor.test(msg.id)) throw error(400,'invalid_receipt');
    const {rows:[row]} = await pool.query('SELECT sender,op FROM messages WHERE room=$1 AND id=$2',[room,msg.id]);
    if (!row || row.sender===ws.actor.id) return;
    for (const client of wss.clients) if (client.actor?.id===row.sender && client.rooms.has(room))
      send(client,{type:'delivered',room,id:msg.id,op:row.op,recipient:ws.actor.id});
  } else if (msg.type==='join') {
    if (ws.call===room) return;
    const peers = calls.get(room) || new Map();
    if (peers.size>=6) throw error(409,'mesh_full');
    leave(ws);
    ws.call=room;
    calls.set(room,peers);
    send(ws,{type:'joined',room,peer:ws.peer,peers:[...peers.keys()]});
    peers.set(ws.peer,ws);
  } else {
    if (ws.call!==room) throw error(404,'call_not_found');
    const peer = calls.get(room)?.get(msg.to);
    if (!peer || peer===ws) throw error(404,'peer_not_found');
    await roomAccess(room,peer.actor);
    send(peer,{type:'signal',room,from:ws.peer,description:msg.description,candidate:msg.candidate});
  }
}
wss.on('connection',ws=>{
  ws.rooms=new Set();
  ws.peer=randomUUID();
  let chain=Promise.resolve();
  let pending=0;
  const timer=setTimeout(()=>{if (!ws.actor) ws.close(1008,'auth timeout');},3000);
  ws.on('error',()=>ws.terminate());
  ws.on('close',()=>{clearTimeout(timer); leave(ws);});
  ws.on('message',raw=>{
    if (++pending>128) return ws.close(1013,'too many pending events');
    chain=chain.then(()=>{
      if (ws.readyState===1) return handle(ws,JSON.parse(raw));
    }).catch(err=>send(ws,{type:'error',error:err instanceof SyntaxError?'invalid_json':err.status?err.code:'internal_error'}))
      .finally(()=>pending--);
  });
});
const heartbeat=setInterval(()=>{
  for (const ws of wss.clients) {
    if (ws.alive===false) ws.terminate();
    else { ws.alive=false; ws.ping(); }
  }
},25000);
wss.on('connection',ws=>ws.on('pong',()=>{ws.alive=true;}));
process.on('SIGTERM',()=>{clearInterval(heartbeat);for(const ws of wss.clients) ws.terminate();server.close(()=>pool.end());});
