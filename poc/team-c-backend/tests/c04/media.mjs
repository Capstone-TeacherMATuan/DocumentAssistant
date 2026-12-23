import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
import {setTimeout as wait} from 'node:timers/promises';
import assert from 'node:assert/strict';
import {createHmac} from 'node:crypto';
import {base,token} from './client.mjs';

const require=createRequire(new URL('../../src/c04/package.json',import.meta.url));
const {chromium,_electron}=require('playwright-core');
const only=new Set((process.env.C04_MEDIA_ONLY || '').split(',').map(name=>name.trim()).filter(Boolean));
if([...only].some(name=>name.includes('android')) && !process.env.C04_ANDROID_CDP)
  throw Error('Set C04_ANDROID_CDP to the Android WebView inspector before running Android cases');
const browser=await chromium.launch({channel:'chrome',headless:true,args:[
  '--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--autoplay-policy=no-user-gesture-required',
]});
let desktop;
let mobile;
const results=[];
const selected=name=>!only.size || only.has(name);
const login=async(page,id)=>{
  await page.goto(base);
  await page.locator('#token').fill(token(id));
  await page.locator('#login button').click();
  await page.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('Connected'));
  await page.locator('#room').selectOption('group');
};
async function test(name,fn){
  if(!selected(name))return;
  try{results.push({name,status:'PASS',...await fn()});}
  catch(e){results.push({name,status:'FAIL',reason:String(e.message).split('\n').slice(0,4).join(' ')});}
}
const browserPage=async()=>{
  const context=await browser.newContext({permissions:['camera','microphone']});
  return context.newPage();
};
async function chatBetween(first,second){
  for(const [sender,recipient] of [[first,second],[second,first]]){
    const message='Synthetic chat '+crypto.randomUUID();
    await sender.locator('#body').fill(message);
    await sender.locator('#composer button').click();
    await recipient.getByText(message,{exact:false}).waitFor({timeout:12000});
  }
  return {directions:2};
}
async function scenario(name,mode,video,ids,{relay=false,desktopLast=false,androidLast=false,mixed=false}={}){
  await test(name,async()=>{
    const pages=[];
    try{
      for(let i=0;i<ids.length;i++){
        const useDesktop=desktopLast && i===ids.length-1 || mixed && i===1;
        const useAndroid=androidLast && i===ids.length-1 || mixed && i===2;
        const page=useDesktop?await desktop.firstWindow():useAndroid?mobile.contexts()[0].pages()[0]:await browserPage();
        pages.push(page);
        await login(page,ids[i]);
        await page.locator('#mode').selectOption(mode);
        if(relay)await page.locator('#relay').check();
        await page.locator(video?'#video':'#voice').click();
        await wait(650);
      }
      for(const page of pages){
        await page.waitForFunction(({n,video,mode,expectMixedAudio})=>{
          const nodes=[...document.querySelectorAll('#media video,#media audio')];
          if(video){
            const videoReady=nodes.filter(el=>el.tagName==='VIDEO' && el.videoWidth>0).length>=n;
            const audioReady=nodes.filter(el=>el.tagName==='AUDIO' && el.srcObject?.getAudioTracks().length).length>=n-1;
            return videoReady && (!expectMixedAudio || audioReady);
          }
          if(mode==='mesh')return nodes.filter(el=>el.srcObject?.getAudioTracks().length).length>=n;
          return nodes.filter(el=>el.tagName==='AUDIO' && el.srcObject?.getAudioTracks().length).length>=n-1;
        },{n:ids.length,video,mode,expectMixedAudio:mixed && process.env.C04_ANDROID_FAKE_MEDIA==='1'},{timeout:20000});
      }
      const platforms=mixed?['Chrome','Electron','Android WebView']:desktopLast?['Chrome','Electron']:['Chrome','Android WebView'];
      const platformMedia=mode==='sfu' && (mixed || androidLast || desktopLast && ids.length===2) ? await Promise.all(pages.map(async (page,i)=>({
        platform:platforms[i],
        ...await page.evaluate(()=>({
          remoteVideoFrames:[...document.querySelectorAll('#media video[data-remote]')]
            .filter(element=>element.videoWidth>0).length,
          remoteAudioTracks:[...document.querySelectorAll('#media audio[data-remote]')]
            .filter(element=>element.srcObject?.getAudioTracks().length).length,
        })),
      }))) : undefined;
      if(platformMedia){
        for(const participant of platformMedia){
          if(video)assert.equal(participant.remoteVideoFrames,ids.length-1);
          else assert.equal(participant.remoteAudioTracks,ids.length-1);
        }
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
      return {mode,video,clients:ids.length,desktopLast,androidLast,mixed,relay,platformMedia,windowMs,first,second};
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
        const index=pages.indexOf(page);
        if(!(mixed && index>0) && !((desktopLast || androidLast) && index===ids.length-1))
          await page.context().close();
      }
      await wait(350);
    }
  });
}
try{
  if(['windows-electron-chat','mesh-video-three','sfu-video-three','web-desktop-sfu-video-two',
    'web-desktop-sfu-voice-two','mixed-web-desktop-android-sfu','mixed-web-desktop-android-voice'].some(selected)){
    const electronEnv={...process.env,C04_ENDPOINT:base,C04_FAKE_MEDIA:'1'};
    delete electronEnv.ELECTRON_RUN_AS_NODE;
    desktop=await _electron.launch({executablePath:require('electron'),
      args:[fileURLToPath(new URL('../../src/c04/desktop.cjs',import.meta.url))],
      env:electronEnv,timeout:15000});
  }
  await test('web-chat-two',async()=>{
    const alice=await browserPage(),bob=await browserPage();
    try{
      await login(alice,'alice');await login(bob,'bob');
      return await chatBetween(alice,bob);
    }finally{await alice.context().close();await bob.context().close();}
  });
  await test('windows-electron-chat',async()=>{
    const page=await desktop.firstWindow();
    const web=await browserPage();
    try{
      await login(page,'carol');
      await login(web,'alice');
      return {...await chatBetween(page,web),electron:await desktop.evaluate(()=>process.versions.electron),browser:browser.version()};
    }finally{await web.context().close();}
  });
  await scenario('direct-p2p-video','mesh',true,['alice','bob']);
  await scenario('direct-p2p-voice','mesh',false,['alice','bob']);
  await scenario('web-sfu-voice-two','sfu',false,['alice','bob']);
  await scenario('web-sfu-video-two','sfu',true,['alice','bob']);
  await scenario('web-desktop-sfu-voice-two','sfu',false,['alice','bob'],{desktopLast:true});
  await scenario('web-desktop-sfu-video-two','sfu',true,['alice','bob'],{desktopLast:true});
  await test('sfu-duplicate-account',async()=>{
    const first=await browserPage(),second=await browserPage();
    try{
      for(const page of [first,second]){
        await login(page,'carol');
        assert.equal(await page.locator('#callAccount').textContent(),'carol');
        await page.locator('#mode').selectOption('sfu');
        await page.locator('#voice').click();
        await page.waitForFunction(()=>document.querySelector('#status').textContent==='SFU connected');
      }
      await first.getByText('this account joined from another window',{exact:false}).waitFor();
      assert.equal(await first.locator('#voice').isEnabled(),true);
      assert.equal(await first.locator('#leave').isEnabled(),false);
    }finally{
      await first.context().close();
      await second.context().close();
    }
  });
  await scenario('mesh-voice-three','mesh',false,['alice','bob','carol']);
  await scenario('mesh-video-three','mesh',true,['alice','bob','carol'],{desktopLast:!!desktop});
  await scenario('forced-turn-video','mesh',true,['alice','bob'],{relay:true});
  await scenario('sfu-video-three','sfu',true,['alice','bob','carol'],{desktopLast:!!desktop});
  if(process.env.C04_ANDROID_CDP){
    mobile=await chromium.connectOverCDP(process.env.C04_ANDROID_CDP);
    if(process.env.C04_ANDROID_FAKE_MEDIA==='1'){
      const endpoint=new URL(base);
      assert.ok(['127.0.0.1','localhost'].includes(endpoint.hostname),'Use Android fake media only with the loopback fixture');
      const page=mobile.contexts()[0].pages()[0];
      assert.match(await page.evaluate(()=>navigator.userAgent),/Android.*\bwv\b/);
      await page.addInitScript(origin=>{
        if(location.origin!==origin) return;
        // Generate audio and video inside the test WebView. WebRTC and LiveKit
        // still publish and receive these tracks over the configured network.
        navigator.mediaDevices.getUserMedia=async ({audio,video})=>{
          const stream=new MediaStream();
          const add=(track,release)=>{
            const stop=track.stop.bind(track);
            let released=false;
            track.stop=()=>{
              if(released) return;
              released=true;
              stop();release();
            };
            stream.addTrack(track);
          };
          if(audio){
            const context=new AudioContext();
            const destination=context.createMediaStreamDestination();
            const oscillator=context.createOscillator();
            const gain=context.createGain();
            gain.gain.value=0.015;
            oscillator.connect(gain).connect(destination);
            oscillator.start();
            await context.resume();
            add(destination.stream.getAudioTracks()[0],()=>{oscillator.stop();void context.close();});
          }
          if(video){
            const canvas=Object.assign(document.createElement('canvas'),{width:640,height:360});
            const draw=canvas.getContext('2d');
            let frame=0;
            const paint=()=>{
              draw.fillStyle=frame++%2?'#157e9f':'#2252ad';
              draw.fillRect(0,0,640,360);
            };
            paint();
            const interval=setInterval(paint,66);
            add(canvas.captureStream(15).getVideoTracks()[0],()=>clearInterval(interval));
          }
          return stream;
        };
      },endpoint.origin);
    }
    await test('android-webview-chat',async()=>{
      const page=mobile.contexts()[0].pages()[0];
      const web=await browserPage();
      try{
        await login(page,'carol'); await login(web,'alice');
        return {...await chatBetween(page,web),userAgent:await page.evaluate(()=>navigator.userAgent)};
      }finally{await web.context().close();}
    });
    await scenario('web-android-sfu-voice-two','sfu',false,['alice','carol'],{androidLast:true});
    await scenario('web-android-sfu-video-two','sfu',true,['alice','carol'],{androidLast:true});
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
    androidMedia:process.env.C04_ANDROID_FAKE_MEDIA==='1'?'synthetic WebView canvas and audio oscillator':'Android device sources if included',
    endpoint:new URL(base).host,results},null,2));
  if(results.some(row=>row.status==='FAIL'))process.exitCode=1;
}finally{await mobile?.close().catch(()=>{});await desktop?.close();await browser.close();}
