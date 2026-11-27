import asyncio
import json
import re
from contextlib import closing
from datetime import datetime, timedelta
from typing import Literal
from urllib.parse import urlsplit
from xml.etree import ElementTree

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field


class Item(BaseModel):
    content: str = Field(min_length=1,max_length=20000)
    due: str = Field(default="",max_length=40)
    kind: Literal["tarefa","compromisso","lembrete"] = "tarefa"
    remind: bool = False


def initialize(connect):
    with closing(connect()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        existing={row[1] for row in c.execute("PRAGMA table_info(tasks)")}
        for name,field in {"kind":"TEXT DEFAULT 'tarefa'","remind":"INTEGER DEFAULT 0","seen":"INTEGER DEFAULT 0"}.items():
            if name not in existing:
                c.execute(f"ALTER TABLE tasks ADD COLUMN {name} {field}")
        c.execute("CREATE TABLE IF NOT EXISTS news_cache(source TEXT PRIMARY KEY, items TEXT, updated TEXT)")


def fields(item,tz):
    content=item.content.strip()
    if not content:
        raise HTTPException(400,"Escreva um título.")
    remind=item.remind or item.kind=="lembrete"
    due=item.due
    if due:
        try:
            if "T" not in due: raise ValueError()
            value=datetime.fromisoformat(due)
            if value.tzinfo: value=value.astimezone(tz)
            due=value.replace(tzinfo=None).isoformat(timespec="minutes")
        except ValueError: raise HTTPException(400,"Data ou horário inválido.")
    if not due and (remind or item.kind=="compromisso"):
        raise HTTPException(400,"Escolha a data e o horário.")
    return content,due,item.kind,int(remind)


def agenda_router(connect,tz):
    router=APIRouter(prefix="/api")
    @router.get("/tasks")
    def tasks():
        with closing(connect()) as c:
            return [dict(row) for row in c.execute("SELECT * FROM tasks ORDER BY done,due='',due,id")]
    @router.post("/tasks")
    def add(item:Item):
        with closing(connect()) as c,c:
            return {"id":c.execute("INSERT INTO tasks(content,due,kind,remind) VALUES(?,?,?,?)",fields(item,tz)).lastrowid}
    @router.put("/tasks/{i}")
    def update(i:int,item:Item):
        content,due,kind,remind=fields(item,tz)
        with closing(connect()) as c,c:
            if not c.execute("UPDATE tasks SET seen=CASE WHEN due=? AND remind=? THEN seen ELSE 0 END,content=?,due=?,kind=?,remind=? WHERE id=?",
                             (due,remind,content,due,kind,remind,i)).rowcount: raise HTTPException(404,"Item não encontrado.")
        return {"ok":True}
    @router.post("/tasks/{i}/done")
    def done(i:int):
        with closing(connect()) as c,c:
            if not c.execute("UPDATE tasks SET done=1-done WHERE id=?",(i,)).rowcount: raise HTTPException(404)
        return {"ok":True}
    @router.delete("/tasks/{i}")
    def remove(i:int):
        with closing(connect()) as c,c:
            c.execute("DELETE FROM tasks WHERE id=?",(i,))
        return {"ok":True}
    @router.get("/reminders")
    def reminders():
        with closing(connect()) as c:
            now=datetime.now(tz).replace(tzinfo=None).isoformat(timespec="minutes")
            return [dict(row) for row in c.execute("SELECT id,content,due FROM tasks WHERE done=0 AND remind=1 AND seen=0 AND due<>'' AND due<=? ORDER BY due,id LIMIT 25",(now,))]
    @router.post("/tasks/{i}/ack")
    def ack(i:int,due:str):
        with closing(connect()) as c,c:
            c.execute("UPDATE tasks SET seen=1 WHERE id=? AND due=?",(i,due))
        return {"ok":True}
    return router


def command(conn,text,clock):
    clean=re.sub(r'^lia\b[,:\s]*','',text.strip(),flags=re.I)
    task=re.fullmatch(r'(?:criar|crie|adicionar) tarefa\s*[: ]\s*(.+)',clean,re.I)
    reminder=re.fullmatch(r'me lembre de (.+?) (hoje|amanh[ãa]) [àa]s (\d{1,2})(?::|h)(\d{2})[.!]?',clean,re.I)
    if task:
        content=task[1].strip()
        conn.execute("INSERT INTO tasks(content,due) VALUES(?,'')",(content,))
        answer="Tarefa criada: "+content
    elif reminder:
        now=datetime.fromisoformat(clock())
        try:
            due=(now+timedelta(days=int(reminder[2].lower()!="hoje"))).replace(hour=int(reminder[3]),minute=int(reminder[4]),second=0,microsecond=0)
            value=due.replace(tzinfo=None).isoformat(timespec="minutes")
            conn.execute("INSERT INTO tasks(content,due,kind,remind) VALUES(?,?,'lembrete',1)",(reminder[1],value))
            answer=f"Lembrete salvo para {due:%d/%m às %H:%M}: {reminder[1]}"
        except ValueError: answer="Confira o horário. Use um valor de 00:00 a 23:59."
    elif clean.lower().startswith("me lembre de "):
        answer="Para agendar, diga “Me lembre de estudar amanhã às 18:00” ou escolha a data no painel Agenda."
    else: return None
    conn.executemany("INSERT INTO messages(role,content,created) VALUES(?,?,?)",
                     [("user",text,clock()),("assistant",answer,clock())])
    return answer


async def news_digest(connect,feeds,clock,client):
    async def one(name,url):
        try:
            response=await client.get(url)
            response.raise_for_status()
            root=ElementTree.fromstring(response.content)
            items=[]
            for node in root.findall(".//item"):
                title=node.findtext("title","").strip()
                link=node.findtext("link","").strip()
                if title and urlsplit(link).scheme in ("https","http"):
                    items.append(dict(source=name,title=title,url=link,published=node.findtext("pubDate","")))
                if len(items)==5: break
            if not items: raise ValueError("empty")
            updated=clock()
            with closing(connect()) as c,c:
                c.execute("INSERT OR REPLACE INTO news_cache VALUES(?,?,?)",(name,json.dumps(items),updated))
            return dict(source=name,items=items,status="atualizada",updated=updated)
        except (httpx.HTTPError,ValueError,ElementTree.ParseError):
            with closing(connect()) as c:
                cached=c.execute("SELECT items,updated FROM news_cache WHERE source=?",(name,)).fetchone()
            return dict(source=name,items=json.loads(cached[0]) if cached else [],updated=cached[1] if cached else None,
                        status="salva" if cached else "indisponível")
    return await asyncio.gather(*(one(name,url) for name,url in feeds.items()))
