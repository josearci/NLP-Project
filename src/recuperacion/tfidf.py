"""TF-IDF documental con vocabulario por hashing y normalización coseno."""
from array import array
import csv
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import time
import zlib

import numpy as np
from scipy import sparse

from lexica import conectar, seleccionar, SEGMENTADOR, SNAPSHOT

DIM = 2**20
PATRON = re.compile(r"[a-z0-9]+")


def frecuencias(texto):
    """Devuelve frecuencias de unigramas en buckets deterministas CRC32."""
    palabras=Counter(PATRON.findall(texto.lower()))
    buckets=Counter()
    for palabra,f in palabras.items():
        buckets[zlib.crc32(palabra.encode("ascii"))%DIM]+=f
    return buckets


def construir(db, carpeta):
    """Genera matriz dispersa documento-término normalizada y su vector IDF.

    Args:
        db: Conexión al corpus fijo.
        carpeta: Directorio donde guardar la matriz y sus metadatos.
    Returns:
        Matriz CSR con norma unitaria por fila, IDF e IDs de página.
    """
    indices=array("i")
    pesos=array("f")
    punteros=array("i",[0])
    ids=[]
    for pagina,titulo,texto in db.execute("SELECT page_id,titulo,texto FROM paginas ORDER BY page_id"):
        terminos=frecuencias(titulo+" "+texto)
        for j,f in sorted(terminos.items()):
            indices.append(j)
            pesos.append(1+math.log10(f))
        punteros.append(len(indices))
        ids.append(pagina)
    cols=np.asarray(indices,dtype=np.int32)
    df=np.bincount(cols,minlength=DIM)
    idf=np.log10(len(ids)/np.maximum(df,1)).astype(np.float32)
    vals=np.asarray(pesos,dtype=np.float32)
    vals*=idf[cols]
    mat=sparse.csr_matrix((vals,cols,np.asarray(punteros,dtype=np.int32)),shape=(len(ids),DIM))
    for i in range(len(ids)):
        fila=mat.data[mat.indptr[i]:mat.indptr[i+1]]
        norma=np.linalg.norm(fila)
        if norma:
            fila/=norma
    carpeta.mkdir(parents=True,exist_ok=True)
    sparse.save_npz(carpeta/"matriz.npz",mat,compressed=False)
    np.save(carpeta/"idf.npy",idf)
    np.save(carpeta/"paginas.npy",ids)
    return mat,idf,np.array(ids)


def recuperar(claim,mat,idf,ids,k):
    """Recupera k IDs con coseno positivo y desempata por ID ascendente."""
    terminos=frecuencias(claim)
    q=np.zeros(DIM,dtype=np.float32)
    for j,f in terminos.items():
        q[j]=(1+math.log10(f))*idf[j]
    norma=np.linalg.norm(q)
    if not norma:
        return []
    scores=mat @ (q/norma)
    indices=np.flatnonzero(scores>0)
    orden=np.lexsort((ids[indices],-scores[indices]))
    return ids[indices[orden[:k]]].tolist()


def ejecutar(raiz):
    """Construye el índice si hace falta y genera candidatos R1 para el piloto."""
    inicio=time.monotonic()
    carpeta=raiz/"artifacts/candidatos"
    db=conectar(raiz/"data/indice_piloto/indice.sqlite")
    corpus=hashlib.sha256((raiz/"data/indice_piloto/manifiesto.json").read_bytes()).hexdigest()
    indice=carpeta/("indice_r1_"+corpus[:12])
    reutilizado=(indice/"paginas.npy").exists()
    if reutilizado:
        mat=sparse.load_npz(indice/"matriz.npz")
        idf=np.load(indice/"idf.npy")
        ids=np.load(indice/"paginas.npy")
    else:
        mat,idf,ids=construir(db,indice)
    segundos_indice=time.monotonic()-inicio
    with (raiz/"data/piloto_anotacion/claims.csv").open() as archivo:
        claims=list(csv.DictReader(archivo))
    antes=time.monotonic()
    with (carpeta/"piloto_R1.jsonl").open("w") as out:
        for c in claims:
            candidatos=recuperar(c["claim"],mat,idf,ids,50)
            filas=[db.execute("SELECT * FROM paginas WHERE page_id=?",(p,)).fetchone() for p in candidatos[:20]]
            oracs=seleccionar(c["claim"],filas)
            r=dict(claim_id=int(c["claim_id"]),snapshot_id=SNAPSHOT,run_id=f"piloto-R1-{SEGMENTADOR}",
                   segmentador=SEGMENTADOR,corpus_manifest_sha256=corpus,page_ids=candidatos[:20],
                   page_ids_top50=candidatos,candidates=oracs,predicted_evidence=[x["sentence_key"] for x in oracs[:5]])
            out.write(json.dumps(r,ensure_ascii=False)+"\n")
    db.close()
    return dict(indice_reutilizado=reutilizado,paginas=len(ids),dimension=DIM,nnz=mat.nnz,segundos_indice=segundos_indice,
                segundos_consultas=time.monotonic()-antes,bytes_indice=sum(x.stat().st_size for x in indice.iterdir()),
                corpus_sha256=corpus)


if __name__=="__main__":
    raiz=Path(__file__).resolve().parents[2]
    medicion=ejecutar(raiz)
    (raiz/"artifacts/candidatos/costo_R1.json").write_text(json.dumps(medicion,indent=2))
