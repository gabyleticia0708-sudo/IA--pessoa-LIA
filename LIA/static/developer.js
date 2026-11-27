async function openDeveloper(panel) {
  const win = panel.closest('.window');
  const project = el('select'), files = el('select'), name = el('input'), editor = el('textarea');
  const status = el('p'), position = el('small');
  project.setAttribute('aria-label','Projeto');
  files.setAttribute('aria-label','Arquivos do projeto');
  name.setAttribute('aria-label','Caminho do arquivo');
  name.placeholder = 'Nome do arquivo, por exemplo src/main.py';
  editor.setAttribute('aria-label','Editor de código');
  editor.rows = 14; editor.spellcheck = false; editor.wrap = 'off';
  editor.className = 'source-editor';
  status.setAttribute('role','status');
  let group = '', opened = '', revision = '', dirty = false;
  const option = (text,value) => Object.assign(el('option',text), {value});
  const path = () => (group ? group+'/' : '') + name.value.trim();
  function locate() {
    const prefix = editor.value.slice(0,editor.selectionStart);
    const line = prefix.split('\n').length, column = prefix.length-prefix.lastIndexOf('\n');
    position.textContent = 'Linha '+line+' · coluna '+column;
  }
  function draft(filename='',content='',version='') {
    name.value=filename; editor.value=content; opened=filename?path():''; revision=version;
    dirty=false; status.textContent=''; locate();
  }
  function modified(){dirty=true;status.textContent='Alterações por salvar.';locate();}
  function mayLeave(){return !dirty || confirm('Descartar as alterações que ainda não foram salvas?');}
  editor.oninput=modified; name.oninput=modified;
  editor.onkeyup=editor.onclick=locate;
  win.addEventListener('click',event=>{
    if(event.target.closest('.bar button') && !mayLeave()) event.stopImmediatePropagation();
  },true);
  async function refresh() {
    const [groups,paths]=await Promise.all([api('projects'),api('files')]);
    project.replaceChildren(option('Arquivos avulsos',''),...groups.map(g=>option(g,g)));
    project.value=group;
    const relative=group ? paths.filter(f=>f.startsWith(group+'/')).map(f=>f.slice(group.length+1)) :
      paths.filter(f=>!f.includes('/'));
    files.replaceChildren(option('Abrir arquivo…',''),...relative.map(f=>option(f,f)));
    if(relative.includes(name.value)) files.value=name.value;
  }
  // Keep selection and editor together while an asynchronous file operation finishes.
  let working=false;
  async function run(action){
    if(working) return;
    working=true; panel.inert=true;
    try {await action();} catch(err){status.textContent=err.message;}
    finally {working=false;panel.inert=false;}
  }
  const action=(label,fn)=>btn(label,()=>run(fn));
  project.onchange=()=>run(async()=>{
    if(!mayLeave()){project.value=group;return;}
    group=project.value;draft();await refresh();
  });
  files.onchange=()=>run(async()=>{
    const chosen=files.value;
    if(!chosen || !mayLeave()){files.value=opened ? opened.slice(group?group.length+1:0) : '';return;}
    const file=await api('file?name='+encodeURIComponent((group?group+'/':'')+chosen));
    draft(chosen,file.content,file.revision);
  });
  const create=action('Criar projeto',async()=>{
    if(!mayLeave()) return;
    const title=prompt('Nome do projeto'); if(!title?.trim()) return;
    const result=await api('projects',{method:'POST',body:{name:title}});
    group=result.name;draft();await refresh();status.textContent='Projeto criado. Dê um nome ao primeiro arquivo.';
  });
  const fresh=action('Novo arquivo',()=>{if(mayLeave()){draft();files.value='';name.focus();}});
  async function save(){
    if(!name.value.trim()) throw Error('Dê um nome ao arquivo antes de salvar.');
    const filename=path();
    const result=await api('file',{method:'POST',body:{name:filename,content:editor.value,
      revision:opened===filename?revision:''}});
    opened=filename;revision=result.revision;dirty=false;
    if(!group && filename.includes('/')){
      group=filename.split('/')[0];name.value=filename.slice(group.length+1);
    }
    await refresh();status.textContent='Salvo em '+filename;
  }
  editor.onkeydown=e=>{
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();run(save);}
  };
  const check=action('Verificar sintaxe',async()=>{
    const res=await api('code/check',{method:'POST',body:{name:path(),content:editor.value}});
    status.textContent=res.ok?'Sintaxe válida.':(res.line?'Linha '+res.line+' · ':'')+res.message;
    if(!res.ok && res.line){
      const start=editor.value.split('\n').slice(0,res.line-1).reduce((total,s)=>total+s.length+1,0);
      editor.setSelectionRange(start,start+(editor.value.split('\n')[res.line-1]||'').length);
    }
  });
  const review=action('Revisar com LIA',async()=>{
    if(busy) throw Error('Aguarde a resposta atual no chat.');
    if(!editor.value.trim()) throw Error('Digite ou abra um arquivo para revisar.');
    const request='Revise o código a seguir. Explique em português o que ele faz e sugira correções por linha quando necessário. Arquivo: '+(path()||'rascunho')+'\n\n'+editor.value;
    if(request.length>50000) throw Error('Selecione um arquivo menor para caber na mensagem do chat.');
    if(!confirm('Enviar este código ao modelo local? A revisão ficará no histórico do chat.')) return;
    setMode('programadora'); status.textContent='Revisão enviada ao chat.';
    await send(request);
  });
  const zip=el('input');zip.type='file';zip.accept='.zip';
  zip.setAttribute('aria-label','Inspecionar projeto em ZIP');
  zip.onchange=()=>run(async()=>{
    if(!zip.files[0] || !mayLeave())return;
    const body=new FormData();body.append('file',zip.files[0]);
    const result=await api('inspect-zip',{method:'POST',body});
    draft('',result.sample);files.value='';dirty=Boolean(result.sample);
    status.textContent='Amostra de ZIP · '+result.files.length+' entradas listadas.';
  });
  panel.append(project,create,files,fresh,name,editor,position,action('Salvar arquivo',save),
               check,review,el('label','Inspecionar projeto em ZIP'),zip,status);
  draft();await refresh();
}
