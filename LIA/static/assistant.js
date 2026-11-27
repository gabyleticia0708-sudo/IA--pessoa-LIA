let reminderGeneration=0, reminderTimer=0;
function stopReminders(){
  reminderGeneration++;clearTimeout(reminderTimer);
  $('reminder-list').replaceChildren();delete $('reminder-list').dataset.items;
}
function startReminders(){
  stopReminders();
  const id=reminderGeneration;
  async function poll(){
    if(id!==reminderGeneration || $('app').hidden)return;
    try {
      const items=await api('reminders');
      if(id!==reminderGeneration || $('app').hidden)return;
      const box=$('reminder-list');
      const key=JSON.stringify(items);
      if(box.dataset.items!==key || (items.length && !box.firstChild)){
        box.dataset.items=key;box.replaceChildren();
        for(const item of items){
          const row=el('div');row.className='entry';
          row.append(el('span','Lembrete · '+item.content+' · '+formatDue(item.due)),btn('Dispensar',async()=>{
            await api('tasks/'+item.id+'/ack?due='+encodeURIComponent(item.due),{method:'POST'});
            if(id===reminderGeneration)startReminders();
          }));box.append(row);
        }
      }
    }catch{/* A consulta seguinte recupera os avisos após uma desconexão. */}
    finally{if(id===reminderGeneration)reminderTimer=setTimeout(poll,15000);}
  }
  poll();
}
function formatDue(value){
  if(!value)return 'Sem data';
  const [date,time]=value.split('T');
  return date.split('-').reverse().join('/')+(time?' às '+time.slice(0,5):'');
}
function labeled(text,input){const label=el('label',text+' ');label.append(input);return label;}
async function openAgenda(panel){
  const type=el('select'), title=el('input'), due=el('input'), remind=el('input'), filter=el('select');
  for(const [k,name] of [['tarefa','Tarefa'],['compromisso','Compromisso'],['lembrete','Lembrete']]){
    type.append(Object.assign(el('option',name),{value:k}));
  }
  for(const label of ['Pendentes','Concluídos','Todos'])filter.append(el('option',label));
  due.type='datetime-local';remind.type='checkbox';title.maxLength=20000;
  const state=el('p'), list=el('div'),clock=await api('clock');
  state.setAttribute('role','status');
  let editId=null,revision=0;
  function typeChanged(){
    remind.disabled=type.value==='lembrete';
    if(remind.disabled)remind.checked=true;
  }
  type.onchange=typeChanged;
  function reset(){editId=null;title.value='';due.value='';type.value='tarefa';remind.checked=false;typeChanged();save.textContent='Adicionar';cancel.hidden=true;}
  const save=btn('Adicionar',async()=>{
    if(!title.value.trim()){state.textContent='Escreva um título.';return;}
    if((type.value!=='tarefa'||remind.checked)&&!due.value){state.textContent='Escolha a data e o horário.';return;}
    save.disabled=true;
    try{
      await api(editId?'tasks/'+editId:'tasks',{method:editId?'PUT':'POST',body:{content:title.value.trim(),kind:type.value,due:due.value,remind:remind.checked}});
      reset();state.textContent='Item salvo.';await draw();if(!$('app').hidden)startReminders();
    }catch(e){state.textContent=e.message;}finally{save.disabled=false;}
  });
  const cancel=btn('Cancelar edição',reset);cancel.hidden=true;
  async function draw(){
    const version=++revision;
    const items=await api('tasks');
    if(version!==revision)return;
    list.replaceChildren();
    for(const item of items){
      if((filter.value==='Pendentes'&&item.done)||(filter.value==='Concluídos'&&!item.done))continue;
      const row=el('div');row.className='entry';
      row.append(el('span',(item.done?'✓ ':'')+item.content+' · '+item.kind+' · '+formatDue(item.due)),btn('Editar',()=>{
        editId=item.id;title.value=item.content;due.value=item.due||'';type.value=item.kind;remind.checked=!!item.remind;
        typeChanged();save.textContent='Salvar edição';cancel.hidden=false;title.focus();
      }),btn(item.done?'Reabrir':'Concluir',async()=>{
        await api('tasks/'+item.id+'/done',{method:'POST'});await draw();if(!$('app').hidden)startReminders();
      }),btn('Excluir',async()=>{
        if(!confirm('Excluir este item da agenda?'))return;
        await api('tasks/'+item.id,{method:'DELETE'});if(editId===item.id)reset();await draw();if(!$('app').hidden)startReminders();
      }));list.append(row);
    }
    if(!list.childElementCount)list.append(el('p','Nenhum item neste filtro.'));
  }
  filter.onchange=()=>draw().catch(e=>{state.textContent=e.message;});
  panel.append(labeled('Tipo',type),labeled('Título',title),labeled('Data e hora ('+clock.zone+')',due),labeled('Avisar no horário',remind),save,cancel,state,labeled('Exibir',filter),list);
  await draw();
}
async function openNews(panel){
  const list=el('div');
  const refresh=btn('Atualizar notícias',load);
  async function load(){
    list.replaceChildren();
    if(privateMode){list.append(el('p','Desative o modo privado ou offline para consultar as fontes.'));return;}
    refresh.disabled=true;
    try{
      list.append(el('p','Buscando notícias…'));
      const sources=await api('news/digest');list.replaceChildren();
      for(const src of sources){
        list.append(el('h3',src.source));
        list.append(el('small',src.status==='indisponível'?'Fonte indisponível.':(src.status==='salva'?'Última cópia salva · ':'Consulta · ')+new Date(src.updated).toLocaleString('pt-BR')));
        for(const item of src.items){
          const p=el('p'),a=el('a',item.title);a.href=item.url;a.target='_blank';a.rel='noopener noreferrer';p.append(a);list.append(p);
        }
      }
    }catch(e){list.replaceChildren(el('p',e.message));}finally{refresh.disabled=false;}
  }
  panel.append(refresh,list);await load();
}
