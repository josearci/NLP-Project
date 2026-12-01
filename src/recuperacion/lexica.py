"""Recuperación de páginas y selección de oraciones para el piloto inglés."""
import collections
import hashlib
import html
import json
import math
import re
import sqlite3
from pathlib import Path

SNAPSHOT = "enwiki-2026-10-01"
SEGMENTADOR = "prosa-en-v1"
STOP = frozenset("a an the and or is was were are of in as at on to it by for from with his her their has had have he she been its that which who".split())


def tokens(texto):
    """Devuelve palabras inglesas normalizadas para calcular similitud léxica."""
    return [t for t in re.findall(r"[a-z0-9]+", texto.casefold()) if t not in STOP]


def oraciones(wikitext):
    """Extrae oraciones de prosa en orden, con IDs estables por versión del algoritmo.

    Args:
        wikitext: Texto íntegro de una revisión.
    Returns:
        Lista de oraciones. El índice desde cero es el sentence_id.
    """
    texto = re.sub(r"<!--.*?-->|<ref\b[^>]*?/>|<ref\b[^>]*>.*?</ref\s*>", "", wikitext, flags=re.I|re.S)
    # Retirar plantillas desde las internas hacia las externas.
    for _ in range(30):
        texto, cambios = re.subn(r"\{\{[^{}]*\}\}", "", texto)
        if not cambios:
            break
    texto = re.sub(r"\[\[(File|Image|Category):[^\n]*", "", texto, flags=re.I)
    texto = re.sub(r"\[\[(?:[^\[\]|]*\|)?([^\[\]]+)\]\]", r"\1", texto)
    resultado = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if re.match(r"^=+\s*(References|External links|Bibliography|Further reading|See also)\s*=+", linea, re.I):
            break
        if not linea or linea.startswith(("{","}","|","=","*","#",":",";","<","!","[")):
            continue
        linea = html.unescape(re.sub(r"<[^>]+>|'{2,5}", "", linea))
        for frase in re.split(r'(?<=[.!?])\s+(?=[A-Z"“])', linea):
            frase = " ".join(frase.split())
            if len(frase) >= 18 and re.search(r"[.!?][”'\"]?$", frase) and len(frase)<=1600:
                resultado.append(frase)
    return resultado


def paginas(db, claim, k, variante):
    """Recupera R2 BM25 o R3 con títulos y redirecciones presentes en el índice.

    Args:
        db: Conexión a la base FTS5 con sqlite3.Row.
        claim: Afirmación inglesa.
        k: Máximo de páginas.
        variante: R2 o R3.
    Returns:
        Lista ordenada de filas con identificadores, título y wikitext.
    """
    if variante not in {"R2","R3"} or k < 1:
        raise ValueError("Variante o k inválidos")
    terminos = sorted(set(tokens(claim)))
    candidatos = {}
    if variante == "R3":
        palabras = re.findall(r"[\w'-]+", claim)
        for largo in range(min(8,len(palabras)),0,-1):
            for inicio in range(len(palabras)-largo+1):
                titulo = " ".join(palabras[inicio:inicio+largo])
                if not tokens(titulo):
                    continue
                fila = db.execute("SELECT * FROM paginas WHERE titulo=? COLLATE NOCASE ORDER BY page_id LIMIT 1",(titulo,)).fetchone()
                if fila:
                    enlace = re.match(r"\s*#redirect\s*\[\[([^#|\]]+)",fila["texto"],re.I)
                    if enlace:
                        fila = db.execute("SELECT * FROM paginas WHERE titulo=? COLLATE NOCASE ORDER BY page_id LIMIT 1",(enlace[1],)).fetchone()
                    if fila:
                        candidatos[fila["page_id"]]=fila
    if terminos:
        consulta = " OR ".join('"'+t+'"' for t in terminos)
        sql = """SELECT p.* FROM paginas_fts JOIN paginas p ON p.page_id=paginas_fts.rowid
                 WHERE paginas_fts MATCH ? ORDER BY bm25(paginas_fts), p.page_id LIMIT ?"""
        for fila in db.execute(sql,(consulta,k)):
            candidatos.setdefault(fila["page_id"],fila)
    return list(candidatos.values())[:k]


def seleccionar(claim, filas, limite=100):
    """Ordena oraciones por coseno TF-IDF local y devuelve hasta limite candidatas.

    Args:
        claim: Afirmación.
        filas: Páginas candidatas del mismo snapshot.
        limite: Tamaño del conjunto compartido con el reranker.
    Returns:
        Lista de registros con clave, título, texto y score lexical.
    """
    consulta = collections.Counter(tokens(claim))
    documentos = []
    df = collections.Counter()
    for fila in filas:
        for i,texto in enumerate(oraciones(fila["texto"])):
            conteos=collections.Counter(tokens(fila["titulo"]+" "+texto))
            df.update(conteos.keys())
            documentos.append((fila["page_id"],fila["revision_id"],i,fila["titulo"],texto,conteos))
    n=len(documentos)
    idf={t:1+math.log((n+1)/(1+df[t])) for t in df.keys()|consulta.keys()}
    def vector(conteos):
        """Devuelve pesos TF-IDF y su norma euclidiana."""
        pesos={t:(1+math.log(f))*idf[t] for t,f in conteos.items()}
        return pesos, math.sqrt(sum(v*v for v in pesos.values()))
    q,nq=vector(consulta)
    salida=[]
    for page,rev,i,titulo,texto,conteos in documentos:
        y,ny=vector(conteos)
        score=sum(w*y.get(t,0) for t,w in q.items())/(nq*ny) if nq and ny else 0
        salida.append(dict(sentence_key=[SNAPSHOT,page,rev,i],title=titulo,text=texto,score=score))
    salida.sort(key=lambda s:(-s["score"],s["sentence_key"]))
    return salida[:limite]


def conectar(ruta):
    """Abre el índice indicado en modo de solo lectura y devuelve su conexión."""
    db=sqlite3.connect(Path(ruta).resolve().as_uri()+"?mode=ro",uri=True)
    db.row_factory=sqlite3.Row
    return db
