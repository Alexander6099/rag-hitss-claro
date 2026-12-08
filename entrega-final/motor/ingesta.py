"""Incorporación persistente de PDF al corpus interactivo local."""
import hashlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unicodedata

import motor_web as motor


def extraer(payload, nombre):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError("Instala el lector con py -3 -m pip install pypdf==6.21.4 y vuelve a intentar.") from exc
    if not payload.startswith(b'%PDF-'):
        raise ValueError("Selecciona un archivo PDF válido.")
    try:
        reader = PdfReader(io.BytesIO(payload))
        if reader.is_encrypted:
            raise ValueError("Selecciona un PDF sin contraseña.")
        partes = []
        for numero, pagina in enumerate(reader.pages, 1):
            palabras = (pagina.extract_text() or '').split()
            for inicio in range(0, len(palabras), 150):
                texto = ' '.join(palabras[inicio:inicio+180])
                partes.append(dict(documento=nombre, pagina=numero, texto=texto))
                if inicio+180 >= len(palabras):
                    break
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("No se pudo leer el PDF.") from exc
    if not partes:
        raise ValueError("El PDF no tiene texto extraíble. Aplica OCR y vuelve a cargarlo.")
    return partes, len(reader.pages)


def activar(partes):
    for parte in partes:
        idx = len(motor.docs)
        palabras = motor.tokens(parte['texto'])
        motor.vectors.append(motor.vector(parte['texto']))
        motor.docs.append(parte)
        motor.lengths.append(len(palabras))
        for palabra, n in motor.collections.Counter(palabras).items():
            motor.postings[palabra].append((idx, n))
    motor.avg = sum(motor.lengths)/len(motor.lengths)


def restaurar(carpeta, pdfs):
    for archivo in sorted(carpeta.glob('[0-9a-f]'*64+'/pasajes.json')):
        datos = json.loads(archivo.read_text('utf-8'))
        activar(datos['partes'])
        pdfs[datos['nombre']] = archivo.parent/'documento.pdf'


def incorporar(carpeta, pdfs, nombre, payload):
    nombre = unicodedata.normalize('NFC', nombre).strip()
    if (not nombre.lower().endswith('.pdf') or len(nombre)>160 or
            any(ord(c)<32 or c in '/\\:*?"<>|' for c in nombre)):
        raise ValueError("Elige un PDF con un nombre de archivo válido.")
    if nombre.casefold() in {n.casefold() for n in pdfs}:
        raise ValueError("Ya hay un documento con ese nombre.")
    destino = carpeta/hashlib.sha256(payload).hexdigest()
    if destino.exists() or any(hashlib.sha256(p.read_bytes()).hexdigest()==destino.name for p in pdfs.values()):
        raise ValueError("El contenido de este PDF ya está incorporado.")
    partes, paginas = extraer(payload, nombre)
    carpeta.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix='.carga-',dir=carpeta))
    try:
        (tmp/'documento.pdf').write_bytes(payload)
        (tmp/'pasajes.json').write_text(json.dumps(dict(nombre=nombre, partes=partes),ensure_ascii=False),'utf-8')
        tmp.rename(destino)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)
    activar(partes)
    pdfs[nombre] = destino/'documento.pdf'
    return paginas, len(partes)
