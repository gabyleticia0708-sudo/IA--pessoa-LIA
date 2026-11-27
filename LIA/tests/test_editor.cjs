// Recreate the panel against the same persisted fixtures, using its own UI callbacks.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const path=require('node:path');
function el(tag,text=''){return {tag,textContent:text,value:'',children:[],selectionStart:0,
  append(...nodes){this.children.push(...nodes);}, replaceChildren(...nodes){this.children=nodes;},
  setAttribute(){},addEventListener(){},closest(){return this;},focus(){}};}
const saved=new Map(),groups=[];
async function api(url,opts={}) {
  if(url==='projects'&&opts.method){groups.push(opts.body.name);return {name:opts.body.name};}
  if(url==='projects')return groups;
  if(url==='files')return [...saved.keys()];
  if(url==='file'){saved.set(opts.body.name,opts.body.content);return {revision:'1'};}
  if(url.startsWith('file?'))return {content:saved.get(new URLSearchParams(url.split('?')[1]).get('name')),revision:'1'};
  throw Error(url);
}
const open=vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../static/developer.js'),'utf8')+'\n;openDeveloper',
 {el,api,btn:(t,fn)=>Object.assign(el('button',t),{click:fn}),prompt:()=>'Aurora',confirm:()=>true});
(async()=>{
  let panel=el('div');await open(panel);
  const button=t=>panel.children.find(item=>item.textContent===t);
  await button('Criar projeto').click();
  panel.children.find(x=>x.tag==='input').value='src/main.py';
  panel.children.find(x=>x.tag==='textarea').value='print("Aurora")';
  await button('Salvar arquivo').click();
  panel=el('div');await open(panel);
  const [project,file]=panel.children.filter(x=>x.tag==='select');
  project.value='Aurora';await project.onchange();
  file.value='src/main.py';await file.onchange();
  assert.equal(panel.children.find(x=>x.tag==='textarea').value,'print("Aurora")');
  console.log('Editor: projeto e arquivo reabertos');
})().catch(e=>{console.error(e);process.exitCode=1;});
