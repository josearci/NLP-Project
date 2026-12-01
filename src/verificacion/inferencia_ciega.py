"""Aplica verificadores congelados a los candidatos del lote principal."""
import csv
import json
from pathlib import Path

import joblib
import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from con_evidencia import ETIQUETAS, rasgos, texto
from deberta import predecir
from glove import cargar_vectores, red, representar, tokens
from pares import sha

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'artifacts/resultados/predicciones_ciegas'
CAND = ROOT / 'artifacts/candidatos'
MODELS = ROOT / 'models'
CLAIMS = ROOT / 'data/anotaciones/principal/claims_300.csv'
POOLS = {
    'R1_lexico': 'principal300_R1_limpio',
    'R2_lexico': 'principal300_R2',
    'R3_lexico': 'principal300_R3',
    'R2_bge': 'bge_principal300_R2',
    'R3_bge': 'bge_principal300_R3',
}


def construir_filas(archivo, claims):
    """Resuelve cada clave seleccionada al texto original del pool."""
    filas = []
    with archivo.open() as f:
        for linea, claim in zip(map(json.loads, f), claims, strict=True):
            assert linea['claim_id'] == int(claim['claim_id']) and linea['split'] == claim['split']
            candidatos = {tuple(c['sentence_key']): c for c in linea['candidates']}
            claves = [tuple(k) for k in linea['predicted_evidence']]
            assert len(set(claves)) == len(claves) <= 5
            assert all(k[0] == linea['snapshot_id'] for k in claves)
            seleccion = [(candidatos[k]['title'], k[-1], candidatos[k]['text']) for k in claves]
            filas.append(dict(claim_id=linea['claim_id'], split=linea['split'], claim=claim['claim'],
                              snapshot_id=linea['snapshot_id'], evidence=claves, contexto=seleccion))
    return filas


def guardar(nombre, filas, probabilidades, clases, etiquetas=None, evidencia=True):
    """Escribe resultados en el orden congelado de los claims."""
    assert set(clases) == set(ETIQUETAS)
    assert probabilidades.shape == (len(filas), 3)
    assert np.all((probabilidades >= 0) & (probabilidades <= 1))
    np.testing.assert_allclose(probabilidades.sum(axis=1), 1, atol=1e-5)
    if etiquetas is None:
        etiquetas = np.array(clases)[probabilidades.argmax(1)]
    ruta = OUT / (nombre + '.jsonl')
    with ruta.open('w') as f:
        for r, et, p in zip(filas, etiquetas, probabilidades, strict=True):
            registro = dict(claim_id=r['claim_id'], split=r['split'], snapshot_id=r['snapshot_id'],
                            run_id=nombre, predicted_label=et, predicted_evidence=r['evidence'] if evidencia else [],
                            probabilities=dict(zip(clases, map(float, p))))
            f.write(json.dumps(registro) + '\n')
    return sha(ruta)


def ejecutar():
    OUT.mkdir(parents=True, exist_ok=True)
    with CLAIMS.open() as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == ['claim_id', 'split', 'claim']
        claims = list(reader)
    assert len({r['claim_id'] for r in claims}) == len(claims) == 300
    rutas = {k: CAND / (v + '.jsonl') for k, v in POOLS.items()}
    entradas = {k: construir_filas(p, claims) for k, p in rutas.items()}
    filas = entradas['R3_lexico']
    resultados = {}
    fuentes = [CLAIMS, *rutas.values(), Path(__file__)]
    for script in ('con_evidencia', 'deberta', 'glove', 'pares'):
        fuentes.append(Path(__file__).with_name(script + '.py'))
    ctrl = MODELS / 'controles'
    fuentes.append(ctrl / 'tfidf.joblib')
    x = joblib.load(fuentes[-1]).transform([r['claim'] for r in filas])
    for nombre in ('M0_mayoria', 'M0_uniforme', 'M1_logistica', 'M1_naive_bayes'):
        fuentes.append(ctrl / (nombre + '.joblib'))
        modelo = joblib.load(fuentes[-1])
        resultados[nombre] = guardar(nombre, filas, modelo.predict_proba(x), modelo.classes_, modelo.predict(x), False)
    for nombre in ('M2', 'M2_equiparado'):
        fuentes.append(MODELS / nombre / 'clasificador.joblib')
        vect, modelo = joblib.load(fuentes[-1])
        for pool, datos in entradas.items():
            run = f'{pool}_{nombre}'
            prob = modelo.predict_proba(rasgos(vect, datos, 'contexto'))
            resultados[run] = guardar(run, datos, prob, modelo.classes_)
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    torch.set_num_threads(3)
    pesos = MODELS / 'M4_orden'
    fuentes.extend(p for p in pesos.iterdir() if p.is_file() and p.suffix in {'.json', '.model', '.safetensors'})
    modelo = AutoModelForSequenceClassification.from_pretrained(pesos, local_files_only=True).to(device)
    tok = AutoTokenizer.from_pretrained(pesos, use_fast=False, local_files_only=True)
    assert [modelo.config.id2label[i] for i in range(3)] == ETIQUETAS
    for pool, datos in entradas.items():
        run = pool + '_M4_orden'
        resultados[run] = guardar(run, datos, predecir(modelo, tok, datos, 'contexto', device), ETIQUETAS)
    glove = ROOT / 'data/raw/glove/glove.6B.zip'
    fuentes.extend([glove, MODELS / 'M3/clasificador.pt'])
    vocab = {t for r in filas for t in tokens(r['claim'])}
    for datos in entradas.values():
        for r in datos:
            vocab.update(tokens(texto(r['contexto'])))
    vectores = cargar_vectores(glove, vocab)
    estado = torch.load(fuentes[-1], weights_only=True)
    assert estado['etiquetas'] == ETIQUETAS
    modelo = red()
    modelo.load_state_dict(estado['state_dict'])
    modelo.eval()
    with torch.inference_mode():
        for pool, datos in entradas.items():
            run = pool + '_M3'
            x, _ = representar(datos, 'contexto', vectores)
            resultados[run] = guardar(run, datos, modelo(x).softmax(-1).numpy(), ETIQUETAS)
    manifiesto = dict(afirmaciones=len(filas), dispositivo_M4=device,
                      fuentes_sha256={str(p.relative_to(ROOT)): sha(p) for p in fuentes},
                      predicciones_sha256=resultados)
    (OUT / 'manifiesto.json').write_text(json.dumps(manifiesto, indent=2) + '\n')


if __name__ == '__main__':
    ejecutar()
