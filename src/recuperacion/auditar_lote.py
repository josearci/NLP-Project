"""Verifica las claves y textos de un lote de recuperación contra el catálogo."""
from pathlib import Path
import csv
import gzip
import hashlib
import json


def auditar(raiz, reserva, variantes):
    """Audita los 300 IDs y todas las oraciones de los archivos especificados."""
    destino=raiz/'artifacts/candidatos'
    with reserva.open() as origen:
        ids=[int(c['claim_id']) for c in csv.DictReader(origen)]
    firma=hashlib.sha256(reserva.read_bytes()).hexdigest()
    pendientes={}
    resultados={}
    for variante in variantes:
        f=destino/f'principal300_{variante}.jsonl'
        filas=list(map(json.loads,f.read_text().splitlines()))
        assert [r['claim_id'] for r in filas]==ids
        assert all(r['claims_sha256']==firma for r in filas)
        for r in filas:
            assert 0<len(r['predicted_evidence'])<=5
            assert r['predicted_evidence']==[c['sentence_key'] for c in r['candidates'][:5]]
            for c in r['candidates']:
                snap,page,rev,i=c['sentence_key']
                assert snap=='enwiki-2026-10-01'
                pendientes.setdefault(page,set()).add((rev,i,c['text']))
        resultados[variante]=dict(archivo=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),n=len(filas),
            n_predicciones_top5=sum(len(r['predicted_evidence']) for r in filas))
    n=sum(map(len,pendientes.values()))
    with gzip.open(raiz/'artifacts/caracterizacion/catalogo_prosa_v1.jsonl.gz','rt') as f:
        for linea in f:
            page,rev,title,oraciones=json.loads(linea)
            for revision,i,texto in pendientes.pop(page,()):
                assert rev==revision and texto==oraciones[i]
    assert not pendientes
    return dict(claims_sha256=firma,oraciones_distintas_comprobadas=n,variantes=resultados)


if __name__=='__main__':
    root=Path(__file__).resolve().parents[2]
    r=auditar(root,root/'data/anotaciones/principal/claims_300.csv',('R1_limpio','R2','R3'))
    (root/'artifacts/candidatos/auditoria_principal300.json').write_text(json.dumps(r,indent=2)+'\n')
    print(r['oraciones_distintas_comprobadas'])
