"""Congela el clásico en calibración y evalúa las predicciones precomputadas."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix

from scorer import strict_score

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'artifacts/resultados'
PRED = BASE / 'predicciones_ciegas'
CLAIMS = ROOT / 'data/anotaciones/principal/claims_300.csv'
TIEMPOS = ROOT / 'artifacts/candidatos/mediciones_principal300.json'
CLASICOS = {'R1_lexico_M2':'R1_limpio','R2_lexico_M2':'R2','R3_lexico_M2':'R3'}
MODERNO = 'R3_bge_M4_orden'
ETIQUETAS = ['SUPPORTS', 'REFUTES', 'NOT ENOUGH INFO']
SNAPSHOT = 'enwiki-2026-10-01'


def hash_archivo(ruta):
    """Calcula la huella SHA-256 de un archivo.

    Args:
        ruta: Ruta del archivo.

    Returns:
        La huella en hexadecimal.
    """
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def leer_gold(archivo, split):
    """Requiere un archivo por partición con el estado de los 100 o 200 IDs."""
    with CLAIMS.open() as f:
        ids = {int(r['claim_id']) for r in csv.DictReader(f) if r['split']==split}
    with archivo.open() as f:
        filas = list(map(json.loads,f))
    if {r['claim_id'] for r in filas} != ids or len(filas)!=len(ids):
        raise ValueError(f'El archivo de {split} debe cubrir exactamente los {len(ids)} IDs reservados.')
    for r in filas:
        if r['snapshot_id']!=SNAPSHOT or r.get('split',split)!=split:
            raise ValueError('Versión o partición de anotaciones incorrectas.')
        if r['status']=='unresolved' and (r.get('label') is not None or r['evidence_groups']):
            raise ValueError('Un caso pendiente debe llevar etiqueta nula y grupos vacíos.')
        strict_score(r)
    return sorted(filas,key=lambda r:r['claim_id'])


def cargar_pred(nombre, firmas):
    """Carga las predicciones de un sistema y verifica su huella.

    Args:
        nombre: Nombre del sistema.
        firmas: Huellas esperadas por sistema.

    Returns:
        Diccionario de predicciones indexado por claim_id.

    Raises:
        ValueError: Si la huella del archivo no coincide con la registrada.
    """
    ruta=PRED/(nombre+'.jsonl')
    if hash_archivo(ruta)!=firmas[nombre]:
        raise ValueError('Cambió la huella de '+nombre)
    with ruta.open() as f:
        return {r['claim_id']:r for r in map(json.loads,f)}


def indicadores(gold, pred):
    """Calcula el acierto estricto de FEVER para cada afirmación.

    Args:
        gold: Afirmaciones adjudicadas.
        pred: Predicciones indexadas por claim_id.

    Returns:
        Arreglo de 0 y 1, uno por afirmación.
    """
    return np.array([strict_score(g,pred.get(g['claim_id'])) for g in gold],dtype=int)


def guardar_una_vez(ruta, contenido):
    """Guarda un resultado sin sobrescribir uno distinto.

    Si el archivo ya existe con el mismo contenido, no hace nada.

    Args:
        ruta: Archivo de salida.
        contenido: Datos que se guardan como JSON.

    Raises:
        ValueError: Si el archivo ya existe con otro contenido.
    """
    serial=json.dumps(contenido,indent=2,ensure_ascii=False)+'\n'
    if ruta.exists():
        if ruta.read_text()!=serial:
            raise ValueError(f'Existe un resultado diferente en {ruta}.')
        return
    with ruta.open('x') as f:
        f.write(serial)


def cobertura_gold(filas):
    """Resume cuántas afirmaciones se resolvieron y por qué se excluyeron las demás.

    Args:
        filas: Filas del gold.

    Returns:
        Diccionario con el total, los resueltos y los motivos de exclusión.
    """
    motivos=Counter(r.get('motivo') or r.get('reason') or 'motivo sin campo normalizado'
                   for r in filas if r['status']=='unresolved')
    return dict(total=len(filas),resueltos=sum(r['status']=='resolved' for r in filas),
                motivos_exclusion=dict(motivos))


def congelar(archivo, salida):
    """Elige el sistema clásico con la partición de calibración y congela la selección.

    Args:
        archivo: Gold de calibración.
        salida: Ruta del archivo freeze.

    Returns:
        El resultado guardado.

    Raises:
        ValueError: Si no hay afirmaciones resueltas o existe un freeze distinto.
    """
    filas=leer_gold(archivo,'calibration')
    gold=[r for r in filas if r['status']=='resolved']
    if not gold:
        raise ValueError('La calibración requiere al menos un claim resuelto.')
    firmas=json.loads((PRED/'manifiesto.json').read_text())['predicciones_sha256']
    tiempos=json.loads(TIEMPOS.read_text())['variantes']
    tabla={}
    for modelo,variante in CLASICOS.items():
        aciertos=int(indicadores(gold,cargar_pred(modelo,firmas)).sum())
        tabla[modelo]=dict(aciertos=aciertos,fever=aciertos/len(gold),segundos=tiempos[variante]['segundos'])
    ganador=min(tabla,key=lambda m:(-tabla[m]['aciertos'],tabla[m]['segundos'],m))
    resultado=dict(clasico=ganador,moderno=MODERNO,tabla=tabla,cobertura=cobertura_gold(filas),
                   calibracion_sha256=hash_archivo(archivo),manifiesto_sha256=hash_archivo(PRED/'manifiesto.json'),
                   tiempos_sha256=hash_archivo(TIEMPOS),claims_sha256=hash_archivo(CLAIMS))
    guardar_una_vez(salida,resultado)
    return resultado


def comparar_versiones(gold, resultado_actual):
    """Compara etiquetas y FEVER exclusivamente sobre los IDs adjudicados comunes."""
    carpeta=BASE/'control_2017'
    with (carpeta/'gold_2017.jsonl').open() as f:
        antiguos={r['claim_id']:r for r in map(json.loads,f)}
    comunes=[r for r in gold if r['claim_id'] in antiguos]
    cambios=Counter((antiguos[r['claim_id']]['label'],r['label']) for r in comunes)
    puntajes={}
    for modelo,nombre_actual in [('M2',resultado_actual['clasico']),('M4_orden',resultado_actual['moderno'])]:
        with (carpeta/(modelo+'.jsonl')).open() as f:
            pred_2017={r['claim_id']:r for r in map(json.loads,f)}
        pred_2026={}
        with (PRED/(nombre_actual+'.jsonl')).open() as f:
            pred_2026={r['claim_id']:r for r in map(json.loads,f)}
        puntajes[modelo]=dict(aciertos_2017=sum(strict_score(antiguos[r['claim_id']],pred_2017[r['claim_id']]) for r in comunes),
                              aciertos_2026=sum(strict_score(r,pred_2026[r['claim_id']]) for r in comunes))
    return dict(n=len(comunes),transiciones=[dict(antes=a,despues=b,n=n) for (a,b),n in sorted(cambios.items())],
                puntajes=puntajes,control_sha256=hash_archivo(carpeta/'metricas.json'))


def evaluar(archivo,freeze,salida):
    """Evalúa los sistemas sobre la reserva usando la selección congelada.

    Args:
        archivo: Gold de evaluación.
        freeze: Archivo con la selección congelada.
        salida: Ruta del archivo de métricas.

    Returns:
        Diccionario con las métricas, la diferencia, el intervalo bootstrap y la
        comparación temporal.

    Raises:
        ValueError: Si cambiaron la reserva o las predicciones, o no hay casos resueltos.
    """
    congelado=json.loads(freeze.read_text())
    if (congelado['manifiesto_sha256']!=hash_archivo(PRED/'manifiesto.json') or
            congelado['claims_sha256']!=hash_archivo(CLAIMS)):
        raise ValueError('La reserva o sus predicciones cambiaron desde la calibración.')
    firmas=json.loads((PRED/'manifiesto.json').read_text())['predicciones_sha256']
    filas=leer_gold(archivo,'evaluation')
    gold=[r for r in filas if r['status']=='resolved']
    if not gold:
        raise ValueError('La evaluación requiere al menos un claim resuelto.')
    corridas={}
    marcas={}
    for nombre in sorted(firmas):
        pred=cargar_pred(nombre,firmas)
        marcas[nombre]=indicadores(gold,pred)
        reales=[g['label'] for g in gold]
        etiquetas=[pred.get(g['claim_id'],{}).get('predicted_label','AUSENTE') for g in gold]
        corridas[nombre]=dict(fever=float(marcas[nombre].mean()),correctos=int(marcas[nombre].sum()),
                              reporte=classification_report(reales,etiquetas,labels=ETIQUETAS,output_dict=True,zero_division=0),
                              matriz_confusion=confusion_matrix(reales,etiquetas,labels=ETIQUETAS+['AUSENTE']).tolist(),
                              orden_matriz=ETIQUETAS+['AUSENTE'])
    c=marcas[congelado['clasico']]
    m=marcas[congelado['moderno']]
    diferencias=m-c
    rng=np.random.default_rng(42)
    replicas=diferencias[rng.integers(0,len(gold),size=(10000,len(gold)))].mean(axis=1)
    resultado=dict(clasico=congelado['clasico'],moderno=congelado['moderno'],cobertura=cobertura_gold(filas),
                   reserva_sha256=hash_archivo(archivo),freeze_sha256=hash_archivo(freeze),corridas=corridas,
                   diferencia_pp=float(diferencias.mean()*100),IC95_pp=(np.quantile(replicas,[.025,.975])*100).tolist(),
                   solo_moderno=int((diferencias==1).sum()),solo_clasico=int((diferencias==-1).sum()),
                   replicas=10000,semilla=42,
                   pares=[dict(claim_id=g['claim_id'],clasico=int(a),moderno=int(b)) for g,a,b in zip(gold,c,m)])
    resultado['comparacion_temporal']=comparar_versiones(gold,resultado)
    guardar_una_vez(salida,resultado)
    return resultado


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    subs=cli.add_subparsers(dest='accion',required=True)
    cal=subs.add_parser('congelar')
    cal.add_argument('gold_calibracion',type=Path)
    cal.add_argument('salida_freeze',type=Path)
    ev=subs.add_parser('evaluar')
    ev.add_argument('gold_evaluacion',type=Path)
    ev.add_argument('freeze',type=Path)
    ev.add_argument('salida_metricas',type=Path)
    args=cli.parse_args()
    if args.accion=='congelar':
        congelar(args.gold_calibracion,args.salida_freeze)
    else:
        evaluar(args.gold_evaluacion,args.freeze,args.salida_metricas)
