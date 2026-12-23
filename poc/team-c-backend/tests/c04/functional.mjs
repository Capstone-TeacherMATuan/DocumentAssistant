import test from 'node:test';
import assert from 'node:assert/strict';
import {once} from 'node:events';
import {base,by,http,open,op,token} from './client.mjs';

test('C04 HTTP and WebSocket: isolation, signaling, idempotency, receipts and replay',async t=>{
  const bad=await open('invalid-test-token');
  assert.equal((await once(bad.ws,'close'))[0],1008);
  const connect=async id=>{
    const c=await open(token(id));
    t.after(()=>c.ws.close());
    await c.next(by('ready'));
    return c;
  };
  const alice=await connect('alice'),bob=await connect('bob'),carol=await connect('carol'),out=await connect('outsider');
  for(const client of [carol,out]){
    for(const room of ['dm','doc']){
      client.send({type:'subscribe',room});
      assert.equal((await client.next(by('error'))).error,'room_not_found');
    }
    client.send({type:'join',room:'dm'});
    assert.equal((await client.next(by('error'))).error,'room_not_found');
  }
  assert.equal((await http('/api/rooms/doc/history',{id:'outsider'})).status,404);
  assert.equal((await http('/api/rooms/doc/ice',{id:'carol'})).status,404);
  assert.equal((await http('/api/rooms/dm/sfu',{id:'outsider',method:'POST'})).status,404);
  const grant=await (await http('/api/rooms/dm/sfu',{id:'alice',method:'POST'})).json();
  assert.equal(JSON.parse(Buffer.from(grant.token.split('.')[1],'base64url')).video.room,'c04-dm');
  const ice=await (await http('/api/rooms/dm/ice',{id:'alice'})).json();
  assert.ok(ice.iceServers.some(server=>server.username?.endsWith(':alice') && server.credential));
  for(const c of [alice,bob]){
    c.send({type:'subscribe',room:'dm'});
    let page;
    do {
      page=await c.next(by('history','dm'));
      if(page.more)c.send({type:'subscribe',room:'dm',after:page.items.at(-1).id});
    }while(page.more);
  }
  const upload=(mime,body,filename='fixture.txt')=>http('/api/rooms/dm/attachments',{id:'alice',method:'POST',body,
    headers:{'Content-Type':mime,'X-Filename':filename}});
  assert.equal((await upload('text/html','fixture')).status,400);
  assert.equal((await upload('text/plain',Buffer.alloc(5242881))).status,413);
  const result=await upload('text/markdown','# Synthetic fixture','fixture.md');
  assert.equal(result.status,201);
  const file=await result.json();
  assert.equal(file.filename,'fixture.md');
  assert.equal((await http('/api/attachments/'+file.id,{id:'bob'})).status,404);
  const send={type:'send',room:'dm',op:op(),body:'synthetic C04 fixture',attachment:file.id};
  alice.send(send);
  const received=await bob.next(by('message','dm'));
  const stored=await alice.next(by('stored','dm'));
  assert.equal(stored.id,received.item.id);
  bob.send({type:'received',room:'dm',id:stored.id});
  assert.equal((await alice.next(by('delivered','dm'))).recipient,'bob');
  const download=await http('/api/attachments/'+file.id,{id:'bob'});
  assert.match(download.headers.get('content-disposition'),/^attachment; filename="fixture\.md"$/);
  assert.equal(await download.text(),'# Synthetic fixture');
  assert.equal((await http('/api/attachments/'+file.id,{id:'carol'})).status,404);
  assert.equal((await http('/api/attachments/'+file.id,{id:'outsider'})).status,404);
  alice.send(send);
  assert.equal((await alice.next(by('stored','dm'))).id,stored.id);
  alice.send({...send,body:'different'});
  assert.equal((await alice.next(by('error'))).error,'idempotency_conflict');
  bob.ws.close();
  await once(bob.ws,'close');
  alice.send({...send,op:op(),body:'while offline'});
  const offline=await alice.next(by('stored','dm'));
  const back=await connect('bob');
  back.send({type:'subscribe',room:'dm',after:stored.id});
  const replay=await back.next(by('history','dm'));
  assert.deepEqual(replay.items.map(item=>item.id),[offline.id]);
  assert.ok(!carol.events.some(by('message')) && !out.events.some(by('message')));
  alice.send({type:'join',room:'dm'});
  const joined=await alice.next(by('joined','dm'));
  back.send({type:'join',room:'dm'});
  assert.deepEqual((await back.next(by('joined','dm'))).peers,[joined.peer]);
  back.send({type:'signal',room:'dm',to:joined.peer,description:{type:'offer',sdp:'synthetic fixture'}});
  assert.equal((await alice.next(by('signal','dm'))).description.type,'offer');
  back.send({type:'leave'});
  await alice.next(by('peer-left'));
  const persisted=await (await http('/api/rooms/dm/history?after='+stored.id,{id:'bob'})).json();
  assert.equal(persisted.filter(item=>item.op===send.op).length,0);
  alice.send({type:'send',room:'doc',op:op(),body:'Synthetic document comment'});
  const comment=await alice.next(by('stored','doc'));
  const discussion=await (await http('/api/rooms/doc/history',{id:'bob'})).json();
  assert.ok(discussion.some(item=>item.id===comment.id && item.body==='Synthetic document comment'));
  console.log('environment endpoint:',new URL(base).host);
});
