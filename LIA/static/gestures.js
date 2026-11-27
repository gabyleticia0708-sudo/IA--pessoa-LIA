// Positions use the mirrored front-camera view. Pinch distances are relative to palm width.
function pinchPositions(hands, aspect) {
  const dist = (a,b) => Math.hypot((a.x-b.x)*aspect, a.y-b.y);
  const points = [];
  for (const hand of hands) {
    if (hand.length !== 21 || dist(hand[5],hand[17]) < .025) continue;
    if (dist(hand[4],hand[8]) > .32 * dist(hand[5],hand[17])) continue;
    points.push({x:(1-(hand[4].x+hand[8].x)/2)*aspect, y:(hand[4].y+hand[8].y)/2});
  }
  return points.sort((a,b)=>a.x-b.x);
}

function gestureTransform() {
  let anchor=null;
  return (points, pose, width, height, aspect) => {
    if (!points.length) {anchor=null; return pose;}
    const a=points[0], b=points[1] || a;
    const x=(a.x+b.x)/2, y=(a.y+b.y)/2;
    const gap=Math.hypot(a.x-b.x,a.y-b.y);
    const angle=Math.atan2(b.y-a.y,b.x-a.x);
    if (!anchor || anchor.count!==points.length || (points.length===2 && gap<.06)) {
      anchor={count:points.length,x,y,gap,angle,pose:{...pose}};
      return pose;
    }
    const base=anchor.pose;
    const clip=(v,lo,hi)=>Math.min(hi,Math.max(lo,v));
    const paired=points.length===2 && anchor.gap>=.06;
    // Two unordered hands define an axis with a 180 degree period.
    const delta=angle-anchor.angle;
    const rotation=Math.atan2(Math.sin(2*delta),Math.cos(2*delta))/2;
    const next = {
      x:clip(base.x+(x-anchor.x)*width/aspect,-width*.7,width*.7),
      y:clip(base.y+(y-anchor.y)*height,-height*.7,height*.7),
      scale:paired?clip(base.scale*gap/anchor.gap,.5,3):base.scale,
      angle:paired?base.angle+rotation*180/Math.PI:base.angle
    };
    anchor={count:points.length,x,y,gap,angle,pose:next};
    return next;
  };
}

function bindGestures({panel,video,enabled,readPose,writePose,area,feedback}) {
  const toggle=btn('Ativar gestos', async()=>{
    if (endGestureSession) {stopVisionCamera(); return;}
    if (!enabled() || privateMode) {feedback.textContent='Abra uma prévia e use o modo pessoal para ativar os gestos.';return;}
    stopVisionCamera();
    const id=cameraGeneration;
    let tracker=null, pending=0, liveStream=null, lastFrame=-1, lastTime=0, lastMessage='';
    const track=gestureTransform();
    const valid=()=>id===cameraGeneration && panel.isConnected && !privateMode && !$('app').hidden;
    const hint=message=>{if(message!==lastMessage){feedback.textContent=message;lastMessage=message;}};
    const onHide=()=>{if(document.hidden) stopVisionCamera();};
    endGestureSession=()=>{
      cancelAnimationFrame(pending);
      tracker?.close(); tracker=null;
      liveStream?.getTracks().forEach(t=>t.stop());
      video.srcObject=null; video.hidden=true; video.style.transform='';
      toggle.textContent='Ativar gestos'; toggle.setAttribute('aria-pressed','false');
      document.removeEventListener('visibilitychange',onHide);
      hint('Gestos desligados.');
    };
    toggle.textContent='Desativar gestos'; toggle.setAttribute('aria-pressed','true');
    document.addEventListener('visibilitychange',onHide);
    try {
      hint('Carregando o rastreamento local…');
      const root='/static/gesture-assets';
      const {FilesetResolver,HandLandmarker}=await import(root+'/vision_bundle.mjs');
      if (!valid()) return;
      const assets=await FilesetResolver.forVisionTasks(root+'/wasm');
      if (!valid()) return;
      const engine=await HandLandmarker.createFromOptions(assets,{
        baseOptions:{modelAssetPath:root+'/hand_landmarker.task'},runningMode:'VIDEO',numHands:2
      });
      if(!valid()){engine.close();return;}
      tracker=engine;
      const input=await navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:'user',width:{ideal:640},height:{ideal:480}}});
      if(!valid()){input.getTracks().forEach(t=>t.stop());return;}
      liveStream=activeCamera=input;
      input.getVideoTracks()[0].onended=()=>{if(valid()) stopVisionCamera();};
      video.srcObject=input; video.style.transform='scaleX(-1)'; video.hidden=false;
      await video.play();
      if(!valid()) return;
      function step(time) {
        if(!valid()) return;
        try {
          if(time-lastTime>=90 && video.readyState>=2 && video.currentTime!==lastFrame){
            lastTime=time; lastFrame=video.currentTime;
            const hands=tracker.detectForVideo(video,time).landmarks;
            const aspect=video.videoWidth/video.videoHeight;
            const points=pinchPositions(hands,aspect);
            const view=area.getBoundingClientRect();
            if(enabled()) writePose(track(points,readPose(),view.width,view.height,aspect));
            hint(points.length===2?'Duas pinças · zoom e rotação':points.length?'Uma pinça · mover':'Junte o polegar e o indicador para mover a prévia.');
          }
          pending=requestAnimationFrame(step);
        } catch {stopVisionCamera(); hint('O rastreamento foi interrompido. Ative os gestos para tentar novamente.');}
      }
      pending=requestAnimationFrame(step);
    } catch(err) {
      if(!valid()) return;
      stopVisionCamera();
      hint(err.name==='NotAllowedError'?'Permita o acesso à câmera no Chrome.':
        'Confira a câmera e instale os recursos locais com python3 instalar_gestos.py.');
    }
  });
  toggle.setAttribute('aria-pressed','false');
  return toggle;
}
let endGestureSession=null;
