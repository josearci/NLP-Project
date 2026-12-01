"""Comprueba las salidas BGE contra los mismos candidatos y textos de entrada."""
import hashlib
import json
import math
from pathlib import Path


def comprobar(lexical, neuronal):
    """Verifica correspondencia de IDs, textos, scores y cortes top cinco.

    Args:
        lexical: Archivo de ranking por similitud léxica.
        neuronal: Archivo BGE producido a partir del mismo pool.
    Returns:
        Medidas descriptivas de cambios de orden, conteos y hashes.
    Raises:
        AssertionError: Si las puntuaciones o candidatos son inconsistentes.
    """
    entradas=list(map(json.loads,lexical.read_text().splitlines()))
    salidas=list(map(json.loads,neuronal.read_text().splitlines()))
    assert [r['claim_id'] for r in entradas]==[r['claim_id'] for r in salidas]
    cambios=0
    indice=0
    coincidencias=0
    for x,y in zip(entradas,salidas):
        assert x['corpus_manifest_sha256']==y['corpus_manifest_sha256']
        assert x['claims_sha256']==y['claims_sha256']
        antes={tuple(c['sentence_key']):(c['text'],c['title']) for c in x['candidates']}
        despues={tuple(c['sentence_key']):(c['text'],c['title']) for c in y['candidates']}
        assert antes==despues
        logits=[c['score'] for c in y['candidates']]
        assert all(math.isfinite(v) for v in logits) and logits==sorted(logits,reverse=True)
        assert y['predicted_evidence']==[c['sentence_key'] for c in y['candidates'][:5]]
        cambios+=x['predicted_evidence']!=y['predicted_evidence']
        indice+=len(y['predicted_evidence'])
        coincidencias+=len(set(map(tuple,x['predicted_evidence'])) & set(map(tuple,y['predicted_evidence'])))
    return dict(filas=len(entradas),n_cambio_orden_o_seleccion=cambios,n_top5=indice,
        n_oraciones_comunes_en_top5=coincidencias,sha256=hashlib.sha256(neuronal.read_bytes()).hexdigest())


if __name__=='__main__':
    carpeta=Path(__file__).resolve().parents[2]/'artifacts/candidatos'
    res={v:comprobar(carpeta/f'principal300_{v}.jsonl',carpeta/f'bge_principal300_{v}.jsonl') for v in ('R2','R3')}
    (carpeta/'auditoria_bge_principal300.json').write_text(json.dumps(res,indent=2)+'\n')
    print(json.dumps(res,indent=2))
