const $=id=>document.getElementById(id), el=(tag,text)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e};let configured=false,models={},modes={},installed=[],busy=false,controller=null,picture=null,stream=null,record=null,voiceOn=false,audio=null,quiet=false,continuous=false,armed=false,activeCamera=null,lastActivity=Date.now(),privateMode=false,rate=1,volume=.8;
async function api(path,opts={}){let h={'X-LIA-Client':'1',...(opts.headers||{})};if(opts.body&&!(opts.body instanceof FormData)){h['Content-Type']='application/json';opts.body=JSON.stringify(opts.body)}let r=await fetch('/api/'+path,{...opts,headers:h});if(!r.ok){let d=await r.json().catch(()=>({}));if(r.status===401&&!['login','setup'].includes(path))lockUI();throw Error(typeof d.detail==='string'?d.detail:'Falha '+r.status)}return r.json()}
function notice(s){$('notice').textContent=s}function state(s){$('state').textContent=s}function btn(t,fn){let b=el('button',t);b.onclick=()=>Promise.resolve().then(fn).catch(e=>notice(e.message));return b}function lockUI(){stopReminders();stopAll();$('login').hidden=false;$('app').hidden=true;$('conversation').replaceChildren();$('history').replaceChildren();$('windows').replaceChildren();$('message').value='';picture=null;$('attachment').textContent='';$('image').value='';$('password').value=''}
async function boot(){let s=await api('session');configured=s.configured;$('unlock-device').hidden=!s.device;$('authlabel').textContent=configured?'Acesso privado':'Crie a senha da LIA (porta privada)';if(s.authenticated)await openApp()}
$('auth').onsubmit=async e=>{e.preventDefault();try{await api(configured?'login':'setup',{method:'POST',body:{password:$('password').value}});configured=true;await openApp()}catch(err){$('autherror').textContent=err.message}};
async function openApp(){$('login').hidden=true;$('app').hidden=false;lastActivity=Date.now();$('password').value='';await refreshModels();await refreshHistory(true);startReminders()}
async function refreshModels(){let d=await api('models');models=d.models;modes=d.modes;installed=d.installed;let old=$('model').value;$('model').replaceChildren(...Object.entries(models).map(([k,v])=>{let o=el('option',v+(hasModel(v,installed)?' ✓':' · instalar'));o.value=k;return o}));$('model').value=old||Object.keys(models).find(key=>hasModel(models[key],installed))||'llama';selectedKey=$('model').value;let m=$('mode').value;$('mode').replaceChildren(...Object.keys(modes).map(k=>{let o=el('option',k);o.value=k;return o}));$('mode').value=m||'pessoal';$('engine').textContent=d.online?'Ollama conectado · '+installed.length+' modelos instalados':'Ollama desligado · execute iniciar_lia.sh'}
let selectedKey = '';
function selectModel(key) {
  const tag = models[key];
  if (!hasModel(tag, installed)) {
    if (selectedKey) $('model').value = selectedKey;
    const message = 'Modelo indisponível. Execute ollama pull ' + tag + ' e clique em Atualizar modelos nas Configurações.';
    notice(message);
    return message;
  }
  if ($('mode').value === 'automático') $('mode').value = 'pessoal';
  $('model').value = selectedKey = key;
  $('engine').textContent = 'Modelo selecionado: ' + tag;
  notice($('engine').textContent);
  return $('engine').textContent;
}
function setMode(mode) {
  $('mode').value = mode;
  privateMode = ['privacidade','offline'].includes(mode);
  if (privateMode) stopAll();
  if (mode !== 'automático' && hasModel(models[modes[mode]], installed)) {
    selectModel(modes[mode]);
  }
  const message = mode === 'automático' ? 'Modo automático ativado.' :
    'Modo ' + mode + ' · modelo selecionado: ' + models[$('model').value];
  notice(message);
  return message;
}
$('mode').onchange = () => setMode($('mode').value);
$('model').onchange = () => selectModel($('model').value);
async function refreshHistory(render=false){let a=await api('history');$('history').textContent=a.slice(-12).map(x=>x.role+': '+x.content.slice(0,90)).join('\n\n');if(render){$('conversation').replaceChildren();a.forEach(x=>bubble(x.role,x.content))}}
function bubble(role,t){let d=el('article');d.className='msg '+role;let p=el('div',t);d.append(p);if(role==='assistant')d.append(btn('Copiar',()=>navigator.clipboard.writeText(p.textContent)),btn('Ler',()=>speak(p.textContent)));$('conversation').append(d);return p}
function normalize(s){return s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')}
function command(s){let n=normalize(s).replace(/^lia[ ,:]*/,'');const choice = modelCommand(s,models,modes);
if (choice?.model) return selectModel(choice.model);
if (choice?.mode) return setMode(choice.mode);
if (choice?.error) return choice.error;
if(/^(que horas|qual.*hora|horario)/.test(n))return 'Agora são '+new Date().toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit',timeZone:'America/Fortaleza'})+'.';if(/^(parar|interromper)/.test(n)){stopGeneration();return 'Resposta interrompida.'}if(/^(abrir|mostrar) (noticias|agenda|camera|editor|memoria)/.test(n)){let k=n.split(' ').pop();openPanel({noticias:'Notícias',agenda:'Agenda',camera:'Câmera',editor:'Código',memoria:'Memória'}[k]);return 'Painel aberto.'}return null}
async function send(text){if(busy||!text.trim())return;let c=command(text);bubble('user',text);let p=bubble('assistant','');if(c){p.textContent=c;if(voiceOn&&!quiet)await speak(c);return}busy=true;state('PENSANDO');controller=new AbortController();let img=picture;picture=null;$('attachment').textContent='';try{let r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json','X-LIA-Client':'1'},body:JSON.stringify({text,model:$('model').value,mode:$('mode').value,image:img}),signal:controller.signal});if(!r.ok){if(r.status===401)lockUI();throw Error('Falha no servidor: '+r.status)}let reader=r.body.getReader(),decoder=new TextDecoder(),buf='',completed=false;while(true){let {done,value}=await reader.read();if(done)break;buf+=decoder.decode(value,{stream:true});let lines=buf.split('\n');buf=lines.pop();for(let l of lines){if(!l)continue;let d=JSON.parse(l);if(d.model)$('engine').textContent='Modelo ativo: '+d.model;if(d.token){state('RESPONDENDO');p.textContent+=d.token}if(d.error)throw Error(d.error);if(d.done)completed=true}}if(!completed)throw Error('Conexão interrompida. Envie a mensagem novamente.');if(voiceOn&&!quiet&&!privateMode)await speak(p.textContent);await refreshHistory()}catch(e){if(e.name!=='AbortError')p.textContent+='\n'+e.message}finally{busy=false;state('PRONTA');controller=null}}
$('chat').onsubmit=e=>{e.preventDefault();let t=$('message').value;$('message').value='';send(t)};function stopGeneration(){controller?.abort();silenceSpeaker();state('PRONTA')} $('stop').onclick=stopGeneration;$('attach').onclick=()=>$('image').click();$('image').onchange=()=>{let f=$('image').files[0];if(f)attachImage(f)};function attachImage(f){ openPanel('Câmera',f); $('image').value=''; }
function stopAll(){stopMic();stopGeneration();stopVisionCamera();voiceOn=false} $('mic').onclick=()=>mic().catch(e=>notice(e.message));
function win(title){let w=el('section');w.className='window';let bar=el('div');bar.className='bar';bar.append(el('strong',title),btn('×',()=>{if(title==='Câmera'){stopVisionCamera();notice('Câmera desligada')}w.remove()}));let c=el('div');c.className='content';w.append(bar,c);$('windows').append(w);bar.onpointerdown=e=>{if(e.target.tagName==='BUTTON')return;let r=w.getBoundingClientRect(),x=e.clientX,y=e.clientY;bar.setPointerCapture(e.pointerId);bar.onpointermove=v=>{w.style.left=Math.max(0,Math.min(innerWidth-100,r.left+v.clientX-x))+'px';w.style.top=Math.max(0,Math.min(innerHeight-70,r.top+v.clientY-y))+'px'};bar.onpointerup=()=>bar.onpointermove=null};return c}
async function openPanel(name,file=null){if(name==='Câmera'){$('windows').querySelector('[data-vision]')?.querySelector('.bar button')?.click();}let c=win(name);if(name==='Notícias'){await openNews(c);}else if(name==='Memória'){await openMemory(c);}else if(name==='Agenda'){await openAgenda(c);}else if(name==='Código'){await openDeveloper(c);}else if(name==='Câmera'){c.parentElement.dataset.vision='1';openVision(c,file);}else if(name==='Conexões'){if(privateMode){c.textContent='Conexões desativadas.';return}for(let [n,u] of Object.entries({WhatsApp:'https://web.whatsapp.com/',Instagram:'https://www.instagram.com/',TikTok:'https://www.tiktok.com/',Gmail:'https://mail.google.com/',Agenda:'https://calendar.google.com/',Drive:'https://drive.google.com/',GitHub:'https://github.com/'})){let a=el('a',n+' · abrir site oficial');a.href=u;a.target='_blank';a.rel='noopener noreferrer';c.append(a)}c.append(el('p','Não lê mensagens nem envia publicações automaticamente.'))}else if(name==='Configurações'){await deviceSettings(c);let q=el('input');q.type='checkbox';q.checked=quiet;q.onchange=()=>quiet=q.checked;let r=el('input');r.type='range';r.min='.5';r.max='2';r.step='.1';r.value=rate;r.oninput=()=>rate=+r.value;let v=el('input');v.type='range';v.min='0';v.max='1';v.step='.1';v.value=volume;v.oninput=()=>volume=+v.value;c.append(el('label','Modo silencioso'),q,el('label','Velocidade'),r,el('label','Volume'),v,btn('Atualizar modelos',refreshModels),el('p','Instale modelos no terminal:'),el('pre',Object.values(models).map(m=>'ollama pull '+m).join('\n')))} }
for(let n of ['Notícias','Agenda','Memória','Código','Câmera','Conexões','Configurações'])$('nav').append(btn(n,()=>openPanel(n)));function showMenu(open) {
  $('side').hidden = !open;
  $('menu').setAttribute('aria-expanded', String(open));
}
$('menu').onclick = () => showMenu($('side').hidden);
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !$('side').hidden) {showMenu(false); $('menu').focus();}
});
$('show-history').onclick = () => {
  const full = $('conversation').classList.toggle('all-messages');
  $('show-history').setAttribute('aria-pressed', String(full));
  $('show-history').textContent = full ? 'Mostrar última troca' : 'Mostrar conversa completa';
  showMenu(false);
  if (!full) $('conversation').lastElementChild?.scrollIntoView({block:'center'});
};
function applyTheme(light) {
  document.body.classList.toggle('light', light);
  $('theme').setAttribute('aria-pressed', String(light));
  $('theme').textContent = light ? '☾' : '☼';
  document.querySelector('meta[name="theme-color"]').content = light ? '#efebfb' : '#100c19';
}
applyTheme(localStorage.getItem('lia-theme') === 'light');
$('theme').onclick = () => {
  const light = !document.body.classList.contains('light');
  applyTheme(light);
  localStorage.setItem('lia-theme', light ? 'light' : 'dark');
};
$('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();$('lock').onclick=async()=>{try{await api('logout',{method:'POST'})}finally{lockUI()}};$('clear').onclick=async()=>{if(confirm('Apagar histórico de conversas?')){await api('history',{method:'DELETE'});await refreshHistory(true)}};for(let event of ['pointerdown','keydown'])document.addEventListener(event,()=>lastActivity=Date.now());setInterval(()=>{if(!$('app').hidden&&Date.now()-lastActivity>900000)$('lock').click();$('clock').textContent=new Date().toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit',timeZone:'America/Fortaleza'})},1000);
boot().catch(e=>notice(e.message));
