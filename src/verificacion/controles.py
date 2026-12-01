"""Entrena controles FEVER con afirmaciones históricas y valida su clasificación."""
import gzip
import hashlib
import json
import platform
import re
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import scipy
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.naive_bayes import MultinomialNB


def huella(ruta):
    """Calcula y devuelve el SHA-256 hexadecimal del archivo indicado por ruta."""
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def ejecutar(raiz):
    """Entrena cuatro controles y registra predicciones de validación histórica.

    Args:
        raiz: Directorio del proyecto con FEVER train y manifiesto de IDs.
    Returns:
        Diccionario de métricas y metadatos de ejecución.
    Raises:
        ValueError: Si falta un ID, se repite, o hay intersección entre particiones.
    """
    inicio = time.perf_counter()
    origen = raiz / 'data/raw/fever/train.jsonl'
    manifiesto = raiz / 'manifests/fever_splits.json'
    modelos = raiz / 'models/controles'
    salidas = raiz / 'artifacts/verificacion/controles'
    for carpeta in (modelos, salidas):
        carpeta.mkdir(parents=True, exist_ok=True)
    splits = json.loads(manifiesto.read_text())
    ids_train, ids_val = splits['train'], splits['validation']
    if len(set(ids_train + ids_val)) != len(ids_train) + len(ids_val):
        raise ValueError('Los identificadores deben ser únicos y disjuntos.')
    with origen.open() as f:
        registros = {r['id']: r for r in map(json.loads, f)}
    if not set(ids_train + ids_val).issubset(registros):
        raise ValueError('ID ausente en FEVER train.')
    x_train, x_val = ([registros[i]['claim'] for i in ids] for ids in (ids_train, ids_val))
    y_train, y_val = (np.array([registros[i]['label'] for i in ids]) for ids in (ids_train, ids_val))
    vocab = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    a = vocab.fit_transform(x_train)
    b = vocab.transform(x_val)
    joblib.dump(vocab, modelos / 'tfidf.joblib', compress=3)
    clases = np.array(['SUPPORTS', 'REFUTES', 'NOT ENOUGH INFO'])
    grupos = {'negacion':np.array([bool(re.search(r"\b(no|not|never|none|without|only)\b|n't\b",s,re.I)) for s in x_val]),
              'numeros':np.array([bool(re.search(r'\d',s)) for s in x_val])}
    informe = dict(semilla=42, snapshot_id='fever-2017', split='validation',
                   train_sha256=huella(origen), splits_sha256=huella(manifiesto),
                   codigo_sha256=huella(Path(__file__)), python=platform.python_version(),
                   sklearn=sklearn.__version__, scipy=scipy.__version__, numpy=np.__version__, joblib=joblib.__version__,
                   plataforma=platform.platform(), train=dict(Counter(y_train)), validation=dict(Counter(y_val)),
                   vocabulario=len(vocab.vocabulary_), orden_confusion=clases.tolist(),
                   tfidf=dict(ngram_range=[1,2],min_df=2,sublinear_tf=True), modelos={})
    algoritmos = {
        'M0_mayoria':DummyClassifier(strategy='most_frequent'),
        'M0_uniforme':DummyClassifier(strategy='uniform', random_state=42),
        'M1_logistica':LogisticRegression(solver='saga', C=1., max_iter=300, random_state=42),
        'M1_naive_bayes':MultinomialNB(alpha=1.),
    }
    for nombre, modelo in algoritmos.items():
        t0 = time.perf_counter()
        modelo.fit(a, y_train)
        pred = modelo.predict(b)
        prob = modelo.predict_proba(b)
        assert np.allclose(prob.sum(axis=1), 1)
        resultados = classification_report(y_val, pred, labels=clases, output_dict=True, zero_division=0)
        run_id = f'{nombre}-historico-val-42'
        with gzip.open(salidas / f'{nombre}.jsonl.gz', 'wt', encoding='utf-8') as archivo:
            for i, etiqueta, probs in zip(ids_val, pred, prob):
                registro = dict(claim_id=i, snapshot_id='fever-2017', run_id=run_id, predicted_label=etiqueta,
                                predicted_evidence=[], probabilities=dict(zip(modelo.classes_,probs)))
                archivo.write(json.dumps(registro)+'\n')
        ruta_modelo = modelos / f'{nombre}.joblib'
        joblib.dump(modelo, ruta_modelo, compress=3)
        recargado = joblib.load(ruta_modelo)
        assert np.allclose(recargado.predict_proba(b[:12]), prob[:12])
        informe['modelos'][nombre] = dict(run_id=run_id, modelo_sha256=huella(ruta_modelo),
                 parametros=modelo.get_params(), segundos=time.perf_counter()-t0, metricas=resultados,
                 matriz_confusion=confusion_matrix(y_val, pred, labels=clases).tolist(),
                 segmentos={k:dict(n=int(mask.sum()), errores=int((pred[mask]!=y_val[mask]).sum()))
                            for k,mask in grupos.items()})
    informe['segundos_totales'] = time.perf_counter()-inicio
    informe['tfidf_sha256'] = huella(modelos/'tfidf.joblib')
    (salidas/'validacion.json').write_text(json.dumps(informe,ensure_ascii=False,indent=2)+'\n')
    return informe


if __name__ == '__main__':
    ejecutar(Path(__file__).resolve().parents[2])
