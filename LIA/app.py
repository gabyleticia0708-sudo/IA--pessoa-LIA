import os, sqlite3, json, secrets, hashlib, hmac, asyncio, base64, io, zipfile, tempfile, subprocess, shutil, time
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from contextlib import closing
import httpx
import lia_assistant
import lia_memory
import access
from device_login import device_router
from developer_panel import developer_routes
from lia_core import conversation
import xml.etree.ElementTree as ET
from fastapi import FastAPI, Request, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel, Field

ROOT=Path(__file__).resolve().parent
os.umask(0o077)
DATA=Path(os.getenv('LIA_DATA', str(ROOT/'.data'))).resolve(); DATA.mkdir(parents=True,exist_ok=True)
try: DATA.chmod(0o700)
except OSError: pass
WORK=DATA/'workspace'; WORK.mkdir(exist_ok=True)
DB=DATA/'lia.sqlite3'
OLLAMA=os.getenv('OLLAMA_URL','http://127.0.0.1:11434').rstrip('/')
TZ=ZoneInfo(os.getenv('LIA_TZ','America/Fortaleza'))
MODELS={'llama':'llama3.2:1b','qwen':'qwen3:1.7b','coder':'qwen2.5-coder:3b','deepseek':'deepseek-r1:1.5b','gemma':'gemma3:4b','phi':'phi4-mini','mistral':'mistral:7b'}
MODES={'pessoal':'qwen','estudos':'qwen','programadora':'coder','visão':'gemma','criativo':'qwen','rápido':'llama','raciocínio':'deepseek','foco':'llama','offline':'qwen','privacidade':'qwen','automático':'qwen'}
FEEDS={'Tecnologia':'https://www.tecmundo.com.br/rss','Brasil':'https://g1.globo.com/rss/g1/'}
def config_secret():
    p=DATA/'session.key'
    if not p.exists(): p.write_text(secrets.token_hex(48)); p.chmod(0o600)
    return p.read_text().strip()
def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with closing(db()) as c, c:
    c.executescript('CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT); CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,role TEXT,content TEXT,created TEXT); CREATE TABLE IF NOT EXISTS memories(id INTEGER PRIMARY KEY,content TEXT); CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY,content TEXT,due TEXT,done INTEGER DEFAULT 0);')
    c.executescript("""
        CREATE TABLE IF NOT EXISTS memory_vectors(id INTEGER,model TEXT,sig TEXT,vec TEXT,PRIMARY KEY(id,model));
        CREATE TRIGGER IF NOT EXISTS clear_vectors_on_delete AFTER DELETE ON memories BEGIN DELETE FROM memory_vectors WHERE id=OLD.id; END;
        CREATE TRIGGER IF NOT EXISTS clear_vectors_on_edit AFTER UPDATE ON memories BEGIN DELETE FROM memory_vectors WHERE id=OLD.id; END;
    """)
def get(k,default=None):
    with closing(db()) as c:
        r=c.execute('SELECT v FROM settings WHERE k=?',(k,)).fetchone(); return r[0] if r else default
def put(k,v):
    with closing(db()) as c,c: c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(k,v))
def rows(sql,args=()):
    with closing(db()) as c: return [dict(x) for x in c.execute(sql,args)]
def write(sql,args=()):
    with closing(db()) as c,c: return c.execute(sql,args).lastrowid
def now(): return datetime.now(TZ).isoformat(timespec='seconds')
def digest(p,s): return hashlib.scrypt(p.encode(),salt=bytes.fromhex(s),n=16384,r=8,p=1).hex()
app=FastAPI(title='LIA',docs_url=None,redoc_url=None,openapi_url=None)
access.initialize(db)
lia_assistant.initialize(db)
app.include_router(lia_assistant.agenda_router(db,TZ))
DB.chmod(0o600)
app.include_router(device_router(db))
app.include_router(developer_routes(WORK))
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
# Browser writes require same-origin custom header, preventing ordinary cross-site forms.
@app.middleware('http')
async def guard(request,call_next):
    if request.url.path.startswith('/api/'):
        if request.method not in ('GET','HEAD') and request.headers.get('x-lia-client')!='1': return JSONResponse({'detail':'Requisição não autorizada'},403)
        if request.url.path not in ('/api/session','/api/login','/api/setup','/api/device/unlock/options','/api/device/unlock/finish'):
            if not access.active(db,request.session,touch=request.url.path!="/api/reminders"):
                request.session.clear(); return JSONResponse({'detail':'Sessão bloqueada'},401)
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'; response.headers['X-Content-Type-Options']='nosniff'; response.headers['Referrer-Policy']='no-referrer'; response.headers['X-Frame-Options']='DENY'
    return response
