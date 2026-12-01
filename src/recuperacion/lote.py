"""Produce evidencia sin etiquetas para una lista congelada de afirmaciones."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy import sparse
from lexica import conectar, paginas, seleccionar, SNAPSHOT, SEGMENTADOR
from tfidf import frecuencias

REDIRECT = "lower(substr(ltrim(texto),1,9))='#redirect'"


def r1_sin_redirect(claim,mat,idf,ids,mascara,k):
    """Ordena con coseno R1 y excluye redirecciones de los candidatos finales."""
    vec=np.zeros(len(idf),dtype=np.float32)
    for j,f in frecuencias(claim).items():
        vec[j]=(1+np.log10(f))*idf[j]
    norma=np.linalg.norm(vec)
    if not norma:
        return []
    scores=mat @ (vec/norma)
    ii=np.flatnonzero((scores>0)&mascara)
    orden=np.lexsort((ids[ii],-scores[ii]))
    return ids[ii[orden[:k]]].tolist()


def ejecutar(raiz,archivo,etiqueta,variantes):
    """Guarda candidatos por claim para todos los sistemas sobre el mismo índice."""
    carpeta=raiz/"artifacts/candidatos"
    db=conectar(raiz/"data/indice_piloto/indice.sqlite")
    huella=hashlib.sha256((raiz/"data/indice_piloto/manifiesto.json").read_bytes()).hexdigest()
    reservados=hashlib.sha256(archivo.read_bytes()).hexdigest()
    indice=carpeta/("indice_r1_"+huella[:12])
    ids=np.load(indice/"paginas.npy")
    df=np.load(indice/"idf.npy")
    mat=sparse.load_npz(indice/"matriz.npz")
    redirs={r[0] for r in db.execute("SELECT page_id FROM paginas WHERE "+REDIRECT)}
    mask=np.array([i not in redirs for i in ids])
    with archivo.open() as source:
        claims=list(csv.DictReader(source))
    assert len(claims)==len({c['claim_id'] for c in claims})
    medidas={}
    for variante in variantes:
        ini=time.monotonic()
        n_vacios=0
        conteo=0
        ruta=carpeta/f"{etiqueta}_{variante}.jsonl"
        with ruta.with_suffix(".tmp").open("w") as out:
            for c in claims:
                if variante=="R1_limpio":
                    pre=r1_sin_redirect(c["claim"],mat,df,ids,mask,50)
                    filas=[db.execute("select * from paginas where page_id=?",(i,)).fetchone() for i in pre[:20]]
                else:
                    ranking=paginas(db,c["claim"],50,variante)
                    pre=[r["page_id"] for r in ranking]
                    filas=ranking[:20]
                sent=seleccionar(c["claim"],filas)
                conteo+=len(sent)
                n_vacios+=int(not sent)
                rec=dict(claim_id=int(c["claim_id"]),split=c["split"],snapshot_id=SNAPSHOT,run_id=f"{etiqueta}-{variante}-{SEGMENTADOR}",
                    segmentador=SEGMENTADOR,corpus_manifest_sha256=huella,claims_sha256=reservados,page_ids=pre[:20],page_ids_top50=pre,
                    candidates=sent,predicted_evidence=[r["sentence_key"] for r in sent[:5]])
                assert len(set(map(tuple,rec["predicted_evidence"])))==len(rec["predicted_evidence"])
                out.write(json.dumps(rec,ensure_ascii=False)+"\n")
        ruta.with_suffix(".tmp").replace(ruta)
        medidas[variante]=dict(n=len(claims),claims_sin_oraciones=n_vacios,candidatos=conteo,segundos=time.monotonic()-ini)
        print(variante, medidas[variante],flush=True)
    db.close()
    return dict(reserva=reservados,corpus=huella,splits=dict(Counter(c["split"] for c in claims)),variantes=medidas)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("claims",type=Path);parser.add_argument("etiqueta")
    parser.add_argument("variantes",nargs="+",choices=["R1_limpio","R2","R3"])
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]
    summary=ejecutar(root,args.claims,args.etiqueta,args.variantes)
    (root/f"artifacts/candidatos/mediciones_{args.etiqueta}.json").write_text(json.dumps(summary,indent=2)+"\n")
