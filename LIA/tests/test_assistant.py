import asyncio
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
import lia_assistant as assistant


class AssistantTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/"old.db"
        with closing(self.db()) as c,c:
            c.executescript("""CREATE TABLE tasks(id INTEGER PRIMARY KEY,content TEXT,due TEXT,done INTEGER DEFAULT 0);
                INSERT INTO tasks(content,due) VALUES('Antiga','');
                CREATE TABLE messages(role,content,created);""")
        assistant.initialize(self.db)
        app=FastAPI()
        app.include_router(assistant.agenda_router(self.db,ZoneInfo('America/Fortaleza')))
        self.client=TestClient(app)

    def db(self):
        c=sqlite3.connect(self.path)
        c.row_factory=sqlite3.Row
        return c

    def test_edit_alert_and_ack(self):
        self.assertEqual(self.client.get('/api/tasks').json()[0]['kind'],'tarefa')
        item=dict(content='Revisão',kind='lembrete',due='2020-04-10T18:00:00Z')
        ident=self.client.post('/api/tasks',json=item).json()['id']
        due=self.client.get('/api/reminders').json()[0]['due']
        self.assertEqual(due,'2020-04-10T15:00')
        self.client.post(f'/api/tasks/{ident}/ack',params={'due':due})
        self.assertEqual(self.client.get('/api/reminders').json(),[])
        item['due']='2020-04-11T18:00'
        self.client.put(f'/api/tasks/{ident}',json=item)
        self.assertEqual(len(self.client.get('/api/reminders').json()),1)
        self.client.post(f'/api/tasks/{ident}/done')
        self.assertEqual(self.client.get('/api/reminders').json(),[])
        item['due']=''
        self.assertEqual(self.client.post('/api/tasks',json=item).status_code,400)

    def test_chat_calendar_turnover(self):
        clock=lambda:'2026-12-31T20:00:00-03:00'
        with closing(self.db()) as c,c:
            answer=assistant.command(c,'Me lembre de estudar amanhã às 09:15',clock)
            self.assertIn('01/01 às 09:15',answer)
            self.assertEqual(c.execute("SELECT due FROM tasks WHERE remind=1").fetchone()[0],'2027-01-01T09:15')
            assistant.command(c,'Me lembre de estudar hoje às 27:15',clock)
            assistant.command(c,'Criar tarefa: revisar SQL',clock)
            self.assertEqual(c.execute('SELECT count(*) FROM tasks').fetchone()[0],3)

    def test_news_cache(self):
        async def exercise():
            feeds={'Brasil':'https://example.test/rss'}
            async def fetch(status):
                content=b'<rss><channel><item><title>Teste</title><link>https://example.test/1</link></item></channel></rss>'
                transport=httpx.MockTransport(lambda req:httpx.Response(status,content=content))
                async with httpx.AsyncClient(transport=transport) as client:
                    return (await assistant.news_digest(self.db,feeds,lambda:'2026-11-26T10:00:00-03:00',client))[0]
            self.assertEqual((await fetch(503))['status'],'indisponível')
            live=await fetch(200)
            cached=await fetch(503)
            self.assertEqual(live['status'],'atualizada')
            self.assertEqual(cached['status'],'salva')
            self.assertEqual(live['items'],cached['items'])
        asyncio.run(exercise())
