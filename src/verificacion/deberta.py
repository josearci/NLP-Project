"""Ajuste supervisado local de DeBERTa-v3-base y validación histórica."""
import argparse
import hashlib
import json
import random
import shutil
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
import transformers
from sklearn.metrics import f1_score
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from con_evidencia import ETIQUETAS, filas, guardar_predicciones, texto

MAXIMO=256
LOTE=4
SEMILLA=42


def lotificar(datos):
    """Devuelve lotes consecutivos de hasta cuatro filas de datos."""
    for inicio in range(0,len(datos),LOTE):
        yield datos[inicio:inicio+LOTE]


def entradas(tokenizer,lote,modo,dispositivo):
    """Tokeniza afirmaciones y contexto en pares, preservando la afirmación.

    Args:
        tokenizer: Tokenizador del checkpoint.
        lote: Filas con afirmación y referencias ordenadas.
        modo: Nombre del campo de contexto.
        dispositivo: Dispositivo de PyTorch.
    Returns:
        Tensores de entrada para el verificador.
    """
    return tokenizer([r['claim'] for r in lote],[texto(r[modo]) for r in lote],
                     padding=True,pad_to_multiple_of=8,truncation='only_second',
                     max_length=MAXIMO,return_tensors='pt').to(dispositivo)


@torch.inference_mode()
def predecir(modelo,tokenizer,datos,modo,dispositivo):
    """Obtiene una matriz de probabilidades para los datos con el contexto dado."""
    modelo.eval()
    resultado=[]
    for lote in lotificar(datos):
        logits=modelo(**entradas(tokenizer,lote,modo,dispositivo)).logits
        resultado.append(logits.softmax(-1).cpu().numpy())
    return np.concatenate(resultado)


def seleccionar(train,tok):
    """Muestrea hasta 512 ejemplos por clase con evidencia íntegra en 256 tokens.

    Args:
        train: Pares de entrenamiento.
        tok: Tokenizador de DeBERTa.
    Returns:
        Ejemplos balanceados en orden aleatorio reproducible.
    """
    rng=random.Random(SEMILLA)
    rng.shuffle(train)
    elegidos=[]
    conteos=Counter()
    for r in train:
        et=r['label']
        if not r['utilizacion'] or conteos[et]>=512:
            continue
        g=r['grupo_suficiente']
        if g and len(tok(r['claim'],texto(r['contexto'][:len(g)]))['input_ids'])>MAXIMO:
            continue
        elegidos.append(r)
        conteos[et]+=1
        if len(elegidos)==1536:
            break
    if min(conteos.get(et,0) for et in ETIQUETAS)<512:
        raise ValueError('No hay suficientes pares válidos en las tres clases.')
    return elegidos


def ejecutar(raiz,pesos):
    """Ajusta el checkpoint y exporta probabilidades, pesos y receta.

    Args:
        raiz: Directorio del proyecto.
        pesos: Directorio con los pesos oficiales descargados.
    Returns:
        Resumen de entrenamiento, tiempos y métricas históricas.
    """
    inicio=time.perf_counter()
    random.seed(SEMILLA);np.random.seed(SEMILLA);torch.manual_seed(SEMILLA)
    dispositivo='mps' if torch.backends.mps.is_available() else 'cpu'
    tok=AutoTokenizer.from_pretrained(pesos,use_fast=False,local_files_only=True)
    modelo=AutoModelForSequenceClassification.from_pretrained(pesos,local_files_only=True,num_labels=3,
        id2label=dict(enumerate(ETIQUETAS)),label2id={v:i for i,v in enumerate(ETIQUETAS)}).to(dispositivo)
    train=seleccionar(filas(raiz,'train'),tok)
    val=filas(raiz,'validation')
    control_ids=set(random.Random(SEMILLA).sample(sorted(r['claim_id'] for r in val),400))
    control=[r for r in val if r['claim_id'] in control_ids]
    independiente=[r for r in val if r['claim_id'] not in control_ids]
    directorio=raiz/'models/M4'
    directorio.mkdir(parents=True,exist_ok=True)
    out=raiz/'artifacts/verificacion/M4';out.mkdir(parents=True,exist_ok=True)
    optim=torch.optim.AdamW(modelo.parameters(),lr=2e-5,weight_decay=.01,foreach=False)
    mejor=-1;historial=[];perdida=[]
    t=time.perf_counter()
    modelo.train()
    for paso,lote in enumerate(lotificar(train),1):
        optim.zero_grad(set_to_none=True)
        etiquetas=torch.tensor([ETIQUETAS.index(r['label']) for r in lote],device=dispositivo)
        loss=modelo(**entradas(tok,lote,'contexto',dispositivo),labels=etiquetas).loss
        loss.backward()
        torch.nn.utils.clip_grad_norm_(modelo.parameters(),1.0)
        optim.step()
        valor=loss.item()
        if not np.isfinite(valor):
            raise ArithmeticError('Pérdida no finita.')
        perdida.append(valor)
        if paso in (192,384):
            p=predecir(modelo,tok,control,'contexto',dispositivo)
            f1=f1_score([r['label'] for r in control],np.asarray(ETIQUETAS)[p.argmax(1)],average='macro')
            historial.append(dict(paso=paso,macro_f1=float(f1),loss_media=float(np.mean(perdida))))
            if f1>mejor:
                mejor=f1;paso_elegido=paso
                modelo.save_pretrained(directorio,safe_serialization=True)
                tok.save_pretrained(directorio)
            perdida=[]
            modelo.train()
    segundos_ajuste=time.perf_counter()-t
    del modelo,optim
    modelo=AutoModelForSequenceClassification.from_pretrained(directorio,local_files_only=True).to(dispositivo)
    resumen={}
    for modo in ('contexto','recuperado'):
        p=predecir(modelo,tok,independiente,modo,dispositivo)
        resumen[modo]=guardar_predicciones(raiz,'M4',independiente,modo,p,ETIQUETAS)
    resumen.update(semilla=SEMILLA,paso_elegido=paso_elegido,historial=historial,
        revision_base='8ccc9b6f36199bec6961081d44eb72fb3f7353f3',gpu=dispositivo,
        torch=torch.__version__,transformers=transformers.__version__,hardware='Apple M4 Pro, 48 GiB',
        segundos_totales=time.perf_counter()-inicio,segundos_ajuste_con_seleccion=segundos_ajuste,
        epocas=1,lote=LOTE,longitud_maxima=MAXIMO,lr=2e-5,weight_decay=.01,clip_grad=1.0,
        precision='float32',entrenamiento=dict(Counter(r['label'] for r in train)),
        ids_entrenamiento=[r['claim_id'] for r in train],ids_seleccion=sorted(control_ids),
        ids_validacion_interna=[r['claim_id'] for r in independiente])
    (out/'metricas.json').write_text(json.dumps(resumen,indent=2)+'\n')
    return resumen


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pesos',type=Path)
    ejecutar(Path(__file__).resolve().parents[2],p.parse_args().pesos)
