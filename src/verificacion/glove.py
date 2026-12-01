"""Ablación M3 con GloVe 6B fijo y una red de clasificación sobre pares."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import re
import time
import zipfile

import numpy as np
import torch
from sklearn.metrics import f1_score

from con_evidencia import ETIQUETAS, filas, guardar_predicciones, texto
from pares import sha

PATRON=re.compile(r"[a-z]+(?:'[a-z]+)?|[0-9]+|[^\w\s]")
SEMILLA=42


def tokens(cadena):
    """Devuelve tokens ingleses en minúsculas para la búsqueda estática en GloVe."""
    return PATRON.findall(cadena.lower())


def cargar_vectores(archivo, vocabulario):
    """Lee del archivo GloVe 6B original los vectores 300d de los tokens usados.

    Args:
        archivo: ZIP de Stanford que contiene glove.6B.300d.txt.
        vocabulario: Palabras necesarias para materializar los rasgos.
    Returns:
        Diccionario de embeddings congelados de 300 componentes.
    """
    encontrados={}
    with zipfile.ZipFile(archivo) as zip_glove, zip_glove.open('glove.6B.300d.txt') as f:
        for linea in f:
            termino,vector=linea.split(b' ',1)
            palabra=termino.decode('utf8')
            if palabra in vocabulario:
                valores=np.fromstring(vector,sep=' ',dtype=np.float32)
                if valores.shape!=(300,):
                    raise ValueError('Vector de longitud inesperada')
                encontrados[palabra]=valores
    return encontrados


def media(palabras,vectores):
    """Devuelve la media de vectores conocidos o el vector cero para entradas vacías."""
    conocidos=[vectores[t] for t in palabras if t in vectores]
    return np.mean(conocidos,axis=0) if conocidos else np.zeros(300,dtype=np.float32)


def representar(datos,modo,vectores):
    """Devuelve una matriz para pares a partir de u, v, diferencia y producto.

    Args:
        datos: Filas identificadas de afirmación y evidencia.
        modo: contexto o recuperado.
        vectores: Diccionario estático obtenido de GloVe 6B 300d.
    Returns:
        Tensor FP32 y cobertura de tokens de ambas partes.
    """
    entradas=[];cont=Counter()
    for r in datos:
        a=tokens(r['claim']);b=tokens(texto(r[modo]))
        for nombre,lista in [('claim',a),('pasaje',b)]:
            cont[nombre+'_total']+=len(lista);cont[nombre+'_con_vector']+=sum(t in vectores for t in lista)
        u,v=media(a,vectores),media(b,vectores)
        entradas.append(np.concatenate((u,v,np.abs(u-v),u*v)))
    return torch.from_numpy(np.stack(entradas)),dict(cont)


def red():
    """Devuelve el perceptrón M3 con una capa oculta y dropout."""
    return torch.nn.Sequential(torch.nn.Linear(1200,128),torch.nn.ReLU(),
                               torch.nn.Dropout(.2),torch.nn.Linear(128,3))


def ajustar(x,y,xsel,ysel):
    """Ajusta la red por minibatches y conserva el estado de mayor macro-F1.

    Args:
        x, y: Rasgos y etiquetas del entrenamiento.
        xsel, ysel: Rasgos y etiquetas de los 400 casos de selección histórica.
    Returns:
        Red restaurada, índice de época seleccionada y curva de validación.
    """
    torch.manual_seed(SEMILLA)
    modelo=red();opt=torch.optim.AdamW(modelo.parameters(),lr=1e-3,weight_decay=.01)
    generador=torch.Generator().manual_seed(SEMILLA)
    mejor=-1.;log=[]
    for epoca in range(1,21):
        modelo.train()
        for lote in torch.randperm(len(y),generator=generador).split(64):
            opt.zero_grad(set_to_none=True)
            loss=torch.nn.functional.cross_entropy(modelo(x[lote]),y[lote])
            loss.backward();opt.step()
        modelo.eval()
        with torch.no_grad():
            clases=modelo(xsel).argmax(1).numpy()
        score=float(f1_score(ysel,clases,labels=[0,1,2],average='macro'))
        log.append(dict(epoca=epoca,macro_f1=score))
        if score>mejor:
            mejor=score;elegida=epoca
            estado={k:v.detach().clone() for k,v in modelo.state_dict().items()}
        elif epoca-elegida>=3:
            break
    modelo.load_state_dict(estado);modelo.eval()
    return modelo,elegida,log


def ejecutar(raiz,archivo):
    """Entrena M3 con exactamente las filas supervisadas de M4 original.

    Args:
        raiz: Directorio del proyecto.
        archivo: ZIP original de GloVe 6B.
    Returns:
        Métricas históricas, cobertura del vocabulario y metadatos.
    """
    inicio=time.perf_counter();random.seed(SEMILLA);np.random.seed(SEMILLA);torch.set_num_threads(2)
    info=json.loads((raiz/'artifacts/verificacion/M4/metricas.json').read_text())
    ids=set(info['ids_entrenamiento']);sids=set(info['ids_seleccion'])
    train=[r for r in filas(raiz,'train') if r['claim_id'] in ids]
    val=filas(raiz,'validation');sel=[r for r in val if r['claim_id'] in sids]
    reporte=[r for r in val if r['claim_id'] not in sids]
    vocab=set()
    for r in train+val:
        vocab.update(tokens(r['claim']))
        for modo in ('contexto','recuperado'):
            vocab.update(tokens(texto(r[modo])))
    w=cargar_vectores(archivo,vocab)
    x,cober=representar(train,'contexto',w);xs,_=representar(sel,'contexto',w)
    y=torch.tensor([ETIQUETAS.index(r['label']) for r in train]);ys=[ETIQUETAS.index(r['label']) for r in sel]
    modelo,epoca,log=ajustar(x,y,xs,ys)
    destino=raiz/'models/M3';destino.mkdir(parents=True,exist_ok=True)
    torch.save(dict(state_dict=modelo.state_dict(),etiquetas=ETIQUETAS,dimension=300),destino/'clasificador.pt')
    restaurada=red()
    restaurada.load_state_dict(torch.load(destino/'clasificador.pt',weights_only=True)['state_dict'])
    restaurada.eval()
    with torch.no_grad():
        assert torch.allclose(modelo(xs[:8]),restaurada(xs[:8]))
    res={}
    for modo in ('contexto','recuperado'):
        xr,c=representar(reporte,modo,w)
        with torch.no_grad():
            p=restaurada(xr).softmax(-1).numpy()
        res[modo]=guardar_predicciones(raiz,'M3',reporte,modo,p,ETIQUETAS)
        res[modo]['cobertura_tokens']=c
    res.update(semilla=SEMILLA,lote=64,lr=.001,dropout=.2,weight_decay=.01,paciencia=3,epoca_elegida=epoca,
               validacion_seleccion=log,entrenamiento=dict(Counter(r['label'] for r in train)),
               cobertura_tokens_train=cober,comunes_train_M4=len(train),segundos=time.perf_counter()-inicio,
               glove_archivo=archivo.name,glove_sha256=sha(archivo),clasificador_sha256=sha(destino/'clasificador.pt'),
               torch=torch.__version__,palabras_consultadas=len(vocab),palabras_disponibles=len(w))
    (raiz/'artifacts/verificacion/M3/metricas.json').write_text(json.dumps(res,indent=2)+'\n')
    return res


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('glove_zip',type=Path)
    ejecutar(Path(__file__).resolve().parents[2],p.parse_args().glove_zip)
