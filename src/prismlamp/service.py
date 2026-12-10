"""The two desk surfaces open the same local ledger."""
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.parse import unquote, urlsplit

from .store import RequestError, ledger
from .workbench import index, submit, view


def handle(db, method, path, body=None):
    resource = urlsplit(path).path
    if method == 'GET' and resource == '/healthz':
        db.execute('SELECT 1').fetchone()
        return {'ready': True}
    if method == 'GET' and resource in ('/','/forms'):
        return index()
    parts = [unquote(p) for p in resource.strip('/').split('/')]
    if len(parts) >= 2 and parts[0] == 'exhibit':
        if method == 'GET':
            return view(db,parts[1],parts[2:])
        if method == 'POST' and len(parts) == 2:
            return submit(db,parts[1],body)
    raise RequestError('unknown exhibit endpoint',404)


class Request(BaseHTTPRequestHandler):
    def __init__(self,*args,path,**kwargs):
        self.path_db = path
        super().__init__(*args,**kwargs)

    def read_form(self):
        if self.headers.get_content_type() != 'application/json':
            raise RequestError('use application/json')
        length = int(self.headers.get('Content-Length','0'))
        if not 1 <= length <= 100_000:
            raise RequestError('invalid form length')
        return json.loads(self.rfile.read(length))

    def respond(self):
        try:
            form = self.read_form() if self.command == 'POST' else None
            with ledger(self.path_db) as db:
                result = handle(db,self.command,self.path,form)
        except ValueError as error:
            status = getattr(error,'http',400)
            result = {'error': str(error)}
        else:
            status = 200
        encoded = json.dumps(result,ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    do_GET = respond
    do_POST = respond


def serve(path,host,port):
    with ThreadingHTTPServer((host,port),partial(Request,path=path)) as server:
        server.serve_forever()
