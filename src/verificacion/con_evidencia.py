"""Entrena M2 con FEVER y evalúa verificadores en validación histórica."""
import gzip
import hashlib
import json
import re
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix

ETIQUETAS=['SUPPORTS','REFUTES','NOT ENOUGH INFO']
NEG=re.compile(r"\b(no|not|never|without|none|only)\b|n't\b",re.I)


def filas(raiz,split):
    """Devuelve los registros de un split del archivo comprimido de pares."""
    with gzip.open(raiz/'artifacts/verificacion/pares'/(split+'.jsonl.gz'),'rt') as f:
        return list(map(json.loads,f))


def texto(refs):
    """Concatena títulos y oraciones de las referencias ya ordenadas."""
    return ' '.join(t.replace('_',' ')+'. '+s for t,_,s in refs)


def rasgos(vect,registros,modo):
    """Construye las entradas léxicas de M2.

    Args:
        vect: TF-IDF ajustado en entrenamiento.
        registros: Afirmaciones con contextos.
        modo: contexto de referencia o recuperado.
    Returns:
        Matriz CSR con TF-IDF y rasgos de comparación.
    """
    preguntas=[r['claim'] for r in registros]
    pasajes=[texto(r[modo]) for r in registros]
    a=vect.transform(preguntas)
    b=vect.transform(pasajes)
    cos=np.asarray(a.multiply(b).sum(axis=1)).ravel()
    extras=[]
    for r,p,e,c in zip(registros,preguntas,pasajes,cos):
        palabras=set(re.findall(r'\w+',p.lower()))
        evidencia=set(re.findall(r'\w+',e.lower()))
        titulos=set(re.findall(r'\w+',' '.join(t.replace('_',' ') for t,_,_ in r[modo]).lower()))
        nums=set(re.findall(r'\d+',p))
        extras.append([c,len(palabras&evidencia)/max(len(palabras),1),
                       len(palabras&titulos)/max(len(palabras),1),
                       int(bool(NEG.search(p))),int(bool(NEG.search(e))),
                       len(nums&set(re.findall(r'\d+',e)))/max(1,len(nums))])
    return hstack([a,b,csr_matrix(extras)],format='csr')


def guardar_predicciones(raiz,nombre,datos,modo,prob,clases):
    """Escribe predicciones y devuelve métricas históricas de clasificación.

    Args:
        raiz: Carpeta del proyecto.
        nombre: Identificador del modelo.
        datos: Filas de validación.
        modo: Campo que contiene las referencias de entrada.
        prob: Matriz de probabilidades por clase.
        clases: Orden de etiquetas de la matriz.
    Returns:
        Resumen de métricas y matriz de confusión con denominador.
    """
    carpeta=raiz/'artifacts/verificacion'/nombre
    carpeta.mkdir(parents=True,exist_ok=True)
    pred=np.asarray(clases)[prob.argmax(axis=1)]
    gold=[r['label'] for r in datos]
    assert np.allclose(prob.sum(axis=1),1,atol=1e-5) and np.isfinite(prob).all()
    run=f'{nombre}-historico-val-{modo}-42'
    with gzip.open(carpeta/(modo+'.jsonl.gz'),'wt') as f:
        for r,y,ps in zip(datos,pred,prob):
            linea=dict(claim_id=r['claim_id'],snapshot_id='fever-2017',run_id=run,
                       predicted_label=y,predicted_evidence=[['fever-2017',t,None,n] for t,n,_ in r[modo]],
                       probabilities=dict(zip(clases,map(float,ps))))
            f.write(json.dumps(linea)+'\n')
    return dict(n=len(gold),metricas=classification_report(gold,pred,labels=ETIQUETAS,output_dict=True,zero_division=0),
                matriz_confusion=confusion_matrix(gold,pred,labels=ETIQUETAS).tolist(),orden=ETIQUETAS)


def entrenar_m2(raiz):
    """Ajusta M2 y devuelve sus resultados sobre el subconjunto histórico.

    Args:
        raiz: Directorio donde se crearon los pares de entrenamiento/validación.
    Returns:
        Métricas de clasificación en los dos contextos y metadatos.
    """
    t=time.perf_counter()
    train=[r for r in filas(raiz,'train') if r['utilizacion']]
    val=filas(raiz,'validation')
    vect=TfidfVectorizer(ngram_range=(1,2),min_df=2,sublinear_tf=True)
    vect.fit([r['claim'] for r in train]+[texto(r['contexto']) for r in train])
    modelo=LogisticRegression(solver='saga',max_iter=500,random_state=42)
    modelo.fit(rasgos(vect,train,'contexto'),[r['label'] for r in train])
    carpeta=raiz/'models/M2';carpeta.mkdir(parents=True,exist_ok=True)
    destino=carpeta/'clasificador.joblib'
    joblib.dump((vect,modelo),destino,compress=3)
    rec_vect,rec_modelo=joblib.load(destino)
    np.testing.assert_allclose(modelo.predict_proba(rasgos(vect,val[:8],'contexto')),
                               rec_modelo.predict_proba(rasgos(rec_vect,val[:8],'contexto')))
    resumen={modo:guardar_predicciones(raiz,'M2',val,modo,modelo.predict_proba(rasgos(vect,val,modo)),modelo.classes_)
             for modo in ('contexto','recuperado')}
    resumen.update(train=dict(Counter(r['label'] for r in train)),semilla=42,variables=len(vect.vocabulary_),
                   segundos=time.perf_counter()-t,sha256=hashlib.sha256(destino.read_bytes()).hexdigest(),
                   n_iter=modelo.n_iter_.tolist())
    (raiz/'artifacts/verificacion/M2/metricas.json').write_text(json.dumps(resumen,indent=2)+'\n')
    return resumen


if __name__=='__main__':
    entrenar_m2(Path(__file__).resolve().parents[2])
