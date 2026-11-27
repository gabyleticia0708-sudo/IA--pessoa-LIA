function openVision(panel, initialFile) {
  const windowEl = panel.closest('.window');
  const video = el('video');
  video.autoplay = video.playsInline = video.muted = true;
  video.hidden = true;
  const image = el('img');
  image.alt = 'Prévia da imagem para análise';
  image.hidden = true;
  const picker = el('input');
  picker.type = 'file';
  picker.accept = 'image/jpeg,image/png,image/webp,application/pdf';
  picker.setAttribute('aria-label','Escolher imagem ou PDF');
  const status = el('p','Selecione uma imagem, um PDF ou capture uma foto.');
  status.setAttribute('role','status');
  const question = el('textarea');
  question.placeholder = 'O que deseja saber sobre esta imagem?';
  question.setAttribute('aria-label','Pergunta sobre a imagem');
  const task = el('select');
  task.setAttribute('aria-label','Tipo de análise');
  for (const [title, prompt] of [
    ['Descrever imagem','Descreva em português o que está visível nesta imagem.'],
    ['Identificar objetos','Liste os objetos visíveis, a quantidade aproximada e onde aparecem. Indique o que estiver incerto.'],
    ['Ler documento','Transcreva o texto visível desta página em ordem de leitura. Marque trechos ilegíveis e preserve os números.']
  ]) {const opt = el('option', title); opt.value=prompt; task.append(opt);}
  let file = null, current = null, revision = 0, localStream = null;
  const pages = el('div');
  const pageLabel = el('span');
  const prev = btn('Anterior',()=>load(file,current.page-1));
  const next = btn('Próxima',()=>load(file,current.page+1));
  pages.append(prev,pageLabel,next);
  pages.hidden = true;
  function show(result) {
    resetPose();
    current = result;
    image.src = 'data:image/jpeg;base64,' + result.image;
    image.hidden = false;
    pages.hidden = result.pages <= 1;
    pageLabel.textContent = ' Página '+result.page+' de '+result.pages+' ';
    prev.disabled = result.page===1;
    next.disabled = result.page===result.pages;
    status.textContent = file ? file.name : 'Foto capturada';
    analyze.disabled = false;
  }
  async function load(source,page=1) {
    if(endGestureSession) stopVisionCamera();
    const id = ++revision;
    file=source; current=null; image.hidden=true; pages.hidden=true; analyze.disabled=true;
    if (!source || source.size>12000000) {status.textContent='Escolha um arquivo de até 12 MB.';return;}
    status.textContent='Preparando a prévia…';
    const form = new FormData();
    form.append('file',source);
    try {
      const result = await api('vision/preview?page='+page,{method:'POST',body:form});
      if (id===revision && panel.isConnected) show(result);
    } catch(err) {if(id===revision) status.textContent=err.message;}
  }
  picker.onchange=()=>load(picker.files[0]);
  const start = btn('Ativar câmera', async()=>{
    if (privateMode) {status.textContent='Câmera desativada neste modo.';return;}
    stopVisionCamera();
    const id = cameraGeneration;
    const input = await navigator.mediaDevices.getUserMedia({video:{facingMode:'environment'},audio:false});
    if (id!==cameraGeneration || !panel.isConnected || privateMode || $('app').hidden) {
      input.getTracks().forEach(t=>t.stop()); return;
    }
    activeCamera?.getTracks().forEach(t=>t.stop());
    activeCamera=localStream=input; video.srcObject=input; video.hidden=false;
    status.textContent='Câmera ligada. Capture uma foto quando quiser.';
  });
  const capture = btn('Capturar foto',()=>{
    if (!video.videoWidth || !localStream?.active) {status.textContent='Ative a câmera e aguarde a imagem.';return;}
    const canvas=el('canvas'), scale=Math.min(1,1600/Math.max(video.videoWidth,video.videoHeight));
    canvas.width=Math.round(video.videoWidth*scale); canvas.height=Math.round(video.videoHeight*scale);
    canvas.getContext('2d').drawImage(video,0,0,canvas.width,canvas.height);
    revision++; file=null;
    show({image:canvas.toDataURL('image/jpeg',0.88).split(',')[1],page:1,pages:1});
    stopVisionCamera(); video.hidden=true;
  });
  const zoom=el('input'); zoom.type='range'; zoom.min='.5';zoom.max='3';zoom.step='.001';zoom.value='1';
  zoom.setAttribute('aria-label','Zoom da prévia');
  let angle=0, panX=0, panY=0;
  function resetPose(){panX=panY=angle=0;zoom.value=1;transform();}
  function transform(){image.style.transform='translate('+panX+'px,'+panY+'px) rotate('+angle+'deg) scale('+zoom.value+')';}
  zoom.oninput=transform;
  const rotate=btn('Girar prévia',()=>{angle=(angle+90)%360;transform();});
  const analyze=btn('Analisar no chat',async()=>{
    if (!current || busy) {status.textContent='Aguarde a resposta em andamento.';return;}
    analyze.disabled=true;
    try {
      await refreshModels();
      if (!hasModel(models.gemma,installed)) {
        status.textContent='Para analisar, inicie o Ollama e instale o modelo com ollama pull gemma3:4b. Depois clique em Analisar novamente.';
        return;
      }
      if (!panel.isConnected || !current || busy) return;
    } finally {analyze.disabled=!current;}
    picture=current.image;
    const prompt=task.value+(question.value.trim()?'\nPergunta: '+question.value.trim():'');
    stopVisionCamera(); windowEl.remove(); showMenu(false);
    await send(prompt);
  });
  analyze.disabled=true;
  const previewBox=el('div'); previewBox.style.overflow='auto';previewBox.append(image);
  const gestures=bindGestures({panel,video,enabled:()=>Boolean(current),area:previewBox,feedback:status,
    readPose:()=>({x:panX,y:panY,angle,scale:Number(zoom.value)}),
    writePose:pose=>{panX=pose.x;panY=pose.y;angle=pose.angle;zoom.value=pose.scale;transform();}
  });
  const center=btn('Restaurar prévia',()=>{if(endGestureSession) stopVisionCamera(); resetPose();});
  panel.append(picker,start,video,capture,pages,previewBox,gestures,center,zoom,rotate,task,question,analyze,status);
  if(initialFile) load(initialFile);
}
let cameraGeneration=0;
function stopVisionCamera(){
  cameraGeneration++;
  const end=endGestureSession;endGestureSession=null;end?.();
  activeCamera?.getTracks().forEach(track=>track.stop());
  activeCamera=null;
}
