"""Measure synthetic sequential HTTP replay, not the browser offline queue."""
import argparse, csv, json, math, os, platform, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request, uuid

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--runs', type=int, default=20)
parser.add_argument('--operations', type=int, default=100)
parser.add_argument('--output', default='b04-replay-results')
args = parser.parse_args()
if args.runs < 1 or args.operations < 1: parser.error('counts must be positive')

with socket.socket() as sock:
    sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]
base = f'http://127.0.0.1:{port}'
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def request(path, method='GET', data=None):
    raw = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(base + path, data=raw, method=method, headers={'Content-Type':'application/json','X-Demo-User':'alice'})
    with opener.open(req, timeout=10) as res: return json.load(res)

raw_rows, run_rows = [], []
with tempfile.TemporaryDirectory() as temp:
    env = dict(os.environ, B04_PORT=str(port), B04_DB=os.path.join(temp,'test.db'))
    proc = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__),'server.py')], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try: request('/api/documents/demo/annotations?user=alice'); break
            except (OSError, urllib.error.URLError): time.sleep(.05)
        else: raise RuntimeError('server did not start')
        for run in range(1,args.runs+1):
            batch = [{'id':str(uuid.uuid4()),'operationId':str(uuid.uuid4()),'page':1,'text':f'run {run} operation {i}'} for i in range(args.operations)]
            start = time.monotonic(); ok=0
            for op in batch:
                t = time.monotonic()
                try:
                    result = request('/api/documents/demo/operations','POST',op)
                    matched = result.get('event',{}).get('operationId') == op['operationId'] and result['event']['annotation']['text'] == op['text']
                    status = 'acknowledged' if matched else 'unexpected_response'
                    if matched: ok += 1
                except Exception as exc:
                    status = 'error: ' + str(exc)
                raw_rows.append({'run':run,'operation_id':op['operationId'],'annotation_id':op['id'],'action':'create','latency_ms':round((time.monotonic()-t)*1000,3),'status':status})
            elapsed=round((time.monotonic()-start)*1000,3)
            snapshot=request('/api/documents/demo/annotations?user=alice')['annotations']; stored={a['id']:a for a in snapshot}
            matches=sum(1 for op in batch if op['id'] in stored and stored[op['id']]['text']==op['text'])
            run_rows.append({'run':run,'requested':len(batch),'acknowledged':ok,'snapshot_matches':matches,'replay_ms':elapsed})
            print(f'run {run}/{args.runs}: acknowledged {ok}/{len(batch)}, snapshot {matches}/{len(batch)}, replay {elapsed} ms',flush=True)
    finally:
        proc.terminate(); proc.wait(timeout=10)

for suffix, rows in [('operations',raw_rows),('runs',run_rows)]:
    with open(args.output+'-'+suffix+'.csv','w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
times=sorted(r['replay_ms'] for r in run_rows)
summary={'environment':platform.platform(),'python':platform.python_version(),'runs':len(run_rows),'operations_requested':len(raw_rows),'acknowledged':sum(r['acknowledged'] for r in run_rows),'snapshot_matches':sum(r['snapshot_matches'] for r in run_rows),'p95_replay_ms_nearest_rank':times[math.ceil(.95*len(times))-1],'scope':'Synthetic sequential HTTP create replay to local server; excludes browser queue, offline disconnect, UI, reconnect setup, and snapshot verification time.'}
with open(args.output+'-summary.json','w',encoding='utf-8') as f: json.dump(summary,f,indent=2)
print(json.dumps(summary,indent=2))
