from http.server import BaseHTTPRequestHandler, HTTPServer
from html import escape
from urllib.parse import parse_qs, urlsplit, quote, unquote
from datetime import datetime, timezone
from pathlib import Path
import json
import time
import uuid
import motor_web as motor

ROOT = Path(__file__).resolve().parent
ORIGIN = 'http://127.0.0.1:8090'
PDFS = {p.name:p for p in (ROOT/'corpus').glob('*.pdf')}
FORM = '''<h1>Consulta documental</h1><p>Gemma 3 12B Instruct · Recuperación híbrida</p>
<form method="post" action="/consulta"><label for="q">Pregunta sobre los procedimientos</label>
<textarea id="q" name="q" rows="3" maxlength="2000" required></textarea><button>Consultar</button></form>'''

class Consulta(BaseHTTPRequestHandler):
    def enviar(self, code, payload, mime):
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def pagina(self, content, code=200):
        html = '''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Consulta documental</title><style>body{max-width:48rem;margin:2rem auto;padding:0 1rem;font:17px/1.5 system-ui;color:#19354b}
        textarea{display:block;width:100%;font:inherit}button{margin:.7rem 0;padding:.5rem 1rem}article{white-space:pre-wrap}
        a{color:#175381}</style><main>''' + FORM +content+'</main></html>'
        self.enviar(code,html.encode(), 'text/html; charset=utf-8')

    def do_GET(self):
        path=unquote(urlsplit(self.path).path)
        if path=='/':
            return self.pagina('')
        if path.startswith('/corpus/') and path[8:] in PDFS:
            return self.enviar(200,PDFS[path[8:]].read_bytes(),'application/pdf')
        self.send_error(404)

    def do_POST(self):
        if self.path!='/consulta':
            return self.send_error(404)
        if self.headers.get('Host')!='127.0.0.1:8090' or self.headers.get('Origin',ORIGIN)!=ORIGIN:
            return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=25000:
                return self.send_error(400)
            q=parse_qs(self.rfile.read(size).decode())['q'][0].strip()
            if not 0<len(q)<=2000:
                return self.send_error(400)
        except (KeyError,ValueError):
            return self.send_error(400)
        row=dict(id=uuid.uuid4().hex,utc=datetime.now(timezone.utc).isoformat(),
                 caso='CUS01',modelo='gemma',config='B',temperatura=0,pregunta=q,recuperacion=[],llamadas=[])
        start=time.perf_counter()
        try:
            row['respuesta']=motor.execute(q,'B',row)
            row['estado']='ok'
        except Exception as exc:
            row.update(estado='error',error=str(exc))
        row['segundos']=round(time.perf_counter()-start,3)
        dest=ROOT/'resultados_web'
        dest.mkdir(exist_ok=True)
        with (dest/'cus01.jsonl').open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(row,ensure_ascii=False)+'\n')
        if row['estado']=='error':
            return self.pagina('<h2>Error de ejecución</h2><p>'+escape(row['error'])+'</p>',502)
        links=[]
        for hit in row['recuperacion'][-1]['pasajes']:
            name,page=hit['documento'],int(hit['pagina'])
            if name in PDFS:
                link=f'<li><a target="_blank" rel="noopener" href="/corpus/{quote(name)}#page={page}">{escape(name)}, página {page}</a></li>'
                if link not in links: links.append(link)
        self.pagina('<h2>'+escape(q)+'</h2><article>'+escape(row['respuesta'])+'</article><h3>Páginas recuperadas</h3><ul>'+
                    ''.join(links)+'</ul><p>Traza '+row['id']+' · '+str(row['segundos'])+' s</p>')

if __name__=='__main__':
    motor.preparar()
    print('Abrir '+ORIGIN+' en el navegador. Para salir, Ctrl+C.',flush=True)
    HTTPServer(('127.0.0.1',8090),Consulta).serve_forever()
