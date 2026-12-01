"""Compara en validación histórica variantes preregistradas del ajuste de M4."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import shutil
import time

import numpy as np
import torch
from sklearn.metrics import f1_score
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from con_evidencia import ETIQUETAS, filas, guardar_predicciones, texto
from deberta import entradas, predecir

SEED=42
LR_INICIAL=2e-5


def alternar_clases(registros, semilla):
    """Devuelve el conjunto intercalando una observación por clase en cada terna."""
    rng=random.Random(semilla)
    grupos={et:[r for r in registros if r['label']==et] for et in ETIQUETAS}
    for grupo in grupos.values():
        rng.shuffle(grupo)
    tamaños={len(grupo) for grupo in grupos.values()}
    if len(tamaños)!=1:
        raise ValueError('Las cuotas deben ser iguales para intercalar.')
    resultado=[]
    for terna in zip(*(grupos[et] for et in ETIQUETAS)):
        terna=list(terna);rng.shuffle(terna);resultado.extend(terna)
    return resultado


def muestra_ampliada(registros, tokenizer, previos):
    """Devuelve 1536 casos por clase, conservando los 1536 ejemplos originales.

    Args:
        registros: Pares de entrenamiento preparados.
        tokenizer: Tokenizador para comprobar la suficiencia después de truncar.
        previos: IDs del conjunto inicial balanceado.
    Returns:
        Muestra intercalada de 4608 afirmaciones.
    """
    elegidos=[r for r in registros if r['claim_id'] in previos]
    cantidades=Counter(r['label'] for r in elegidos)
    otros=[r for r in registros if r['claim_id'] not in previos and r['utilizacion']]
    random.Random(SEED).shuffle(otros)
    for r in otros:
        et=r['label']
        if cantidades[et]>=1536:
            continue
        g=r['grupo_suficiente']
        if g and len(tokenizer(r['claim'],texto(r['contexto'][:len(g)]))['input_ids'])>256:
            continue
        elegidos.append(r);cantidades[et]+=1
        if len(elegidos)==4608:
            break
    return alternar_clases(elegidos,SEED)


def diagnostico(modelo,tok,seleccion,device):
    """Devuelve macro-F1 y distribución predicha sobre los 400 casos de selección."""
    p=predecir(modelo,tok,seleccion,'contexto',device)
    pred=np.array(ETIQUETAS)[p.argmax(1)]
    return dict(macro_f1=float(f1_score([r['label'] for r in seleccion],pred,average='macro')),
                predicciones=dict(Counter(pred)))


def entrenar(raiz,pesos,nombre,train,seleccion,tok,device,lr,lote):
    """Entrena una época, guarda el mejor checkpoint y registra los dos controles.

    Args:
        raiz: Carpeta del proyecto.
        pesos: Revisión base oficial.
        nombre: Nombre de la variante.
        train: Muestra ordenada de entrenamiento.
        seleccion: 400 filas históricas reservadas para selección.
        tok: Tokenizador del checkpoint base.
        device: CPU o MPS.
        lr: Tasa de aprendizaje.
        lote: Tamaño de lote físico.
    Returns:
        Registro de ajuste y selección de la variante.
    """
    ini=time.perf_counter()
    torch.manual_seed(SEED)
    modelo=AutoModelForSequenceClassification.from_pretrained(pesos,local_files_only=True,num_labels=3,
        id2label=dict(enumerate(ETIQUETAS)),label2id={et:i for i,et in enumerate(ETIQUETAS)}).to(device)
    base=diagnostico(modelo,tok,seleccion,device)
    opt=torch.optim.AdamW(modelo.parameters(),lr=lr,weight_decay=.01,foreach=False)
    mejor=-1.;historial=[];n_pasos=len(train)//lote
    assert len(train)%lote==0
    destino=raiz/'models'/nombre
    for paso,inicio in enumerate(range(0,len(train),lote),1):
        modelo.train()
        grupo=train[inicio:inicio+lote]
        opt.zero_grad(set_to_none=True)
        y=torch.tensor([ETIQUETAS.index(r['label']) for r in grupo],device=device)
        perdida=modelo(**entradas(tok,grupo,'contexto',device),labels=y).loss
        perdida.backward()
        torch.nn.utils.clip_grad_norm_(modelo.parameters(),1.)
        opt.step()
        if not np.isfinite(perdida.item()):
            raise ArithmeticError('Pérdida no finita')
        if paso in (n_pasos//2,n_pasos):
            medida=diagnostico(modelo,tok,seleccion,device)
            historial.append(dict(paso=paso,**medida))
            if medida['macro_f1']>mejor:
                mejor=medida['macro_f1']; elegido=paso
                modelo.save_pretrained(destino,safe_serialization=True);tok.save_pretrained(destino)
                shutil.copyfile(raiz/'models/M4/LICENSE-base.txt',destino/'LICENSE-base.txt')
            print(nombre,paso,medida,flush=True)
    return dict(nombre=nombre,lr=lr,lote=lote,epocas=1,seleccion_inicial=base,checkpoints=historial,
                paso_seleccionado=elegido,mejor_f1=mejor,segundos=time.perf_counter()-ini,
                ids_entrenamiento=[r['claim_id'] for r in train])


def ejecutar(raiz,pesos):
    """Compara variantes y abre los 1600 casos de reporte tras decidir el ganador.

    Args:
        raiz: Directorio del proyecto.
        pesos: Checkpoint base local.
    Returns:
        Resumen de selección, predicciones y validación del modelo elegido.
    """
    random.seed(SEED);np.random.seed(SEED)
    out=raiz/'artifacts/verificacion/M4_revision';out.mkdir(parents=True,exist_ok=True)
    orig=json.loads((raiz/'artifacts/verificacion/M4/metricas.json').read_text())
    train=filas(raiz,'train');val=filas(raiz,'validation')
    ids=set(orig['ids_seleccion']);sel=[r for r in val if r['claim_id'] in ids]
    ids_orig=set(orig['ids_entrenamiento']);grupo=alternar_clases([r for r in train if r['claim_id'] in ids_orig],SEED)
    tok=AutoTokenizer.from_pretrained(pesos,use_fast=False)
    device='mps' if torch.backends.mps.is_available() else 'cpu'
    viejo=AutoModelForSequenceClassification.from_pretrained(raiz/'models/M4').to(device)
    medida=diagnostico(viejo,tok,sel,device)
    del viejo
    ampliada=muestra_ampliada(train,tok,ids_orig)
    escenarios=[('M4_orden',grupo,LR_INICIAL,4),('M4_ampliado',ampliada,1e-5,8)]
    ensayos=[]
    for nombre,registros,lr,lote in escenarios:
        r=entrenar(raiz,pesos,nombre,registros,sel,tok,device,lr,lote)
        ensayos.append(r)
        (out/(nombre+'.json')).write_text(json.dumps(r,indent=2)+'\n')
    candidatos=[('M4',medida['macro_f1'])]+[(r['nombre'],r['mejor_f1']) for r in ensayos]
    ganador,score=max(candidatos,key=lambda x:x[1])
    checkpoint=AutoModelForSequenceClassification.from_pretrained(raiz/'models'/ganador).to(device)
    resto=[r for r in val if r['claim_id'] not in ids]
    rr={modo:guardar_predicciones(raiz,'M4_revision',resto,modo,
             predecir(checkpoint,tok,resto,modo,device),ETIQUETAS) for modo in ('contexto','recuperado')}
    rr.update(modelo_seleccionado=ganador,puntaje_seleccion=score,seleccion_original=medida,device=device,
              ids_seleccion=sorted(ids),ids_reporte=[r['claim_id'] for r in resto])
    (out/'metricas.json').write_text(json.dumps(rr,indent=2)+'\n')
    return rr


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pesos',type=Path)
    ejecutar(Path(__file__).resolve().parents[2],p.parse_args().pesos)