app.add_middleware(SessionMiddleware,secret_key=config_secret(),same_site='strict',https_only=os.getenv('LIA_HTTPS','0')=='1',max_age=1800)
@app.get('/sw.js')
def service_worker(): return Response((ROOT/'static/sw.js').read_text(),media_type='application/javascript',headers={'Service-Worker-Allowed':'/'})
@app.get('/')
def index(): return HTMLResponse((ROOT/'static/index.html').read_text())
class Password(BaseModel): password:str=Field(min_length=10,max_length=256)
@app.get('/api/session')
def session(r:Request): return {'configured':bool(get('password')),'authenticated':access.active(db,r.session),'device':bool(rows('SELECT 1 FROM device_key LIMIT 1'))}
@app.post('/api/setup')
def setup(p:Password,r:Request):
    # Initial setup requires Codespaces private forwarded port or localhost.
    salt=secrets.token_hex(16)
    with closing(db()) as c,c:
        try: c.execute('INSERT INTO settings VALUES(?,?)',('password',salt+':'+digest(p.password,salt)))
        except sqlite3.IntegrityError: raise HTTPException(409,'Já configurada')
    access.start(db,r.session); r.session['password_at']=time.time(); return {'ok':True}
_failures=[]
@app.post('/api/login')
def login(p:Password,r:Request):
    _failures[:]=[x for x in _failures if time.time()-x<60]
    if len(_failures)>=8: raise HTTPException(429,'Muitas tentativas. Aguarde um minuto.')
    stored=get('password','')
    if not stored: raise HTTPException(400,'Configure primeiro')
    s,h=stored.split(':')
    if not hmac.compare_digest(h,digest(p.password,s)):
        _failures.append(time.time()); raise HTTPException(401,'Senha incorreta')
    _failures.clear(); access.start(db,r.session); r.session['password_at']=time.time(); return {'ok':True}
@app.post('/api/logout')
def logout(r:Request): access.end(db,r.session); return {'ok':True}
@app.get('/api/models')
async def models():
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            r=await c.get(OLLAMA+'/api/tags'); r.raise_for_status(); installed=[x['name'] for x in r.json()['models']]
        return {'models':MODELS,'installed':installed,'online':True,'modes':MODES}
    except Exception: return {'models':MODELS,'installed':[],'online':False,'modes':MODES}
@app.get('/api/history')
def history(): return rows('SELECT * FROM messages ORDER BY id DESC LIMIT 100')[::-1]
@app.delete('/api/history')
def clear_history(): write('DELETE FROM messages'); return {'ok':True}
@app.get('/api/memory')
def memory(q:str=''):
    entries = rows('SELECT id,content FROM memories ORDER BY id DESC')
    if not q.strip(): return entries
    return [{'id':row[0],'content':row[1]} for score,row in lia_memory.ranked([(entry['id'],entry['content']) for entry in entries],q) if score>0 or lia_memory.fold(q) in lia_memory.fold(row[1])]
class Content(BaseModel): content:str=Field(min_length=1,max_length=20000)
@app.post('/api/memory')
def add_memory(p:Content):
    with closing(db()) as conn,conn:
        conn.execute('BEGIN IMMEDIATE')
        try: return {'id':lia_memory.store(conn,p.content)}
        except ValueError as exc: raise HTTPException(400,str(exc))
@app.put('/api/memory/{i}')
def edit_memory(i:int,p:Content): write('UPDATE memories SET content=? WHERE id=?',(p.content,i)); return {'ok':True}
@app.delete('/api/memory/{i}')
def del_memory(i:int): write('DELETE FROM memories WHERE id=?',(i,)); return {'ok':True}
@app.get('/api/clock')
def clock(): return {'time':now(),'zone':str(TZ)}
@app.get('/api/news/digest')
async def fetch_news():
    async with httpx.AsyncClient(timeout=8,follow_redirects=True) as client:
        return await lia_assistant.news_digest(db,FEEDS,now,client)
@app.get('/api/news')
async def news(): return [item for source in await fetch_news() for item in source['items']]
class Chat(BaseModel): text:str=Field(min_length=1,max_length=50000); model:str='llama'; mode:str='pessoal'; image:str|None=None
_lock=asyncio.Lock()
def choose(p):
    if p.image: return 'gemma'
    if p.mode=='automático':
        s=p.text.lower()
        if any(x in s for x in ('código','python','javascript','flask','sql','programa')): return 'coder'
        if any(x in s for x in ('calcule','matemática','raciocínio')): return 'deepseek'
    return p.model if p.model in MODELS else MODES.get(p.mode,'qwen')
