import {Media} from './media.js';

const ui = Object.fromEntries([...document.querySelectorAll('[id]')].map(el=>[el.id,el]));
let token, actor, socket, room, generation=0, reconnect, ready=false;
const rooms = new Map();
const pending = new Map();
let events = Promise.resolve();
const report = value=>ui.status.textContent=value;
const post = value=>{if(socket?.readyState===WebSocket.OPEN) socket.send(JSON.stringify(value));};
const media = new Media(ui.media,post,report,message=>{
  controls(false);
  report(message);
});
const state = id=>{
  if(!rooms.has(id)) rooms.set(id,{messages:new Map(),after:'0',synced:false});
  return rooms.get(id);
};
async function api(path,options={}) {
  const response=await fetch(path,{...options,headers:{...options.headers,Authorization:'Bearer '+token}});
  if(!response.ok) throw Error((await response.json()).error || response.statusText);
  return response;
}
function display() {
  ui.messages.replaceChildren();
  if(!room) return;
  for(const msg of state(room).messages.values()){
    const line=document.createElement('li');
    line.textContent=`${msg.sender} · ${new Date(msg.sent_at).toLocaleTimeString()} — ${msg.body}`;
    if(msg.attachment){
      const button=document.createElement('button');
      button.textContent='Download attachment';
      button.onclick=async()=>{
        try {
          const res=await api('/api/attachments/'+msg.attachment);
          const name=/filename="([^"]+)"/.exec(res.headers.get('content-disposition') || '')?.[1] || 'attachment';
          if(globalThis.C04Save){
            const reader=new FileReader();
            reader.onload=()=>globalThis.C04Save.postMessage(JSON.stringify({name,bytes:reader.result.split(',')[1]}));
            reader.readAsDataURL(await res.blob());
            return;
          }
          const blob=URL.createObjectURL(await res.blob());
          const link=document.createElement('a');
          link.href=blob;
          link.download=name;
          link.click();
          setTimeout(()=>URL.revokeObjectURL(blob),30000);
        } catch(err){report(err.message);}
      };
      line.append(button);
    }
    ui.messages.append(line);
  }
  ui.messages.scrollTop=ui.messages.scrollHeight;
}
function consume(id,items){
  const entry=state(id);
  for(const msg of items){
    entry.messages.set(msg.id,msg);
    if(BigInt(msg.id)>BigInt(entry.after)) entry.after=msg.id;
  }
  if(id===room) display();
}
function subscribe(){
  if(!room || !ready) return;
  state(room).synced=false;
  post({type:'subscribe',room,after:state(room).after});
}
function connect(){
  const myGeneration=++generation;
  const ws=new WebSocket(location.origin.replace(/^http/,'ws')+'/ws');
  socket=ws;
  ws.onopen=()=>post({type:'auth',token});
  ws.onmessage=({data})=>{
    events=events.then(async()=>{
      if(myGeneration!==generation) return;
      const msg=JSON.parse(data);
      if(msg.type==='ready'){ready=true;report('Connected as '+actor);subscribe();}
      if(msg.type==='history'){
        consume(msg.room,msg.items);
        if(msg.room===room){
          if(msg.more) subscribe();
          else {
            state(room).synced=true;
            for(const outgoing of pending.values()) if(outgoing.room===room) post(outgoing);
          }
        }
      }
      if(msg.type==='message'){
        consume(msg.room,[msg.item]);
        if(msg.item.sender!==actor) post({type:'received',room:msg.room,id:msg.item.id});
      }
      if(msg.type==='stored') pending.delete(msg.op);
      if(msg.type==='delivered') report('Delivered to '+msg.recipient);
      if(msg.type==='error') report(msg.error);
      if(['joined','signal','peer-left'].includes(msg.type)) await media.event(msg);
    }).catch(err=>report(err.message));
  };
  ws.onclose=({code})=>{
    if(myGeneration!==generation) return;
    ready=false;
    media.leave(false);
    controls(false);
    if(code===1008){report('Session rejected');return;}
    report('Disconnected · reconnecting (rejoin media manually)');
    reconnect=setTimeout(connect,900);
  };
}
ui.login.onsubmit=async e=>{
  e.preventDefault();
  clearTimeout(reconnect);
  generation++;
  ready=false;
  media.leave();
  controls(false);
  socket?.close();
  token=ui.token.value;
  ui.token.value='';
  rooms.clear();pending.clear();ui.workspace.hidden=true;
  try{
    const membership=await (await api('/api/rooms')).json();
    actor=membership.actor;
    ui.callAccount.textContent=actor;
    ui.room.replaceChildren(...membership.rooms.map(r=>new Option(r.label,r.id)));
    room=ui.room.value;
    ui.workspace.hidden=false;
    display();
    connect();
  }catch(err){report(err.message);}
};
ui.room.onchange=()=>{
  media.leave();
  controls(false);
  post({type:'unsubscribe',room});
  room=ui.room.value;
  display();subscribe();
};
ui.composer.onsubmit=async e=>{
  e.preventDefault();
  const target=room;
  if(!state(target).synced || !ready) return report('Wait for history sync');
  const file=ui.cameraFile.files[0] || ui.file.files[0];
  const body=ui.body.value.trim();
  if(!body && !file) return;
  if(pending.size>=100) return report('Too many pending messages');
  const submit=e.submitter;
  if(submit) submit.disabled=true;
  try{
    let attachment;
    if(file){
      if(file.size>5242880) throw Error('Attachment exceeds 5 MiB');
      const res=await api(`/api/rooms/${target}/attachments`,{method:'POST',body:file,headers:{
        'Content-Type':file.type || 'application/octet-stream','X-Filename':file.name.replace(/[^a-zA-Z0-9._-]/g,'_')}});
      attachment=(await res.json()).id;
    }
    const msg={type:'send',room:target,op:crypto.randomUUID(),body,attachment};
    pending.set(msg.op,msg);
    post(msg);
    ui.composer.reset();
  }catch(err){report(err.message);}
  finally{if(submit) submit.disabled=false;}
};
function controls(active,video=false){
  for(const el of [ui.mute,ui.leave,ui.stats]) el.disabled=!active;
  ui.camera.disabled=!active || !video;
  for(const el of [ui.voice,ui.video,ui.mode,ui.relay]) el.disabled=active;
  ui.mute.textContent='Mute';ui.camera.textContent='Disable camera';
}
async function call(video){
  if(!ready || media.active) return;
  controls(true,video);
  try{
    const mode=ui.mode.value;
    const config=await (await api(`/api/rooms/${room}/${mode==='mesh'?'ice':'sfu'}`,
      {method:mode==='mesh'?'GET':'POST'})).json();
    await media.join({mode,room,video,relay:ui.relay.checked,...config});
    if(mode==='sfu' && media.active) ui.mute.disabled=![...media.tracks].some(track=>track.kind==='audio');
  }catch(err){media.leave();controls(false);report(err.message);}
}
ui.voice.onclick=()=>call(false);
ui.video.onclick=()=>call(true);
ui.leave.onclick=()=>{media.leave();controls(false);report('Call left');};
ui.mute.onclick=async()=>{try{ui.mute.textContent=await media.toggle('audio')?'Mute':'Unmute';}catch(err){report(err.message);}};
ui.camera.onclick=async()=>{try{ui.camera.textContent=await media.toggle('video')?'Disable camera':'Enable camera';}catch(err){report(err.message);}};
ui.stats.onclick=async()=>{try{ui.diagnostics.textContent=JSON.stringify(await media.stats(),null,2);}catch(err){report(err.message);}};
window.addEventListener('pagehide',()=>{media.leave();socket?.close();});
