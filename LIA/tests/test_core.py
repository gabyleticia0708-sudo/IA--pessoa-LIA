import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import httpx

from lia_core import conversation


class CoreTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.connect = lambda: sqlite3.connect(Path(temp.name) / "test.db")
        with closing(self.connect()) as db:
            db.execute("CREATE TABLE messages(id INTEGER PRIMARY KEY, role, content, created)")
        self.requests = []
        self.status = 200
        self.frames = [{"message": {"content": "Lua"}}, {"done": True}]

    async def ask(self, text, model="llama3.2:1b"):
        def handle(request):
            self.assertEqual(request.url.path, "/api/chat")
            self.requests.append(json.loads(request.content))
            body = "\n".join(json.dumps(frame) for frame in self.frames)
            return httpx.Response(self.status, text=body)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            user = {"role": "user", "content": text}
            return "".join([part async for part in conversation(
                client, "http://localhost", model, "Responda em português.",
                user, self.connect, lambda: "agora"
            )])

    async def test_follow_up(self):
        self.assertEqual(await self.ask("Meu projeto se chama Lua."), "Lua")
        await self.ask("Qual o nome?", model="qwen3:1.7b")
        self.assertEqual(self.requests[1]["model"], "qwen3:1.7b")
        self.assertEqual([m["content"] for m in self.requests[1]["messages"][1:]],
                         ["Meu projeto se chama Lua.", "Lua", "Qual o nome?"])

    async def test_incomplete(self):
        self.frames.pop()
        with self.assertRaisesRegex(RuntimeError, "incompleta"):
            await self.ask("Olá")
        with closing(self.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 0)

    async def test_missing_model(self):
        self.status = 404
        with self.assertRaisesRegex(RuntimeError, "ollama pull llama3.2:1b"):
            await self.ask("Olá")
