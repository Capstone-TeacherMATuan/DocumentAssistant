import {createRequire} from 'node:module';
import {randomUUID} from 'node:crypto';
const require=createRequire(new URL('../../src/c04/package.json',import.meta.url));
const WebSocket=require('ws');
export const base=process.env.C04_ENDPOINT || 'http://127.0.0.1:18084';
export const token=id=>process.env['C04_'+id.toUpperCase()] || `c04-local-${id}-fixture-token`;
export const op=randomUUID;
export function http(path,{id,method='GET',body,headers={}}={}){
  return fetch(base+path,{method,body,headers:{...headers,...(id?{Authorization:'Bearer '+token(id)}:{})}});
}
export async function open(credential){
  const ws=new WebSocket(base.replace(/^http/,'ws')+'/ws');
  const events=[];
  const subscribers=new Set();
  ws.on('message',raw=>{
    const v=JSON.parse(raw);
    for(const fn of subscribers)fn(v);
    if(keep) events.push(v);
  });
  let keep=true;
  await new Promise((resolve,reject)=>{
    ws.once('open',resolve);ws.once('error',reject);
  });
  const send=data=>ws.send(JSON.stringify(data));
  send({type:'auth',token:credential});
  async function next(predicate,timeout=5000){
    const deadline=performance.now()+timeout;
    while(performance.now()<deadline){
      const index=events.findIndex(predicate);
      if(index>=0) return events.splice(index,1)[0];
      await new Promise(r=>setTimeout(r,4));
    }
    throw Error('Timed out waiting for WebSocket event');
  }
  return {ws,events,send,next,on:fn=>subscribers.add(fn),discard:()=>{keep=false;events.length=0;}};
}
export const by=(type,room)=>event=>event.type===type && (room===undefined || event.room===room);