@app.post('/api/chat')
async def chat(p:Chat):
    key=choose(p); model=MODELS[key]
    if p.image:
        if len(p.image)>8_000_000: raise HTTPException(413,'Imagem muito grande')
        try: base64.b64decode(p.image,validate=True)
        except Exception: raise HTTPException(400,'Imagem inválida')
    sys='Você é LIA, assistente generativa pessoal. Responda em português brasileiro, com clareza. Não alegue executar ações externas que não realizou. Modo: '+p.mode+'. Data/hora do servidor: '+now()+'. Memórias fornecidas pelo usuário: '
    user={'role':'user','content':p.text};
    if p.image: user['images']=[p.image]
    async def generate():
        def event(**kw): return json.dumps(kw,ensure_ascii=False)+'\n'
        async with _lock:
            if not p.image:
                with closing(db()) as conn,conn:
                    conn.execute('BEGIN IMMEDIATE')
                    answer=lia_assistant.command(conn,p.text,now) or lia_memory.command(conn,p.text,now)
                if answer is not None:
                    yield event(token=answer)
                    yield event(done=True)
                    return
            yield event(model=model)
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(180, connect=5)) as client:
                    mem=await lia_memory.recall(db,p.text,OLLAMA)
                    async for token in conversation(client, OLLAMA, model, sys+json.dumps(mem,ensure_ascii=False), user, db, now):
                        yield event(token=token)
                yield event(done=True)
            except httpx.ConnectError:
                yield event(error='Não consegui conectar ao Ollama. Inicie a LIA com bash iniciar_lia.sh.')
            except httpx.TimeoutException:
                yield event(error='O Ollama demorou para responder. Tente novamente.')
            except asyncio.CancelledError: raise
            except Exception as e: yield event(error=str(e) or 'Ollama não disponível. Execute bash iniciar_lia.sh.')
    return StreamingResponse(generate(),media_type='application/x-ndjson')
@app.post('/api/transcribe')
async def transcribe(file:UploadFile=File(...)):
    content=await file.read(12_000_001)
    if len(content)>12_000_000: raise HTTPException(413,'Áudio muito grande')
    try: return {'text':await asyncio.to_thread(transcribe_sync,content)}
    except Exception as e: raise HTTPException(503,'Voz offline indisponível: '+str(e))
_whisper=None
def transcribe_sync(content):
    global _whisper
    from faster_whisper import WhisperModel
    if _whisper is None: _whisper=WhisperModel(os.getenv('LIA_WHISPER','tiny'),device='cpu',compute_type='int8',download_root=str(DATA/'whisper'),local_files_only=True)
    segments,_=_whisper.transcribe(io.BytesIO(content),language='pt',vad_filter=True)
    return ' '.join(s.text.strip() for s in segments)
class Speech(BaseModel): text:str=Field(min_length=1,max_length=3000); speed:float=Field(default=1,ge=.5,le=2)
@app.post('/api/speak')
async def speak(p:Speech):
    voice=DATA/'voice'/'pt_BR-faber-medium.onnx'
    # Prefer a user-installed female Portuguese Piper voice; path is local configuration.
    voice=Path(os.getenv('LIA_PIPER_VOICE',str(voice)))
    if not voice.is_file(): raise HTTPException(503,'Instale e configure uma voz Piper em LIA_PIPER_VOICE.')
    def run():
        from piper import PiperVoice, SynthesisConfig
        import wave
        v=PiperVoice.load(str(voice)); b=io.BytesIO()
        with wave.open(b,'wb') as w: v.synthesize_wav(p.text,w,syn_config=SynthesisConfig(length_scale=1/p.speed))
        return b.getvalue()
    try: return Response(await asyncio.to_thread(run),media_type='audio/wav')
    except Exception as e: raise HTTPException(503,str(e))
@app.post('/api/inspect-zip')
async def inspect_zip(file:UploadFile=File(...)):
    b=await file.read(20_000_001)
    if len(b)>20_000_000: raise HTTPException(413,'ZIP muito grande')
    try:
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            info=z.infolist(); parts=[]; budget=30000
            for i in info[:150]:
                if i.is_dir() or i.file_size>100000 or budget<=0: continue
                if Path(i.filename).suffix.lower() not in ('.py','.js','.html','.css','.sql','.md','.json','.txt'): continue
                if any(x in i.filename.lower() for x in ('.env','secret','password','credential','private_key')): continue
                content=z.read(i).decode('utf-8',errors='replace')[:min(3000,budget)]; budget-=len(content); parts.append(i.filename+'\n'+content)
            return {'files':[i.filename for i in info[:300]],'sample':'\n\n'.join(parts)}
    except zipfile.BadZipFile: raise HTTPException(400,'ZIP inválido')

@app.post('/api/vision/preview')
async def vision_preview(file: UploadFile = File(...), page: int = 1):
    from lia_vision import preview, VisionError
    data = await file.read(12_000_001)
    if len(data) > 12_000_000:
        raise HTTPException(413, "O limite é de 12 MB por arquivo.")
    try:
        return await asyncio.to_thread(preview, data, page)
    except VisionError as exc:
        raise HTTPException(400, str(exc)) from exc
