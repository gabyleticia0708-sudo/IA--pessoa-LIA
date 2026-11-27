import asyncio
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import lia_memory as mem


class MemoryTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.connect=lambda:sqlite3.connect(Path(temp.name)/"lia.db")
        with closing(self.connect()) as db,db:
            db.executescript("""
                CREATE TABLE memories(id INTEGER PRIMARY KEY,content TEXT);
                CREATE TABLE messages(role,content,created);
                CREATE TABLE memory_vectors(id INTEGER,model,sig,vec,PRIMARY KEY(id,model));
            """)
    def ask(self,text):
        with closing(self.connect()) as db,db:
            return mem.command(db,text,lambda:'agora')

    def test_name_after_reset_correction_and_deletion(self):
        self.ask('LIA, meu nome é Letícia Gabrielly.')
        with closing(self.connect()) as db,db:
            db.execute('DELETE FROM messages')
        self.assertEqual(self.ask('Qual é o meu nome?'),'Seu nome é Letícia Gabrielly.')
        self.ask('Guarde que meu nome é Gabi')
        self.assertEqual(self.ask('Como me chamo?'),'Seu nome é Gabi.')
        with closing(self.connect()) as db,db:
            self.assertEqual(db.execute('SELECT count(*) FROM memories').fetchone()[0],1)
            db.execute("UPDATE memories SET content='Meu nome é Letícia'")
        self.assertEqual(self.ask('Qual meu nome?'),'Seu nome é Letícia.')
        with closing(self.connect()) as db,db:
            db.execute('DELETE FROM memories')
        self.assertIn('Ainda não',self.ask('Qual meu nome?'))

    def test_old_relevant_note(self):
        self.ask('Guarde que estudo robótica no sábado')
        for i in range(38):
            self.ask('Guarde que a tarefa número '+str(i)+' é escrever')
        with patch.dict('os.environ',{'LIA_EMBED_MODEL':''}):
            self.assertEqual(asyncio.run(mem.recall(self.connect,'Quando estudo robotica?','http://local')),['estudo robótica no sábado'])
        self.assertIsNone(self.ask('Escreva uma história sobre um robô'))

    def test_semantic_and_fallback(self):
        self.ask('Guarde que pedalo domingo')
        with patch.dict('os.environ',{'LIA_EMBED_MODEL':'modelo'}), patch('lia_memory.httpx.AsyncClient') as client:
            post=AsyncMock(return_value=httpx.Response(200,json={'embeddings':[[1,0],[1,0]]},request=httpx.Request('POST','http://local')))
            client.return_value.__aenter__.return_value.post=post
            self.assertEqual(asyncio.run(mem.recall(self.connect,'bicicleta','http://local')),['pedalo domingo'])
            post.side_effect=httpx.ConnectError('indisponível')
            self.assertEqual(asyncio.run(mem.recall(self.connect,'domingo','http://local')),['pedalo domingo'])
