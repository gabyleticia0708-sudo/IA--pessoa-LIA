async function openMemory(panel) {
  const search=el('input'), input=el('textarea'), list=el('div'), status=el('small');
  search.type='search';search.placeholder='Buscar nas memórias';
  search.setAttribute('aria-label','Buscar nas memórias');
  input.placeholder='Informação para lembrar';input.setAttribute('aria-label','Informação para lembrar');
  let version=0,timer;
  async function refresh() {
    const id=++version;
    const entries=await api('memory?q='+encodeURIComponent(search.value.trim()));
    if(id!==version || !panel.isConnected) return;
    list.replaceChildren();
    status.textContent=entries.length ? entries.length+' memória(s)' : 'Nenhuma memória encontrada.';
    for(const entry of entries) {
      const row=el('div');row.className='entry';
      const edit=btn('Editar',async()=>{
        const text=prompt('Editar memória',entry.content)?.trim();
        if(!text || text===entry.content) return;
        await api('memory/'+entry.id,{method:'PUT',body:{content:text}});
        await refresh();
      });
      const remove=btn('Excluir',async()=>{
        if(!confirm('Excluir esta memória salva?')) return;
        await api('memory/'+entry.id,{method:'DELETE'});await refresh();
      });
      row.append(el('span',entry.content),edit,remove);list.append(row);
    }
  }
  search.oninput=()=>{version++;clearTimeout(timer);timer=setTimeout(()=>refresh().catch(e=>notice(e.message)),150);};
  panel.append(input,btn('Guardar memória',async()=>{
    if(!input.value.trim()) return;
    await api('memory',{method:'POST',body:{content:input.value.trim()}});
    input.value='';search.value='';await refresh();
  }),search,status,list);
  await refresh();
}
