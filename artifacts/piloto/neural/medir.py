"""Cronometra ranking o ajuste con cuatro ejemplos históricos de entrenamiento."""
import argparse
import hashlib
import json
import platform
import resource
import statistics
import struct
import time
import zlib
from pathlib import Path

import torch
import transformers
from transformers import AutoModelForSequenceClassification, AutoTokenizer


def ejemplos(prefijo):
    """Obtiene cuatro claims con un grupo gold unitario en el prefijo de FEVER.

    Args:
        prefijo: Primeros 4 MiB de wiki-pages.zip.
    Returns:
        Lista de tuplas con claim, evidencia, etiqueta e identificadores.
    Raises:
        ValueError: Si la muestra recibida difiere o no hay suficientes pares.
    """
    raw = prefijo.read_bytes()
    if hashlib.sha256(raw).hexdigest() != '522eaea2fc0d20aed3ce50028d1ea70a8709acbe6566d75ebd07256dc977d2c7':
        raise ValueError('Prefijo histórico distinto del piloto')
    nombre = b'wiki-pages/wiki-001.jsonl'
    pos = raw.index(nombre) - 30
    largo, extra = struct.unpack_from('<HH', raw, pos + 26)
    datos = zlib.decompressobj(-15).decompress(raw[pos + 30 + largo + extra:])
    paginas = {}
    for linea in datos.split(b'\n')[:-1]:
        pagina = json.loads(linea)
        paginas[pagina['id']] = pagina['lines']
    train = set(json.loads(Path('manifests/fever_splits.json').read_text())['train'])
    filas = []
    for linea in Path('data/raw/fever/train.jsonl').open():
        claim = json.loads(linea)
        if claim['id'] not in train or claim['label'] == 'NOT ENOUGH INFO':
            continue
        for grupo in claim['evidence']:
            if len(grupo) != 1:
                continue
            _, _, titulo, numero = grupo[0]
            if titulo not in paginas:
                continue
            oraciones = [x.split('\t') for x in paginas[titulo].splitlines()]
            encontrada = next((x[1] for x in oraciones if len(x)>1 and x[0]==str(numero)), '')
            if encontrada:
                filas.append((claim['claim'], titulo.replace('_',' ') + '. ' + encontrada,
                              claim['label'], claim['id'], titulo, numero))
                break
        if len(filas) == 4:
            return filas
    raise ValueError('Muestra insuficiente')


def medir(modo, directorio, filas, longitud=128):
    """Mide una pasada inicial y tres repeticiones sincronizadas en Metal.

    Args:
        modo: bge para inferencia o deberta para un paso completo de AdamW.
        directorio: Carpeta local con los pesos de la revisión documentada.
        filas: Cuatro pares reales de entrenamiento y sus identificadores.
        longitud: Longitud física de secuencia después del relleno.
    Returns:
        Metadatos, memoria y tiempos en segundos.
    """
    torch.manual_seed(42)
    t0 = time.perf_counter()
    entrenar = modo == 'deberta'
    tokenizer = AutoTokenizer.from_pretrained(directorio, local_files_only=True,
                                              use_fast=not entrenar)
    opciones = {'num_labels': 3} if entrenar else {}
    modelo = AutoModelForSequenceClassification.from_pretrained(
        directorio, local_files_only=True, **opciones).to('mps')
    modelo.train(entrenar)
    if entrenar:
        optimizador = torch.optim.AdamW(modelo.parameters(), lr=2e-5, foreach=False)
    entradas = tokenizer([x[0] for x in filas], [x[1] for x in filas], padding='max_length',
                         truncation=True, max_length=longitud, return_tensors='pt').to('mps')
    etiquetas = torch.tensor([['SUPPORTS','REFUTES','NOT ENOUGH INFO'].index(x[2])
                              for x in filas],device='mps')
    torch.mps.synchronize()
    preparacion = time.perf_counter() - t0
    tiempos = []
    memoria = []
    for _ in range(4):
        inicio = time.perf_counter()
        if entrenar:
            optimizador.zero_grad(set_to_none=True)
            loss = modelo(**entradas,labels=etiquetas).loss
            loss.backward()
            optimizador.step()
            salida = loss.detach()
        else:
            with torch.inference_mode():
                salida = modelo(**entradas).logits
        torch.mps.synchronize()
        tiempos.append(time.perf_counter()-inicio)
        assert torch.isfinite(salida).all().item()
        memoria.append(torch.mps.driver_allocated_memory())
    return dict(modelo=modo,dispositivo='mps',plataforma=platform.platform(),
                torch=torch.__version__,transformers=transformers.__version__,precision='float32',
                semilla=42,longitud=longitud,lote=len(filas),tokens_reales=entradas['attention_mask'].sum(1).tolist(),
                fuente=[x[2:] for x in filas], segundos_preparacion=preparacion,
                segundos_calentamiento=tiempos[0], segundos_lote=tiempos[1:],
                segundos_mediana=statistics.median(tiempos[1:]), memoria_driver_fin_lote=memoria,
                rss_max_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('modelo',choices=['bge','deberta'])
    p.add_argument('pesos',type=Path)
    p.add_argument('prefijo',type=Path)
    p.add_argument('resultado',type=Path)
    p.add_argument('--longitud', type=int, choices=(128, 256), default=128)
    args = p.parse_args()
    args.resultado.write_text(json.dumps(medir(args.modelo,args.pesos,ejemplos(args.prefijo), args.longitud),
                                         indent=2,ensure_ascii=False)+'\n')
