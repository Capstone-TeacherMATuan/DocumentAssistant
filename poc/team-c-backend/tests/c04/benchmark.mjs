import os from 'node:os';
import {setTimeout as wait} from 'node:timers/promises';
import {base,by,open,op} from './client.mjs';

const n=50, count=500, interval=20;
const room=process.env.C04_BENCH_ROOM || 'group';
const credentials=process.env.C04_BENCH_TOKENS?.split(',');
if(credentials && credentials.length!==n)throw Error('Provide 50 benchmark tokens');
const clients=[];
const ledger=new Map();
let duplicates=0, errors=0, received=0, acknowledged=0, stored=0, peak=0, live=0;
const latency=[];
const endToEnd=[];
try{
  for(let i=0;i<n;i++) clients.push(await open(credentials?.[i] || 'local-c04-benchmark-token-'+i));
  await Promise.all(clients.map(async (c,i)=>{
    const ready=await c.next(by('ready'));
    c.actor=ready.actor;
    c.send({type:'subscribe',room});
    for(let pages=0; ;pages++){
      if(pages>100)throw Error('Use a fresh C04 load fixture room');
      const history=await c.next(by('history',room));
      if(!history.more)break;
      c.send({type:'subscribe',room,after:history.items.at(-1).id});
    }
    live++;peak=Math.max(peak,live);
    c.ws.on('close',()=>{live--;});
    c.discard();
    c.on(event=>{
      if(event.type==='error'){errors++;return;}
      if(event.type==='stored' && ledger.has(event.op)){stored++;return;}
      const entry=ledger.get(event.item?.op ?? event.op);
      if(!entry)return;
      if(event.type==='message' && i!==entry.sender){
        if(entry.seen.has(i))duplicates++;
        else {entry.seen.add(i);received++;}
        if(i===entry.target && !entry.targetReceived){
          entry.targetReceived=true;
          endToEnd.push(performance.now()-entry.at);
          c.send({type:'received',room,id:event.item.id});
        }
      }
      if(event.type==='delivered' && i===entry.sender && event.recipient===clients[entry.target].actor && !entry.acked){
        entry.acked=true;acknowledged++;latency.push(performance.now()-entry.at);
      }
    });
  }));
  const start=performance.now();
  for(let j=0;j<count;j++){
    await wait(Math.max(0,start+j*interval-performance.now()));
    const id=op(), sender=j%n;
    ledger.set(id,{sender,target:(sender+1)%n,at:performance.now(),seen:new Set()});
    clients[sender].send({type:'send',room,op:id,body:'synthetic SLO-09 message '+j});
  }
  const expected=count*(n-1);
  const deadline=performance.now()+10000;
  while(performance.now()<deadline && (acknowledged<count || received<expected || stored<count))await wait(25);
  const duration=(performance.now()-start)/1000;
  const quantiles=values=>{
    const ordered=[...values].sort((a,b)=>a-b);
    const pct=p=>ordered[Math.ceil(ordered.length*p)-1] ?? null;
    return {p50:pct(.5),p95:pct(.95),p99:pct(.99),max:ordered.at(-1) ?? null};
  };
  const recipient=quantiles(endToEnd), roundtrip=quantiles(latency);
  const successful=peak===n && received===expected && acknowledged===count && stored===count && !errors && !duplicates;
  const status=successful && recipient.p95<=500?(recipient.p95<=200?'STRETCH PASS':'PASS'):'FAIL';
  console.log(JSON.stringify({status,endpoint:new URL(base).host,room,peak,uniqueSent:count,expectedRecipientDeliveries:expected,
    recipientDeliveries:received,designatedRecipientAcks:acknowledged,stored,duplicates,missing:expected-received,errors,
    errorRate:(count-acknowledged)/count,sendRateTarget:1000/interval,durationSeconds:duration,throughput:count/duration,
    senderToDesignatedRecipientMs:recipient,senderReceiptRoundtripMs:roundtrip,
    measurement:'single process monotonic clock at send and designated recipient onmessage; recipient sends receipt; no DOM',
    workload:'one 50-member room, 49 remote deliveries per message, round-robin sender and designated recipient',
    host:{platform:os.platform(),cpu:os.cpus()[0]?.model,logicalCpus:os.cpus().length,ramBytes:os.totalmem(),node:process.version}},null,2));
  if(status==='FAIL')process.exitCode=1;
}finally{for(const c of clients)c.ws.close();}
