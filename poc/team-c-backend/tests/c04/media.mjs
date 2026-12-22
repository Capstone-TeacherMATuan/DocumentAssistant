import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
import {setTimeout as wait} from 'node:timers/promises';
import assert from 'node:assert/strict';
import {createHmac} from 'node:crypto';
import {base,token} from './client.mjs';

const require=createRequire(new URL('../../src/c04/package.json',import.meta.url));
const {chromium,_electron}=require('playwright-core');
const browser=await chromium.launch({channel:'chrome',headless:true,args:[
  '--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--autoplay-policy=no-user-gesture-required',
]});
let desktop;
let mobile;
const results=[];
const login=async(page,id)=>{
  await page.goto(base);
  await page.locator('#token').fill(token(id));
  await page.locator('#login button').click();
  await page.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('Connected'));
  await page.locator('#room').selectOption('group');
};
async function test(name,fn){
  if(process.env.C04_MEDIA_ONLY && !process.env.C04_MEDIA_ONLY.split(',').includes(name))return;
  try{results.push({name,status:'PASS',...await fn()});}
  catch(e){results.push({name,status:'FAIL',reason:String(e.message).split('\n').slice(0,4).join(' ')});}
}
const browserPage=async()=>{
  const context=await browser.newContext({permissions:['camera','microphone']});
  return context.newPage();
};
async function scenario(name,mode,video,ids,{relay=false,desktopLast=false,mixed=false}={}){
  await test(name,async()=>{
    const pages=[];
    try{
      for(let i=0;i<ids.length;i++){
        const useDesktop=desktopLast && i===ids.length-1 || mixed && i===1;
        const page=useDesktop?await desktop.firstWindow():mixed && i===2?mobile.contexts()[0].pages()[0]:await browserPage();
        pages.push(page);
        await login(page,ids[i]);
        await page.locator('#mode').selectOption(mode);
        if(relay)await page.locator('#relay').check();
        await page.locator(video?'#video':'#voice').click();
        await wait(650);
      }
      for(const page of pages){
        await page.waitForFunction(({n,video,mode})=>{
          const nodes=[...document.querySelectorAll('#media video,#media audio')];
          if(video)return nodes.filter(el=>el.tagName==='VIDEO' && el.videoWidth>0).length>=n;
          if(mode==='mesh')return nodes.filter(el=>el.srcObject?.getAudioTracks().length).length>=n;
          return nodes.filter(el=>el.tagName==='AUDIO' && el.srcObject?.getAudioTracks().length).length>=n-1;
        },{n:ids.length,video,mode},{timeout:15000});
      }
      // Read two samples on one monotonic measurement client.
      const page=pages[0];
      const read=async()=>{
        await page.locator('#stats').click();
        const old=await page.locator('#diagnostics').textContent();
        await page.waitForFunction(v=>{
          const text=document.querySelector('#diagnostics').textContent;
          return text.startsWith('{') && text!==v;
        },old,{timeout:4000}).catch(()=>{});
        return JSON.parse(await page.locator('#diagnostics').textContent());
      };
      const first=await read(), clock=performance.now();
      await wait(1200);
      const second=await read(), windowMs=performance.now()-clock;
      const pairs=second.peers?.flatMap(peer=>peer.rows.filter(row=>row.type==='selected-pair'));
      if(relay)assert.ok(pairs?.length && pairs.every(pair=>pair.local==='relay'));
      if(mode==='mesh' && !relay)assert.ok(pairs?.length && pairs.every(pair=>pair.local==='host'));
      if(mode==='sfu')assert.equal(second.participants,ids.length);
      await page.locator('#mute').click();
      await page.waitForFunction(()=>document.querySelector('#mute').textContent==='Unmute');
      if(video){
        await page.locator('#camera').click();
        await page.waitForFunction(()=>document.querySelector('#camera').textContent==='Enable camera');
      }
      return {mode,video,clients:ids.length,desktopLast,mixed,relay,windowMs,first,second};
    }catch(err){
      const ui=await Promise.all(pages.map(page=>page.evaluate(()=>({
        status:document.querySelector('#status')?.textContent,
        videos:[...document.querySelectorAll('#media video')].map(el=>[el.videoWidth,el.videoHeight]),
        audio:document.querySelectorAll('#media audio').length,
      })).catch(()=>({status:'page unavailable'}))));
      throw Error(JSON.stringify({error:String(err.message).split('\n')[0],ui}));
    }finally{
      for(const page of pages){
        if(await page.locator('#leave').isEnabled().catch(()=>false))await page.locator('#leave').click().catch(()=>{});
        if(!desktopLast && !mixed || desktopLast && page!==pages.at(-1) || mixed && page===pages[0])
          await page.context().close();
      }
      await wait(350);
    }
  });
}
try{
  await test('windows-electron-chat',async()=>{
    const electronEnv={...process.env,C04_ENDPOINT:base,C04_FAKE_MEDIA:'1'};
    delete electronEnv.ELECTRON_RUN_AS_NODE;
    desktop=await _electron.launch({executablePath:require('electron'),
      args:[fileURLToPath(new URL('../../src/c04/desktop.cjs',import.meta.url))],
      env:electronEnv,timeout:15000});
    const page=await desktop.firstWindow();
    const web=await browserPage();
    try{
      await login(page,'carol');
      await login(web,'alice');
      const fixture='Synthetic desktop message '+Date.now();
      await page.locator('#body').fill(fixture);
      await page.locator('#composer button').click();
      await web.getByText(fixture,{exact:false}).waitFor({timeout:12000});
      return {electron:await desktop.evaluate(()=>process.versions.electron),browser:browser.version()};
    }finally{await web.context().close();}
  });
  await scenario('direct-p2p-video','mesh',true,['alice','bob']);
  await scenario('mesh-voice-three','mesh',false,['alice','bob','carol']);
  await scenario('mesh-video-three','mesh',true,['alice','bob','carol'],{desktopLast:!!desktop});
  await scenario('forced-turn-video','mesh',true,['alice','bob'],{relay:true});
  await scenario('sfu-video-three','sfu',true,['alice','bob','carol'],{desktopLast:!!desktop});
  if(process.env.C04_ANDROID_CDP){
    mobile=await chromium.connectOverCDP(process.env.C04_ANDROID_CDP);
    await test('android-webview-chat',async()=>{
      const page=mobile.contexts()[0].pages()[0];
      const web=await browserPage();
      try{
        await login(page,'carol'); await login(web,'alice');
        const fixture='Synthetic Android app message '+Date.now();
        await page.locator('#body').fill(fixture);
        await page.locator('#composer button').click();
        await web.getByText(fixture,{exact:false}).waitFor({timeout:12000});
        return {userAgent:await page.evaluate(()=>navigator.userAgent)};
      }finally{await web.context().close();}
    });
    if(desktop) {
      await scenario('mixed-web-desktop-android-sfu','sfu',true,['alice','bob','carol'],{mixed:true});
      await scenario('mixed-web-desktop-android-voice','sfu',false,['alice','bob','carol'],{mixed:true});
    }
  }
  await test('turn-candidate-and-credential-rejection',async()=>{
    const page=await browserPage();
    try{
      await page.goto(base);
      const username=`${Math.floor(Date.now()/1000)-3600}:alice`;
      const expired={username,credential:createHmac('sha1','c04-local-only-turn-secret').update(username).digest('base64')};
      const outcome=await page.evaluate(async ({credential,expired,stun})=>{
        const fixture=(await (await fetch('/api/rooms/group/ice',{headers:{Authorization:'Bearer '+credential}})).json()).iceServers;
        const server=fixture.find(s=>s.credential);
        const gather=(iceServers,iceTransportPolicy='relay')=>new Promise(async resolve=>{
          const pc=new RTCPeerConnection({iceServers,iceTransportPolicy});
          const types=[],errors=[];
          const done=()=>{clearTimeout(timer);pc.close();resolve({types,errors});};
          const timer=setTimeout(done,4500);
          pc.onicecandidate=({candidate})=>{if(candidate)types.push(candidate.type);else done();};
          pc.onicecandidateerror=({errorCode})=>errors.push(errorCode);
          pc.createDataChannel('test');
          try{await pc.setLocalDescription(await pc.createOffer());}catch{done();}
        });
        return {valid:await gather([server]), invalid:await gather([{...server,credential:'invalid-fixture'}]),
          expired:await gather([{...server,...expired}]), stun:stun?await gather([{urls:stun}],'all'):null};
      },{credential:token('alice'),expired,stun:process.env.C04_STUN_PROBE});
      assert.ok(outcome.valid.types.includes('relay'),JSON.stringify(outcome));
      assert.ok(!outcome.invalid.types.includes('relay'),JSON.stringify(outcome));
      assert.ok(!outcome.expired.types.includes('relay'),JSON.stringify(outcome));
      return outcome;
    }finally{await page.context().close();}
  });
  await test('invalid-and-expired-sfu-token',async()=>{
    const {SignJWT}=require('jose');
    const page=await browserPage();
    try{
      await page.goto(base);
      const now=Math.floor(Date.now()/1000);
      const expiredJwt=await new SignJWT({video:{roomJoin:true,room:'c04-group'}})
        .setProtectedHeader({alg:'HS256'}).setIssuer('c04-local-key').setSubject('expired-test')
        .setNotBefore(now-7200).setExpirationTime(now-3600).sign(Buffer.from('c04-local-only-sfu-secret-at-least-32'));
      const rejected=await page.evaluate(async tokens=>{
        return Promise.all(tokens.map(async token=>{
          const room=new LivekitClient.Room();
          try{await room.connect('ws://127.0.0.1:17880',token);return false;}
          catch{return true;}
          finally{await room.disconnect();}
        }));
      },['bad-fixture-token',expiredJwt]);
      assert.deepEqual(rejected,[true,true]);
      return {invalidRejected:true,expiredRejected:true};
    }finally{await page.context().close();}
  });
  console.log(JSON.stringify({browser:browser.version(),media:'synthetic Chromium camera/microphone, 640×360 ideal, 15 fps',
    endpoint:new URL(base).host,results},null,2));
  if(results.some(row=>row.status==='FAIL'))process.exitCode=1;
}finally{await mobile?.close().catch(()=>{});await desktop?.close();await browser.close();}
