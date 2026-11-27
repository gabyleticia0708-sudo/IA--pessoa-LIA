import hashlib
import json
import math
import os
import re
import unicodedata
from contextlib import closing

import httpx


def fold(text):
    simple = unicodedata.normalize("NFKD", text.casefold())
    return "".join(letter for letter in simple if not unicodedata.combining(letter))


STOP = set("a o as os um uma uns umas de da do das dos para com em no na nos nas eu me meu minha meus minhas qual quais que e por como sobre voce pode diga fale alguma coisa mesmo mais favor".split())
NAME = re.compile(r"(?:meu nome [ée]|me chamo|pode me chamar de)\s+([^\W\d_][\wÀ-ÿ'’-]*(?: [^\W\d_][\wÀ-ÿ'’-]*){0,6})[.!]?", re.I)
REMEMBER = re.compile(r"(?:lembre(?:-se)?(?: de)?|guarde|memorize|salve na mem[óo]ria)\s+(?:que\s+)?(.+)", re.I|re.S)


def tokens(text):
    return set(re.findall(r"\w+",fold(text))) - STOP


def name_in(text):
    match = NAME.fullmatch(text.strip())
    if not match or re.search(r"\b(e|mas|porque|estou|gosto|quero)\b", match[1], re.I):
        return None
    return match[1]


def store(conn, text):
    text = text.strip()
    if not text or len(text)>20000:
        raise ValueError("Use entre 1 e 20.000 caracteres na memória.")
    existing = conn.execute("SELECT id,content FROM memories ORDER BY id DESC").fetchall()
    name = name_in(text)
    matches = [i for i,content in existing if (name and name_in(content)) or fold(content.strip())==fold(text)]
    if matches:
        conn.execute("UPDATE memories SET content=? WHERE id=?", (text,matches[0]))
        conn.executemany("DELETE FROM memories WHERE id=?", [(i,) for i in matches[1:]])
        return matches[0]
    return conn.execute("INSERT INTO memories(content) VALUES(?)",(text,)).lastrowid


def command(conn, text, clock):
    clean = re.sub(r"^lia\b[\s,:-]*","",text.strip(), flags=re.I)
    remember = REMEMBER.fullmatch(clean)
    name = name_in(clean)
    query = fold(clean).rstrip(" .?!")
    if remember or name:
        note = remember[1].strip() if remember else clean
        if len(note)>20000:
            return "A memória aceita até 20.000 caracteres."
        store(conn,note)
        answer = "Guardei na memória: " + note
    elif query in {"qual e o meu nome","qual o meu nome","qual meu nome","qual e meu nome","como me chamo","voce lembra do meu nome"}:
        names = (name_in(row[0]) for row in conn.execute("SELECT content FROM memories ORDER BY id DESC"))
        saved = next((name for name in names if name),None)
        answer = "Seu nome é "+saved+"." if saved else "Ainda não tenho seu nome salvo. Diga “Meu nome é…” para guardar."
    else:
        return None
    conn.executemany("INSERT INTO messages(role,content,created) VALUES(?,?,?)",
                     [("user",text,clock()),("assistant",answer,clock())])
    return answer


def ranked(records,query):
    words = tokens(query)
    def score(record):
        found = tokens(record[1])
        return len(words & found) / math.sqrt(max(1,len(found)))
    return sorted(((score(row), row) for row in records), key=lambda pair:(pair[0],pair[1][0]),reverse=True)


async def recall(connect, query, ollama):
    with closing(connect()) as conn:
        records=conn.execute("SELECT id,content FROM memories ORDER BY id DESC").fetchall()
    candidates=ranked(records,query)
    scores={row[0]:min(1,score) for score,row in candidates}
    model=os.getenv("LIA_EMBED_MODEL","").strip()
    if model and candidates:
        try:
            await semantic_scores(connect,query,ollama,model,candidates,scores)
        except (httpx.HTTPError,ValueError,KeyError,TypeError,OverflowError):
            pass
    picked=sorted(records,key=lambda row:(scores[row[0]],row[0]),reverse=True)
    return [row[1][:850] for row in picked if scores[row[0]]>0][:5]


async def semantic_scores(connect, query, ollama, model, candidates, scores):
    with closing(connect()) as conn:
        cache={i:(sig,vec) for i,sig,vec in conn.execute("SELECT id,sig,vec FROM memory_vectors WHERE model=?",(model,))}
    vectors={}
    missing=[]
    for _,(i,content) in candidates:
        sig=hashlib.sha256(content.encode()).hexdigest()
        if i in cache and cache[i][0]==sig:
            vectors[i]=json.loads(cache[i][1])
        elif len(missing)<12:
            missing.append((i,sig,content[:1200]))
    async with httpx.AsyncClient(timeout=httpx.Timeout(8,connect=2)) as client:
        response=await client.post(ollama+"/api/embed",json={"model":model,"input":[query[:1200],*[row[2] for row in missing]]})
        response.raise_for_status()
        embeddings=response.json()["embeddings"]
    if len(embeddings)!=len(missing)+1:
        return
    probe=embeddings[0]
    with closing(connect()) as conn, conn:
        for (i,sig,_),vec in zip(missing,embeddings[1:]):
            vectors[i]=vec
            conn.execute("INSERT OR REPLACE INTO memory_vectors(id,model,sig,vec) SELECT ?,?,?,? WHERE EXISTS(SELECT 1 FROM memories WHERE id=?)",
                         (i,model,sig,json.dumps(vec),i))
    for i,vec in vectors.items():
        if len(vec)!=len(probe):
            continue
        norm=math.hypot(*vec)*math.hypot(*probe)
        cosine=sum(x*y for x,y in zip(probe,vec))/norm if norm else 0
        if cosine>=0.5:
            scores[i]+=cosine
