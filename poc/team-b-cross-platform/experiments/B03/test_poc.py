import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
import uuid

def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0)); return s.getsockname()[1]

class PoCTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.port = free_port(); cls.url = f'http://127.0.0.1:{cls.port}/api/documents/demo'; cls.start()

    @classmethod
    def start(cls):
        env = dict(os.environ, B03_DB=os.path.join(cls.tmp.name,'test.db'), B03_PORT=str(cls.port))
        cls.proc = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__),'server.py')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                with urllib.request.urlopen(cls.url+'/annotations?user=alice',timeout=.2): return
            except (OSError, urllib.error.URLError): time.sleep(.05)
        raise RuntimeError('server failed to start')

    @classmethod
    def tearDownClass(cls): cls.proc.terminate(); cls.proc.wait(); cls.tmp.cleanup()

    def req(self,path,method='GET',data=None,user='alice'):
        request=urllib.request.Request(self.url+path, data=None if data is None else json.dumps(data).encode(),method=method,headers={'Content-Type':'application/json','X-Demo-User':user})
        try:
            with urllib.request.urlopen(request,timeout=5) as r: return r.status,json.load(r)
        except urllib.error.HTTPError as e: return e.code,json.load(e)

    def test_sync_replay_permissions_and_persistence(self):
        status,snapshot=self.req('/annotations?user=alice'); cursor=snapshot['cursor']
        aid=str(uuid.uuid4()); op={'operationId':str(uuid.uuid4()),'id':aid,'page':1,'text':'first'}
        status,created=self.req('/operations','POST',op); self.assertEqual(status,200)
        self.assertEqual(self.req('/operations','POST',op)[1],created)
        self.assertEqual(self.req('/operations','POST',{**op,'text':'different'})[0],409)
        self.assertEqual(self.req('/operations','POST',{**op,'operationId':str(uuid.uuid4())},'bob')[0],403)
        self.assertEqual(self.req('/annotations?user=eve')[0],403)
        self.assertEqual(self.req('/events?user=eve&after=0')[0],403)
        with urllib.request.urlopen(self.url+f'/events?user=bob&after={cursor}',timeout=5) as stream:
            lines=[]
            while True:
                line=stream.readline().decode().strip()
                if line.startswith('data: '): lines.append(json.loads(line[6:])); break
            self.assertEqual(lines[0]['operationId'],op['operationId'])
        edit={'operationId':str(uuid.uuid4()),'id':aid,'version':1,'page':2,'text':'updated'}
        self.assertEqual(self.req('/operations','PATCH',edit)[0],200)
        self.assertEqual(self.req('/operations','PATCH',{**edit,'operationId':str(uuid.uuid4())})[0],409)
        self.proc.terminate(); self.proc.wait(); type(self).start()
        rows=self.req('/annotations?user=bob')[1]['annotations']; self.assertEqual(next(x for x in rows if x['id']==aid)['text'],'updated')
        self.assertEqual(self.req('/operations','DELETE',{'operationId':str(uuid.uuid4()),'id':aid,'version':2})[0],200)
        self.assertFalse(any(x['id']==aid for x in self.req('/annotations?user=alice')[1]['annotations']))

if __name__=='__main__': unittest.main(verbosity=2)
