"""Evalúa en CPU el ajuste de orden balanceado con los mismos datos de M2/M3."""
import json
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from con_evidencia import ETIQUETAS, filas, guardar_predicciones
from deberta import predecir


def ejecutar(raiz):
    """Evalúa los dos contextos sobre los 1600 IDs de reporte fijados.

    Args:
        raiz: Raíz del proyecto con el checkpoint M4_orden ya seleccionado.
    Returns:
        Resumen de las dos vistas de clasificación histórica.
    """
    ids=set(json.loads((raiz/'artifacts/verificacion/M4/metricas.json').read_text())['ids_validacion_interna'])
    datos=[r for r in filas(raiz,'validation') if r['claim_id'] in ids]
    torch.set_num_threads(3)
    pesos=raiz/'models/M4_orden'
    mod=AutoModelForSequenceClassification.from_pretrained(pesos)
    tok=AutoTokenizer.from_pretrained(pesos,use_fast=False)
    res={modo:guardar_predicciones(raiz,'M4_orden',datos,modo,predecir(mod,tok,datos,modo,'cpu'),ETIQUETAS)
         for modo in ('contexto','recuperado')}
    (raiz/'artifacts/verificacion/M4_orden/metricas.json').write_text(json.dumps(res,indent=2)+'\n')
    return res


if __name__=='__main__':
    ejecutar(Path(__file__).resolve().parents[2])
