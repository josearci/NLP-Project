"""Reproduce el control temporal con títulos y oraciones de FEVER 2017."""
import csv
import json
import sys
from pathlib import Path

import joblib
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from con_evidencia import ETIQUETAS, rasgos
from deberta import predecir
from pares import claves_titulo, paginas_para_pares, recuperar, sha

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src/evaluacion'))
from scorer import strict_score
from sklearn.metrics import classification_report


def ejecutar():
    salida = ROOT / 'artifacts/resultados/control_2017'
    salida.mkdir(parents=True, exist_ok=True)
    archivo = ROOT / 'data/raw/fever/wiki-pages.zip'
    desarrollo = ROOT / 'data/raw/fever/shared_task_dev.jsonl'
    with (ROOT / 'data/anotaciones/principal/claims_300.csv').open() as f:
        claims = list(csv.DictReader(f))
    with desarrollo.open() as f:
        dev = {r['id']: r for r in map(json.loads, f)}
    claves = {s for r in claims for s in claves_titulo(r['claim'])}
    textos, indice = paginas_para_pares(archivo, claves, set())
    gold, datos = [], []
    for r in claims:
        i = int(r['claim_id'])
        assert dev[i]['claim'] == r['claim']
        refs = recuperar(r['claim'], indice, textos)
        grupos = [[['fever-2017', e[2], None, e[3]] for e in g] for g in dev[i]['evidence']]
        if dev[i]['label'] == 'NOT ENOUGH INFO':
            grupos = []
        gold.append(dict(claim_id=i, snapshot_id='fever-2017', status='resolved',
                         label=dev[i]['label'], evidence_groups=grupos, split=r['split']))
        datos.append(dict(claim_id=i, split=r['split'], claim=r['claim'],
                          contexto=[(t,n,textos[t][n]) for t,n in refs]))
    (salida/'gold_2017.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in gold))
    peso_m2 = ROOT/'models/M2/clasificador.joblib'
    peso_m4 = ROOT/'models/M4_orden'
    vect, m2 = joblib.load(peso_m2)
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    torch.set_num_threads(3)
    m4 = AutoModelForSequenceClassification.from_pretrained(peso_m4,local_files_only=True).to(device)
    tok = AutoTokenizer.from_pretrained(peso_m4,use_fast=False,local_files_only=True)
    resultados = {}
    for nombre, p, clases in [('M2',m2.predict_proba(rasgos(vect,datos,'contexto')),m2.classes_),
                              ('M4_orden',predecir(m4,tok,datos,'contexto',device),ETIQUETAS)]:
        filas = []
        for r, probs in zip(datos,p,strict=True):
            filas.append(dict(claim_id=r['claim_id'],split=r['split'],snapshot_id='fever-2017',
                              run_id='control2017_'+nombre,predicted_label=clases[probs.argmax()],
                              probabilities=dict(zip(clases,map(float,probs))),
                              predicted_evidence=[['fever-2017',t,None,n] for t,n,_ in r['contexto']]))
        salida_pred = salida/(nombre+'.jsonl')
        salida_pred.write_text(''.join(json.dumps(r)+'\n' for r in filas))
        resultados[nombre] = {}
        for split in ('calibration','evaluation','todos'):
            pares = [(g,y) for g,y in zip(gold,filas,strict=True) if split=='todos' or g['split']==split]
            aciertos = sum(strict_score(g,y) for g,y in pares)
            reporte = classification_report([g['label'] for g,y in pares],[y['predicted_label'] for g,y in pares],
                                            labels=ETIQUETAS,output_dict=True,zero_division=0)
            resultados[nombre][split] = dict(n=len(pares),aciertos=aciertos,fever=aciertos/len(pares),reporte=reporte)
    fuentes = [archivo,desarrollo,peso_m2,peso_m4/'model.safetensors',Path(__file__)]
    res = dict(resultados=resultados,con_candidatos=sum(bool(r['contexto']) for r in datos),
               fuentes={str(p.relative_to(ROOT)):sha(p) for p in fuentes},
               artefactos={p.name:sha(p) for p in sorted(salida.glob('*.jsonl'))},dispositivo=device)
    (salida/'metricas.json').write_text(json.dumps(res,indent=2)+'\n')


if __name__ == '__main__':
    ejecutar()
