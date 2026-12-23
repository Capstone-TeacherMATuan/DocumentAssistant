import json
import os
import sqlite3
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get('B04_DB', os.path.join(ROOT, 'annotations.db'))
PORT = int(os.environ.get('B04_PORT', '8001'))
condition = threading.Condition()

def connect():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    return db

def init():
    with connect() as db:
        db.executescript('''PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS annotations (id TEXT PRIMARY KEY, document TEXT NOT NULL, page INTEGER NOT NULL, text TEXT NOT NULL, version INTEGER NOT NULL, deleted INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, document TEXT NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS operations (id TEXT PRIMARY KEY, actor TEXT NOT NULL, fingerprint TEXT NOT NULL, result TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS permissions (user TEXT PRIMARY KEY, can_write INTEGER NOT NULL);
        INSERT OR IGNORE INTO permissions VALUES ('alice',1),('bob',1);''')

def allowed(user, document, write=False):
    if document != 'demo' or user not in ('alice','bob'): return False
    with connect() as db:
        row = db.execute('SELECT can_write FROM permissions WHERE user=?',(user,)).fetchone()
    return bool(row and (not write or row['can_write']))

class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type', 'application/json; charset=utf-8'); self.send_header('Content-Length', str(len(body))); self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(body)

    def route(self):
        p = urlparse(self.path); parts = p.path.strip('/').split('/')
        return p, parts, parse_qs(p.query)

    def do_GET(self):
        p, parts, q = self.route()
        if p.path in ('/', '/sw.js'):
            body = open(os.path.join(ROOT, 'index.html' if p.path == '/' else 'sw.js'), 'rb').read()
            self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8' if p.path == '/' else 'application/javascript; charset=utf-8'); self.send_header('Cache-Control','no-cache'); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body); return
        if len(parts) != 4 or parts[:2] != ['api', 'documents'] or parts[3] not in ('annotations', 'events'):
            self.send_json(404, {'error':'not found'}); return
        document = parts[2]; user = q.get('user', [''])[0]
        if not allowed(user, document): self.send_json(403, {'error':'forbidden'}); return
        if parts[3] == 'annotations':
            with connect() as db:
                db.execute('BEGIN')
                cursor = db.execute('SELECT COALESCE(MAX(seq),0) FROM events WHERE document=?', (document,)).fetchone()[0]
                rows = [dict(r) for r in db.execute('SELECT * FROM annotations WHERE document=? AND deleted=0 ORDER BY id', (document,))]
            self.send_json(200, {'cursor':cursor, 'annotations':rows}); return
        try:
            cursor = int(self.headers.get('Last-Event-ID') or q.get('after', ['0'])[0])
            if cursor < 0: raise ValueError()
        except ValueError: self.send_json(400, {'error':'invalid cursor'}); return
        self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.send_header('Cache-Control', 'no-cache'); self.send_header('X-Accel-Buffering', 'no'); self.send_header('Connection', 'keep-alive'); self.end_headers()
        try:
            self.wfile.write(b': connected\n\n'); self.wfile.flush()
            while True:
                with condition:
                    with connect() as db:
                        rows = db.execute('SELECT seq,payload FROM events WHERE document=? AND seq>? ORDER BY seq LIMIT 100', (document,cursor)).fetchall()
                    if not rows: condition.wait(timeout=5)
                for row in rows:
                    cursor = row['seq']; self.wfile.write(('id: %s\ndata: %s\n\n' % (cursor,row['payload'])).encode()); self.wfile.flush()
                if not rows:
                    self.wfile.write(b': heartbeat\n\n'); self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError): pass

    def do_POST(self):
        if urlparse(self.path).path == '/api/demo/permission':
            try:
                length = int(self.headers.get('Content-Length','0'))
                if length <= 0 or length > 1024: raise ValueError()
                data = json.loads(self.rfile.read(length))
                if data.get('user') != 'bob' or type(data.get('canWrite')) is not bool: raise ValueError()
                with connect() as db: db.execute('UPDATE permissions SET can_write=? WHERE user=?',(int(data['canWrite']), 'bob'))
                self.send_json(200, {'ok':True})
            except (ValueError, AttributeError, json.JSONDecodeError, UnicodeDecodeError): self.send_json(400, {'error':'invalid request'})
            return
        self.mutate('create')
    def do_PATCH(self): self.mutate('edit')
    def do_DELETE(self): self.mutate('delete')

    def mutate(self, action):
        p, parts, q = self.route()
        if len(parts) != 4 or parts[:2] != ['api','documents'] or parts[3] != 'operations': self.send_json(404, {'error':'not found'}); return
        document = parts[2]; user = self.headers.get('X-Demo-User','')
        if not allowed(user,document,True): self.send_json(403, {'error':'forbidden'}); return
        try:
            length = int(self.headers.get('Content-Length','0'))
            if length <= 0 or length > 16384: raise ValueError()
            data = json.loads(self.rfile.read(length))
            if not isinstance(data,dict) or not isinstance(data.get('operationId'),str) or not data['operationId'].strip() or len(data['operationId'])>128: raise ValueError()
            if not isinstance(data.get('id'),str) or not data['id'].strip() or len(data['id'])>128: raise ValueError()
            if action != 'delete' and (not isinstance(data.get('text'),str) or len(data['text'])>2000 or type(data.get('page')) is not int or data['page']<1): raise ValueError()
            if action != 'create' and (type(data.get('version')) is not int or data['version']<1): raise ValueError()
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError): self.send_json(400, {'error':'invalid request'}); return
        fingerprint = json.dumps([action,document,data],sort_keys=True,ensure_ascii=False)
        try:
            with connect() as db:
                db.execute('BEGIN IMMEDIATE')
                prior = db.execute('SELECT * FROM operations WHERE id=?',(data['operationId'],)).fetchone()
                if prior:
                    if prior['actor'] != user or prior['fingerprint'] != fingerprint: self.send_json(409,{'error':'operation ID reused with different request'}); return
                    self.send_json(200,json.loads(prior['result'])); return
                existing = db.execute('SELECT * FROM annotations WHERE id=?',(data['id'],)).fetchone()
                if action == 'create':
                    if existing: self.send_json(409,{'error':'annotation already exists'}); return
                    db.execute('INSERT INTO annotations VALUES (?,?,?,?,1,0)',(data['id'],document,data['page'],data['text']))
                else:
                    if not existing or existing['document'] != document or existing['deleted']: self.send_json(404,{'error':'annotation not found'}); return
                    if action == 'edit': db.execute('UPDATE annotations SET page=?,text=?,version=version+1 WHERE id=?',(data['page'],data['text'],data['id']))
                    else: db.execute('UPDATE annotations SET deleted=1,version=version+1 WHERE id=?',(data['id'],))
                row = dict(db.execute('SELECT * FROM annotations WHERE id=?',(data['id'],)).fetchone())
                event = {'action':action,'annotation':row,'operationId':data['operationId'],'staleOverwrite':bool(action == 'edit' and existing['version'] != data['version'])}
                cur = db.execute('INSERT INTO events(document,payload) VALUES (?,?)',(document,json.dumps(event,ensure_ascii=False)))
                result = {'event':event,'cursor':cur.lastrowid}
                db.execute('INSERT INTO operations VALUES (?,?,?,?)',(data['operationId'],user,fingerprint,json.dumps(result,ensure_ascii=False)))
            with condition: condition.notify_all()
            self.send_json(200,result)
        except sqlite3.Error: self.send_json(500,{'error':'database error'})

if __name__ == '__main__':
    init(); print(f'B04 PoC: http://127.0.0.1:{PORT}', flush=True)
    ThreadingHTTPServer(('127.0.0.1', PORT), Handler).serve_forever()
