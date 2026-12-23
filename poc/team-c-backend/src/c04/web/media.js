const videoOptions={width:{ideal:640},height:{ideal:360},frameRate:{ideal:15,max:15}};

function statsRows(report){
  const rows=[];
  for(const item of report?.values() || []){
    if(['remote-inbound-rtp','inbound-rtp','outbound-rtp'].includes(item.type))
      rows.push(Object.fromEntries(['type','kind','timestamp','bytesSent','bytesReceived','packetsLost','packetsReceived',
        'jitter','roundTripTime','framesPerSecond','frameWidth','frameHeight'].filter(k=>k in item).map(k=>[k,item[k]])));
    if(item.type==='transport' && item.selectedCandidatePairId){
      const pair=report.get(item.selectedCandidatePairId);
      if(pair) rows.push({type:'selected-pair',local:report.get(pair.localCandidateId)?.candidateType,
        remote:report.get(pair.remoteCandidateId)?.candidateType,protocol:report.get(pair.localCandidateId)?.protocol,
        rttSeconds:pair.currentRoundTripTime,bytesSent:pair.bytesSent,bytesReceived:pair.bytesReceived});
    }
  }
  return rows;
}

export class Media {
  constructor(container, send, report, onCallEnded){
    this.container=container;this.send=send;this.report=report;
    this.onCallEnded=onCallEnded;
    this.peers=new Map();this.tracks=new Set();this.epoch=0;
  }
  async join(options){
    const epoch=++this.epoch;
    this.active=true;this.started=performance.now();this.room=options.room;this.mode=options.mode;
    if(options.mode==='sfu'){
      const sdk=globalThis.LivekitClient;
      if(!sdk) throw Error('LiveKit client unavailable');
      const room=new sdk.Room();
      this.sfu=room;
      room.on(sdk.RoomEvent.TrackSubscribed,track=>{
        const element=track.attach();
        element.dataset.remote='true';
        this.container.append(element);
      });
      room.on(sdk.RoomEvent.TrackUnsubscribed,track=>track.detach().forEach(el=>el.remove()));
      room.on(sdk.RoomEvent.ConnectionStateChanged,value=>{
        if(this.sfu===room) this.report('SFU '+value);
      });
      await room.connect(options.url,options.token,options.rtcConfig ? {rtcConfig:options.rtcConfig} : undefined);
      if(epoch!==this.epoch){await room.disconnect();return;}
      room.on(sdk.RoomEvent.Disconnected,reason=>{
        if(this.sfu!==room) return;
        this.leave();
        this.onCallEnded(reason===sdk.DisconnectReason.DUPLICATE_IDENTITY
          ? 'Call ended: this account joined from another window. Use a different account for the second participant.'
          : 'SFU disconnected. Join the call again.');
      });
      const video=options.video?{resolution:{width:640,height:360,frameRate:15}}:false;
      let tracks;
      try {
        tracks=await sdk.createLocalTracks({audio:true,video});
      } catch (err) {
        if(epoch!==this.epoch) return;
        if(!video || !['NotReadableError','NotFoundError'].includes(err.name)) throw err;
        tracks=await sdk.createLocalTracks({audio:false,video});
      }
      if(epoch!==this.epoch){tracks.forEach(track=>track.stop());return;}
      for(const track of tracks) this.tracks.add(track);
      for(const track of tracks){
        await room.localParticipant.publishTrack(track);
        if(epoch!==this.epoch) return;
        if(track.kind==='video'){
          const el=track.attach();el.muted=true;this.container.append(el);
        }
      }
      this.report(tracks.some(track=>track.kind==='audio')?'SFU connected':'SFU connected — microphone unavailable');
      return;
    }
    if(options.relay && !options.iceServers.some(server=>server.credential)) throw Error('TURN is unconfigured');
    this.config={iceServers:options.iceServers,iceTransportPolicy:options.relay?'relay':'all'};
    const stream=await navigator.mediaDevices.getUserMedia({audio:true,video:options.video?videoOptions:false});
    if(epoch!==this.epoch){stream.getTracks().forEach(track=>track.stop());return;}
    this.stream=stream;
    this.container.append(this.video(stream,true));
    this.send({type:'join',room:this.room});
  }
  video(stream,muted=false){
    const el=document.createElement('video');
    el.autoplay=true;el.playsInline=true;el.muted=muted;el.srcObject=stream;
    return el;
  }
  peer(id){
    if(this.peers.has(id)) return this.peers.get(id);
    const pc=new RTCPeerConnection(this.config);
    const remote=new MediaStream();
    const el=this.video(remote);
    this.container.append(el);
    const state={pc,el,candidates:[],started:performance.now(),types:new Set()};
    this.peers.set(id,state);
    for(const track of this.stream.getTracks()) pc.addTrack(track,this.stream);
    pc.ontrack=ev=>{if(!remote.getTrackById(ev.track.id)) remote.addTrack(ev.track);};
    pc.onicecandidate=({candidate})=>{
      if(candidate){
        state.types.add(candidate.type);
        this.send({type:'signal',room:this.room,to:id,candidate:candidate.toJSON()});
      }
    };
    pc.onicegatheringstatechange=()=>{if(pc.iceGatheringState==='complete') state.gatherMs=performance.now()-state.started;};
    pc.onconnectionstatechange=()=>{
      if(pc.connectionState==='connected') state.connectMs ??= performance.now()-state.started;
      this.report('Mesh '+pc.connectionState);
    };
    return state;
  }
  async event(msg){
    if(!this.active || this.mode!=='mesh')return;
    if(msg.room && msg.room!==this.room)return;
    if(msg.type==='peer-left'){this.closePeer(msg.peer);return;}
    if(msg.type==='joined'){
      for(const id of msg.peers){
        const {pc}=this.peer(id);
        await pc.setLocalDescription(await pc.createOffer());
        this.send({type:'signal',room:this.room,to:id,description:pc.localDescription.toJSON()});
      }
    }
    if(msg.type==='signal'){
      const state=this.peer(msg.from);
      const {pc}=state;
      if(msg.description){
        await pc.setRemoteDescription(msg.description);
        for(const candidate of state.candidates.splice(0)) await pc.addIceCandidate(candidate);
        if(msg.description.type==='offer'){
          await pc.setLocalDescription(await pc.createAnswer());
          this.send({type:'signal',room:this.room,to:msg.from,description:pc.localDescription.toJSON()});
        }
      }else if(msg.candidate){
        if(pc.remoteDescription) await pc.addIceCandidate(msg.candidate);
        else state.candidates.push(msg.candidate);
      }
    }
  }
  closePeer(id){
    const state=this.peers.get(id);
    if(!state)return;
    state.pc.onconnectionstatechange=null;state.pc.close();state.el.remove();this.peers.delete(id);
  }
  leave(notify=true){
    this.epoch++;
    if(notify && this.active && this.mode==='mesh')this.send({type:'leave'});
    for(const id of this.peers.keys()) this.closePeer(id);
    const sfu=this.sfu;
    this.sfu=null;
    sfu?.disconnect().catch(()=>{});
    this.stream?.getTracks().forEach(track=>track.stop());
    this.stream=null;
    this.tracks.forEach(track=>track.stop());this.tracks.clear();
    this.container.replaceChildren();this.active=false;
  }
  async toggle(kind){
    if(this.sfu){
      const track=[...this.tracks].find(track=>track.kind===kind);
      if(!track)return false;
      if(track.isMuted){await track.unmute();return true;}
      await track.mute();return false;
    }
    const tracks=this.stream?.getTracks().filter(track=>track.kind===kind) || [];
    const enabled=!tracks.some(track=>track.enabled);
    tracks.forEach(track=>track.enabled=enabled);
    return enabled;
  }
  async stats(){
    if(this.sfu){
      const tracks=[...this.tracks];
      for(const participant of this.sfu.remoteParticipants.values()){
        for(const publication of participant.trackPublications.values()) if(publication.track) tracks.push(publication.track);
      }
      return {mode:'sfu',state:this.sfu.state,elapsedMs:performance.now()-this.started,
        participants:this.sfu.remoteParticipants.size+1,tracks:await Promise.all(tracks.map(async track=>({
          kind:track.kind,rows:statsRows(await track.getRTCStatsReport?.()),bitrate:track.currentBitrate})) )};
    }
    return {mode:'mesh',peers:await Promise.all([...this.peers].map(async ([id,s])=>({id,state:s.pc.connectionState,
      gathered:[...s.types],gatherMs:s.gatherMs,connectMs:s.connectMs,rows:statsRows(await s.pc.getStats())})))};
  }
}
