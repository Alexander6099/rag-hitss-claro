"""Evaluación local. Python 3.9+ sin paquetes externos."""
import argparse, array, base64, collections, hashlib, json, math, os, random, re, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
API = 'http://127.0.0.1:8089/v1/'
def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def tokens(text):
    return re.findall(r'[^\W_]+', text.casefold())
def unit(v):
    length = math.sqrt(sum(x*x for x in v)) or 1
    return [x/length for x in v]
def dot(a,b):
    return sum(x*y for x,y in zip(a,b))
def vector(text):
    v = [0.] * dim
    for word,n in collections.Counter(tokens(text)).items():
        if word in vocab:
            i,w = vocab[word]
            for j,x in enumerate(projection[i*dim:(i+1)*dim]):
                v[j] += (1+math.log(n))*w*x
    return unit(v)
def retrieve(q, hybrid):
    v = vector(q)
    dense = [dot(v,d) for d in vectors]
    order = sorted(range(len(docs)),key=lambda i:-dense[i])
    if hybrid:
        scores = [0.] * len(docs)
        for word in set(tokens(q)):
            matches = postings.get(word,[])
            idf = math.log(1+(len(docs)-len(matches)+.5)/(len(matches)+.5))
            for i,n in matches:
                scores[i] += idf*n*2.2/(n+1.2*(.25+.75*lengths[i]/avg))
        lex = sorted((i for i,x in enumerate(scores) if x>0),key=lambda i:-scores[i])
        fusion = collections.Counter()
        for ranking in (order[:20],lex[:20]):
            for k,i in enumerate(ranking,1):
                fusion[i] += 1/(60+k)
        order = sorted(fusion,key=lambda i:-fusion[i])
    return [dict(docs[i],coseno=round(dense[i],5)) for i in order[:5]]
def api(endpoint, body=None):
    data = json.dumps(body).encode() if body else None
    with urlopen(Request(API+endpoint,data=data,headers={'Content-Type':'application/json'}),timeout=900) as r:
        return json.load(r)
def chat(system,user,log):
    r = api('chat/completions',dict(model=args.modelo,temperature=0,max_tokens=768,
        messages=[dict(role='system',content=system),dict(role='user',content=user)]))
    choice = r['choices'][0]
    answer = choice['message']['content'] or ''
    log.append(dict(instruccion=system,entrada=user,salida=answer,fin=choice['finish_reason'],uso=r.get('usage')))
    if choice['finish_reason']!='stop' or not answer.strip():
        raise ValueError('Salida vacía o truncada')
    return answer.strip()
PROMPT = 'Responde en español solo con los pasajes. Cita documento y página para cada afirmación. Si la respuesta no está sustentada, responde exactamente EVIDENCIA INSUFICIENTE.'
def execute(q,variant,row):
    search=q
    for step in range(3 if variant=='C' else 1):
        if variant=='C':
            routes={'normativa':'Procedimiento de Trabajo y medidas preventivas','avería':'Identificación de la falla reportada y diagnóstico remoto inicial','escalamiento':'Asignación de personal en campo y derivación de la incidencia','fuera':'Tarifas comerciales y catálogo de productos de otros operadores'}
            route=max(routes,key=lambda name:dot(vector(search),vector(routes[name])))
            row.setdefault('rutas',[]).append(route)
            if route=='fuera': return 'EVIDENCIA INSUFICIENTE'
            search=chat('Ruta '+route+'. Reformula la consulta para buscar en procedimientos técnicos. Conserva cifras, siglas y negaciones. Devuelve solo la consulta.',search,row['llamadas'])
            markers=re.findall(r'\b[A-ZÁÉÍÓÚ]{2,}\b|\d+(?:[.,]\d+)?|\b(?:no|sin|antes|después)\b',q)
            if any(x not in search for x in markers):
                search=q
        hits=retrieve(search,variant=='B')
        row['recuperacion'].append(dict(consulta=search,pasajes=hits))
        ctx='\n\n'.join(f"{x['documento']}, página {x['pagina']}\n{x['texto']}" for x in hits)
        answer=chat(PROMPT,ctx+'\n\nPregunta: '+q,row['llamadas'])
        if variant!='C' or answer.strip().upper().startswith('EVIDENCIA INSUFICIENTE'):
            return answer
        check=chat('Comprueba si todas las afirmaciones y citas de la respuesta se apoyan en los pasajes. Devuelve solo SI si se cumplen; de lo contrario, devuelve una consulta breve para recuperar la evidencia que falta.',ctx+'\nPregunta: '+q+'\nRespuesta: '+answer,row['llamadas'])
        if check.strip().upper().rstrip('.') in ('SÍ','SI'):
            return answer
        search=q+' '+check
    return 'EVIDENCIA INSUFICIENTE'
def preparar():
    global args,docs,vectors,vocab,dim,projection,postings,lengths,avg
    args=argparse.Namespace(modelo='gemma')
    manifest=read(ROOT/'manifiesto.json')
    for name,h in manifest['archivos'].items():
        if digest(ROOT/name)!=h: sys.exit('Archivo modificado: '+name)
    index=read(ROOT/'indice.json')
    docs,vectors,vocab,dim=(index[k] for k in ('pasajes','vectores','vocab','dim'))
    projection=array.array('f'); projection.frombytes(base64.b64decode(index['proyeccion']))
    if sys.byteorder!='little': projection.byteswap()
    postings=collections.defaultdict(list); lengths=[]
    for i,d in enumerate(docs):
        words=tokens(d['texto']);lengths.append(len(words))
        for w,n in collections.Counter(words).items(): postings[w].append((i,n))
    avg=sum(lengths)/len(lengths)
    if args.modelo not in [x['id'] for x in api('models')['data']]:
        sys.exit('El alias solicitado no coincide con el servidor activo.')
