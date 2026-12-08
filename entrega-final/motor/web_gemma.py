from http.server import BaseHTTPRequestHandler, HTTPServer
from html import escape
from urllib.parse import parse_qs, urlsplit, quote, unquote
from datetime import datetime, timezone
from pathlib import Path
from email.parser import BytesParser
from email.policy import default
import ingesta
import json
import re
import time
import uuid
import motor_web as motor

ROOT = Path(__file__).resolve().parent
ORIGIN = 'http://127.0.0.1:8090'
PDFS = {p.name:p for p in (ROOT/'corpus').glob('*.pdf')}
TEMPLATE = (ROOT/'consulta.html').read_text(encoding='utf-8')

def resultado(row):
    answer = row['respuesta']
    sources = {}
    for hit in row['recuperacion'][-1]['pasajes']:
        name, page = hit['documento'], int(hit['pagina'])
        if name in PDFS:
            sources[(name, page)] = f'/corpus/{quote(name)}#page={page}'
    cited, others = [], []
    for (name, page), href in sources.items():
        pattern = re.escape(Path(name).stem) + r'(?:\.pdf)?[\s,;:()\-]*(?:página|pág\.?|p\.)\s*' + str(page) + r'\b'
        if re.search(pattern, answer, re.I):
            cited.append(f'<p><a class="primary" target="_blank" rel="noopener" href="{href}">Abrir fuente citada · pág. {page}</a> {escape(name)}</p>')
        else:
            others.append(f'<li><a target="_blank" rel="noopener" href="{href}">{escape(name)}, página {page}</a></li>')
    details = '<details><summary>Otras páginas recuperadas</summary><ul>'+''.join(others)+'</ul></details>' if others else ''
    return ('<section class="card result" id="respuesta"><h2>Respuesta documental</h2><article>'+escape(answer)+'</article>'+
            ''.join(cited)+details+f'<p class="meta">{row["segundos"]} s · Traza {escape(row["id"])}</p></section>')

class Consulta(BaseHTTPRequestHandler):
    def enviar(self, code, payload, mime):
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def pagina(self, content, code=200, question=''):
        docs = ''.join(f'<p><a href="/corpus/{quote(n)}" target="_blank" rel="noopener">{escape(Path(n).stem.replace("_"," "))}</a></p>' for n in sorted(PDFS))
        values = {'DOCUMENTS':docs,'QUESTION':escape(question),'CONTENT':content}
        html = re.sub('DOCUMENTS|QUESTION|CONTENT', lambda match: values[match.group()], TEMPLATE)
        self.enviar(code,html.encode(), 'text/html; charset=utf-8')

    def do_GET(self):
        path=unquote(urlsplit(self.path).path)
        if path=='/':
            return self.pagina('')
        if path.startswith('/corpus/') and path[8:] in PDFS:
            return self.enviar(200,PDFS[path[8:]].read_bytes(),'application/pdf')
        self.send_error(404)

    def cargar_pdf(self):
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 21*1024*1024:
                return self.pagina('<p role="alert">Selecciona un PDF de hasta 20 MiB.</p>',413)
            tipo = self.headers.get('Content-Type','')
            if not tipo.startswith('multipart/form-data;'):
                return self.send_error(415)
            mensaje = BytesParser(policy=default).parsebytes(
                ('Content-Type: '+tipo+'\r\n\r\n').encode()+self.rfile.read(size))
            archivos = [p for p in mensaje.iter_parts() if p.get_param('name',header='content-disposition')=='pdf']
            if len(archivos)!=1 or not archivos[0].get_filename():
                raise ValueError("Selecciona un documento.")
            archivo = archivos[0]
            payload = archivo.get_payload(decode=True)
            if len(payload)>20*1024*1024:
                return self.pagina('<p role="alert">El PDF supera 20 MiB.</p>',413)
            nombre = archivo.get_filename()
            paginas, partes = ingesta.incorporar(ROOT/'documentos_locales',PDFS,nombre,payload)
        except ValueError as exc:
            return self.pagina('<div class="card" role="alert">'+escape(str(exc))+'</div>',400)
        self.pagina(f'<section class="card" role="status"><h2>Documento agregado</h2><p>{escape(nombre)} · {paginas} páginas · {partes} fragmentos. Ya puedes consultarlo.</p></section>')

    def do_POST(self):
        if self.path not in ('/consulta','/documentos'):
            return self.send_error(404)
        if self.headers.get('Host')!='127.0.0.1:8090' or self.headers.get('Origin',ORIGIN)!=ORIGIN:
            return self.send_error(403)
        if self.path=='/documentos':
            return self.cargar_pdf()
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
        self.pagina(resultado(row), question=q)

if __name__=='__main__':
    motor.preparar()
    ingesta.restaurar(ROOT/"documentos_locales", PDFS)
    print('Abrir '+ORIGIN+' en el navegador. Para salir, Ctrl+C.',flush=True)
    HTTPServer(('127.0.0.1',8090),Consulta).serve_forever()
