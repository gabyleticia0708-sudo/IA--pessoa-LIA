import os,tempfile,unittest
_tmp=tempfile.TemporaryDirectory();os.environ['LIA_DATA']=_tmp.name
from app import app, MODELS
from fastapi.testclient import TestClient
class TestLia(unittest.TestCase):
 def test_flow(self):
  c=TestClient(app);h={'X-LIA-Client':'1'}
  self.assertEqual(c.get('/api/history').status_code,401)
  self.assertEqual(c.post('/api/setup',headers=h,json={'password':'uma-senha-segura'}).status_code,200)
  self.assertEqual(c.post('/api/memory',headers=h,json={'content':'Projeto LIA'}).status_code,200)
  self.assertEqual(c.get('/api/memory').json()[0]['content'],'Projeto LIA')
  self.assertEqual(c.post('/api/file',headers=h,json={'name':'../secret','content':'a'}).status_code,400)
  self.assertEqual(c.post('/api/file',headers=h,json={'name':'test.py','content':'print(1)'}).status_code,200)
  self.assertEqual(c.get('/api/file?name=test.py').json()['content'],'print(1)')
  self.assertEqual(c.post('/api/logout',headers=h).status_code,200)
  self.assertEqual(c.get('/api/memory').status_code,401)
