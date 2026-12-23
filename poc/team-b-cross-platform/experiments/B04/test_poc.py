import json, os, socket, subprocess, sys, tempfile, time, unittest, urllib.error, urllib.request, uuid

class B04Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        with socket.socket() as s: s.bind(('127.0.0.1',0)); cls.port=s.getsockname()[1]
        cls.base=f'http://127.0.0.1:{cls.port}'; env=dict(os.environ,B04_DB=os.path.join(cls.tmp.name,'data.db'),B04_PORT=str(cls.port))
        cls.proc=subprocess.Popen([sys.executable,os.path.join(os.path.dirname(__file__),'server.py')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                with urllib.request.urlopen(cls.base+'/',timeout=.2): return
            except OSError: time.sleep(.05)
        raise RuntimeError('Server failed to start')
    @classmethod
    def tearDownClass(cls): cls.proc.terminate();cls.proc.wait();cls.tmp.cleanup()
    def req(self,path,method='GET',body=None,user='alice'):
        req=urllib.request.Request(self.base+path,data=json.dumps(body).encode() if body is not None else None,method=method,headers={'Content-Type':'application/json','X-Demo-User':user})
        try:
            with urllib.request.urlopen(req,timeout=5) as r: return r.status,json.load(r)
        except urllib.error.HTTPError as e: return e.code,json.load(e)
    def op(self,method,body,user='alice'): return self.req('/api/documents/demo/operations',method,body,user)
    def test_lww_retry_delete_and_permission(self):
        aid=str(uuid.uuid4()); new=lambda: str(uuid.uuid4())
        self.assertEqual(self.op('POST',{'id':aid,'operationId':new(),'page':1,'text':'initial'})[0],200)
        self.assertEqual(self.op('PATCH',{'id':aid,'operationId':new(),'page':1,'text':'online','version':1},'bob')[0],200)
        replay={'id':aid,'operationId':new(),'page':1,'text':'offline','version':1}
        status,result=self.op('PATCH',replay);self.assertEqual(status,200);self.assertTrue(result['event']['staleOverwrite']);self.assertEqual(result['event']['annotation']['version'],3)
        self.assertEqual(self.op('PATCH',replay)[1],result)
        self.assertEqual(self.req('/api/documents/demo/annotations?user=alice')[1]['annotations'][0]['text'],'offline')
        self.assertEqual(self.op('DELETE',{'id':aid,'operationId':new(),'version':1})[0],200)
        self.assertEqual(self.op('PATCH',{'id':aid,'operationId':new(),'page':1,'text':'resurrect','version':3})[0],404)
        self.req('/api/demo/permission','POST',{'user':'bob','canWrite':False})
        self.assertEqual(self.op('POST',{'id':new(),'operationId':new(),'page':1,'text':'denied'},'bob')[0],403)
        self.req('/api/demo/permission','POST',{'user':'bob','canWrite':True})
    def test_offline_shell_resources(self):
        with urllib.request.urlopen(self.base+'/') as r: self.assertIn(b'indexedDB.open',r.read())
        with urllib.request.urlopen(self.base+'/sw.js') as r: self.assertIn(b'caches.open',r.read())

if __name__=='__main__': unittest.main(verbosity=2)
