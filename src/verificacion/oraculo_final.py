"""Compara verificadores congelados con un grupo adjudicado y contexto común."""
import gzip
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import torch
from sklearn.metrics import classification_report
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from con_evidencia import ETIQUETAS, rasgos, texto
from deberta import predecir
from glove import cargar_vectores, red, representar, tokens

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src/recuperacion'))
from lexica import oraciones


def ejecutar():
    """Evalúa los verificadores usando la evidencia adjudicada como contexto.

    Para cada afirmación verificable toma el grupo de referencia más corto, completa hasta
    cinco oraciones con los candidatos de R3 y BGE, y guarda predicciones y métricas en
    artifacts/resultados/oraculo.
    """
    out=ROOT/'artifacts/resultados/oraculo'
    out.mkdir(exist_ok=True)
    gs=[r for r in map(json.loads,(ROOT/'data/gold/evaluation.jsonl').read_text().splitlines()) if r['status']=='resolved']
    raw=ROOT/'data/anotaciones/principal/revisiones_fuente.jsonl.gz'
    necesidad={(k[1],k[2]) for g in gs for grupo in g['evidence_groups'] for k in grupo}
    paginas={}
    with gzip.open(raw,'rt') as f:
        for art in map(json.loads,f):
            par=(art['page_id'],art['revision_id'])
            if par in necesidad:
                paginas[par]=(art['title'],oraciones(art['wikitext']))
    assert necesidad==set(paginas)
    pred={r['claim_id']:r for r in map(json.loads,(ROOT/'artifacts/candidatos/bge_principal300_R3.jsonl').read_text().splitlines())}
    datos=[]
    for g in gs:
        grupos=g['evidence_groups']
        grupo=min(grupos,key=lambda l:(len(l),l)) if grupos else []
        c=pred[g['claim_id']]
        pool={tuple(k['sentence_key']):(k['title'],k['text']) for k in c['candidates']}
        referencias=[]
        for s,p,r,n in grupo:
            titulo,frases=paginas[(p,r)]
            referencias.append((titulo,n,frases[n]))
        claves=[tuple(k) for k in grupo]
        for rawkey in c['predicted_evidence']:
            k=tuple(rawkey)
            if k not in claves and len(claves)<5:
                titulo,t=pool[k]
                referencias.append((titulo,k[3],t))
                claves.append(k)
        assert len(claves)<=5
        datos.append(dict(claim_id=g['claim_id'],claim=g['claim'],contexto=referencias,claves=claves,n_grupo=len(grupo)))
    p4=ROOT/'models/M4_orden'
    tok=AutoTokenizer.from_pretrained(p4,use_fast=False,local_files_only=True)
    largos=[len(tok(r['claim'],texto(r['contexto'][:r['n_grupo']]))['input_ids']) for r in datos if r['n_grupo']]
    resultados={}
    def guardar(nombre,prob,clases):
        """Guarda las predicciones de un modelo y su reporte de clasificación.

        Args:
            nombre: Nombre del modelo.
            prob: Probabilidades por clase.
            clases: Orden de las clases en prob.
        """
        predic=np.array(clases)[prob.argmax(axis=1)]
        resultados[nombre]=classification_report([g['label'] for g in gs],predic,labels=ETIQUETAS,output_dict=True,zero_division=0)
        with (out/(nombre+'.jsonl')).open('w') as f:
            for r,y,ps in zip(datos,predic,prob,strict=True):
                f.write(json.dumps(dict(claim_id=r['claim_id'],snapshot_id='enwiki-2026-10-01',
                                        run_id='oraculo_'+nombre,predicted_label=y,predicted_evidence=r['claves'],
                                        probabilities=dict(zip(clases,map(float,ps)))))+'\n')
    for name in ('M2','M2_equiparado'):
        v,m=joblib.load(ROOT/'models'/name/'clasificador.joblib')
        guardar(name,m.predict_proba(rasgos(v,datos,'contexto')),m.classes_)
    device='mps' if torch.backends.mps.is_available() else 'cpu'
    torch.set_num_threads(3)
    m4=AutoModelForSequenceClassification.from_pretrained(p4,local_files_only=True).to(device)
    guardar('M4_orden',predecir(m4,tok,datos,'contexto',device),ETIQUETAS)
    vocab={t for r in datos for t in tokens(r['claim'])+tokens(texto(r['contexto']))}
    v=cargar_vectores(ROOT/'data/raw/glove/glove.6B.zip',vocab)
    m3=red()
    m3.load_state_dict(torch.load(ROOT/'models/M3/clasificador.pt',weights_only=True)['state_dict'])
    m3.eval()
    with torch.inference_mode():
        x,_=representar(datos,'contexto',v)
        guardar('M3',m3(x).softmax(-1).numpy(),ETIQUETAS)
    (out/'metricas.json').write_text(json.dumps(dict(n=len(gs),verificables=len(largos),
          grupos_fuera_256=sum(l>256 for l in largos),maximo_tokens_grupo=max(largos),modelos=resultados),indent=2)+'\n')


if __name__=='__main__':
    ejecutar()
