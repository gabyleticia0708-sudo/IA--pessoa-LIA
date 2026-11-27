import tempfile
import unittest
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient

from developer_panel import developer_routes


class DeveloperTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.client = self.reopen()

    def reopen(self):
        app = FastAPI()
        app.include_router(developer_routes(self.root))
        return TestClient(app)

    def test_reopen_project_and_legacy(self):
        (self.root/"rascunho.py").write_text("print(1)")
        self.assertEqual(self.client.post('/api/projects',json={'name':'Aurora'}).status_code,200)
        data = {'name':'Aurora/src/main.py','content':'print("Olá")','revision':''}
        result = self.client.post('/api/file',json=data)
        self.assertEqual(result.status_code,200)
        client = self.reopen()
        self.assertEqual(client.get('/api/projects').json(),['Aurora'])
        self.assertEqual(client.get('/api/files').json(),['Aurora/src/main.py','rascunho.py'])
        self.assertEqual(client.get('/api/file',params={'name':data['name']}).json()['content'],data['content'])
        self.assertEqual(client.post('/api/file',json=data).status_code,409)
        data.update(content='',revision=result.json()['revision'])
        self.assertEqual(client.post('/api/file',json=data).status_code,200)

    def test_path_and_size(self):
        for name in ('../outside','/outside','a/../../outside'):
            self.assertEqual(self.client.post('/api/file',json={'name':name,'content':'x'}).status_code,400)
        self.assertEqual(self.client.post('/api/file',json={'name':'utf.txt','content':'ã'*250001}).status_code,413)

    def test_check(self):
        for name,content,ok in [('x.py','raise AssertionError',True),('x.py','if True\n pass',False),
                                ('x.json','{"x":3}',True),('x.json','{',False)]:
            result=self.client.post('/api/code/check',json={'name':name,'content':content}).json()
            self.assertEqual(result['ok'],ok)
            if not ok:self.assertEqual(result['line'],1)
