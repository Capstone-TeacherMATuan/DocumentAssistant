"""Sequential local end-to-end measurements; start server.py before running."""
import argparse, csv, json, math, time, urllib.request, uuid

p=argparse.ArgumentParser(); p.add_argument('--count',type=int,default=100); p.add_argument('--port',type=int,default=8000); p.add_argument('--output',default='measurements.csv'); args=p.parse_args()
if args.count < 1: p.error('--count must be positive')
base=f'http://127.0.0.1:{args.port}/api/documents/demo'
with urllib.request.urlopen(base+'/annotations?user=bob',timeout=5) as r: cursor=json.load(r)['cursor']
rows=[]
with urllib.request.urlopen(base+f'/events?user=bob&after={cursor}',timeout=10) as stream:
    for i in range(args.count):
        data={'operationId':str(uuid.uuid4()),'id':str(uuid.uuid4()),'page':1,'text':f'synthetic measurement {i}'}
        request=urllib.request.Request(base+'/operations',data=json.dumps(data).encode(),headers={'Content-Type':'application/json','X-Demo-User':'alice'},method='POST')
        start=time.monotonic(); status='ok'; latency=''; error=''
        try:
            with urllib.request.urlopen(request,timeout=10) as response: result=json.load(response)
            while True:
                line=stream.readline().decode()
                if not line: raise RuntimeError('stream closed')
                if line.startswith('data: '):
                    event=json.loads(line[6:])
                    if event['operationId']==data['operationId']:
                        latency=round((time.monotonic()-start)*1000,3)
                        if event['annotation']['text']!=data['text']: raise RuntimeError('incorrect payload')
                        break
        except Exception as exc: status='failed'; error=str(exc)
        rows.append({'operation_id':data['operationId'],'action':'create','latency_ms':latency,'status':status,'error':error})
        if status != 'ok': print('Stopping after failure:',error); break
with open(args.output,'w',newline='',encoding='utf-8') as f:
    writer=csv.DictWriter(f,fieldnames=['operation_id','action','latency_ms','status','error']); writer.writeheader(); writer.writerows(rows)
values=sorted(r['latency_ms'] for r in rows if r['status']=='ok')
if values: print(f'{len(values)}/{len(rows)} succeeded; p50={values[math.ceil(.50*len(values))-1]:.3f} ms; p95={values[math.ceil(.95*len(values))-1]:.3f} ms; saved {args.output}')
print('Sequential local create events only; not three-platform coverage or full correctness validation.')
