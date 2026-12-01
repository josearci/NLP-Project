"""Compara controles y verificadores en la misma validación histórica."""
import gzip
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score

from con_evidencia import ETIQUETAS, filas, guardar_predicciones, rasgos, texto


def comparar(raiz):
    """Calcula una comparación pareada y un M2 con los datos de M4.

    Args:
        raiz: Raíz que contiene los pesos y predicciones de M0–M4.
    Returns:
        Lista de registros con resultados en el subconjunto común de validación.
    """
    carpeta=raiz/'artifacts/verificacion'
    info=json.loads((carpeta/'M4/metricas.json').read_text())
    ids=set(info['ids_validacion_interna'])
    train_ids=set(info['ids_entrenamiento'])
    train=[r for r in filas(raiz,'train') if r['claim_id'] in train_ids]
    val=[r for r in filas(raiz,'validation') if r['claim_id'] in ids]
    assert len(train)==1536 and len(val)==len(ids)==1600
    vect=TfidfVectorizer(ngram_range=(1,2),min_df=2,sublinear_tf=True)
    vect.fit([r['claim'] for r in train]+[texto(r['contexto']) for r in train])
    modelo=LogisticRegression(solver='saga',max_iter=500,random_state=42)
    modelo.fit(rasgos(vect,train,'contexto'),[r['label'] for r in train])
    destino=raiz/'models/M2_equiparado';destino.mkdir(exist_ok=True)
    joblib.dump((vect,modelo),destino/'clasificador.joblib',compress=3)
    for modo in ('contexto','recuperado'):
        p=modelo.predict_proba(rasgos(vect,val,modo))
        guardar_predicciones(raiz,'M2_equiparado',val,modo,p,modelo.classes_)
    modelos=[(ruta.stem.split('.')[0],'solo_claim',ruta) for ruta in sorted((carpeta/'controles').glob('*.jsonl.gz'))]
    modelos.extend((nombre,modo,carpeta/nombre/(modo+'.jsonl.gz'))
                   for nombre in ('M2','M2_equiparado','M4') for modo in ('contexto','recuperado'))
    resumen=[]
    for nombre,modo,ruta in modelos:
        with gzip.open(ruta,'rt') as f:
            pred={r['claim_id']:r for r in map(json.loads,f) if r['claim_id'] in ids}
        assert set(pred)==ids
        y=[r['label'] for r in val]
        yh=[pred[r['claim_id']]['predicted_label'] for r in val]
        resumen.append(dict(modelo=nombre,modo=modo,n=len(y),exactitud=accuracy_score(y,yh),
                            macro_f1=f1_score(y,yh,labels=ETIQUETAS,average='macro')))
    (carpeta/'comparacion_historica.json').write_text(json.dumps(resumen,indent=2)+'\n')
    return resumen


if __name__=='__main__':
    comparar(Path(__file__).resolve().parents[2])
