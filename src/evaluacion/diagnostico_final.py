"""Desglosa resultados adjudicados por etiqueta, recuperación y confianza."""
import json
import math
import sqlite3
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src/recuperacion'))
from diagnostico import medir
from scorer import strict_score

OUT=ROOT/'artifacts/resultados'
CONF=ROOT/'artifacts/opcional_confianza'


def filas(ruta):
    """Lee un archivo JSON Lines.

    Args:
        ruta: Ruta del archivo.

    Returns:
        Lista con un diccionario por línea.
    """
    return list(map(json.loads,ruta.read_text().splitlines()))


def confianza(filas_ordenadas):
    """Calcula la calibración y la curva de riesgo y cobertura.

    Args:
        filas_ordenadas: Tuplas ordenadas de mayor a menor confianza. El primer elemento
            es la confianza y el tercero vale 1 si la etiqueta es correcta.

    Returns:
        Diccionario con n, los diez intervalos, el ECE y la curva de riesgo por cobertura.
    """
    n=len(filas_ordenadas)
    bins=[]
    for k in range(10):
        vs=[v for v in filas_ordenadas if min(9,int(v[0]*10))==k]
        avg=lambda j:sum(t[j] for t in vs)/len(vs) if vs else None
        bins.append(dict(inferior=k/10,superior=(k+1)/10,n=len(vs),confianza=avg(0),exactitud=avg(2)))
    ece=sum(b['n']*abs(b['confianza']-b['exactitud']) for b in bins if b['n'])/n
    curva=[]
    for k in range(1,11):
        m=math.ceil(n*k/10)
        curva.append(dict(n=m,cobertura=m/n,riesgo=1-sum(t[2] for t in filas_ordenadas[:m])/m))
    return dict(n=n,bins=bins,ece=ece,curva=curva)


def ejecutar():
    """Genera el diagnóstico final de los sistemas clásico y moderno.

    Lee las métricas y la selección congeladas, compara las predicciones con el gold
    resuelto y escribe diagnostico_final.json y las métricas de confianza.
    """
    final=json.loads((OUT/'metricas_finales.json').read_text())
    freeze=json.loads((OUT/'freeze.json').read_text())
    gold={s:[r for r in filas(ROOT/f'data/gold/{s}.jsonl') if r['status']=='resolved'] for s in ('calibration','evaluation')}
    res={}
    conf={}
    for nombre in (freeze['clasico'],freeze['moderno']):
        pred={p['claim_id']:p for p in filas(OUT/'predicciones_ciegas'/(nombre+'.jsonl'))}
        por_clase={}
        errores=[]
        conf[nombre]={}
        for split,rows in gold.items():
            orden=[]
            for g in rows:
                p=pred[g['claim_id']]
                correcto=g['label']==p['predicted_label']
                orden.append((max(p['probabilities'].values()),g['claim_id'],correcto))
                if split!='evaluation':
                    continue
                c=por_clase.setdefault(g['label'],Counter())
                c['n']+=1
                c['etiqueta']+=int(correcto)
                ref=set(map(tuple,p['predicted_evidence']))
                grupo=any(set(map(tuple,gs))<=ref for gs in g['evidence_groups'])
                if g['evidence_groups']:
                    c['grupo_completo']+=int(grupo)
                estricto=strict_score(g,p)
                c['fever']+=estricto
                if not estricto:
                    errores.append(dict(claim_id=g['claim_id'],gold=g['label'],predicha=p['predicted_label'],
                                        grupo_completo=grupo if g['evidence_groups'] else None,
                                        etiqueta_correcta=correcto))
            orden.sort(key=lambda x:(-x[0],x[1]))
            conf[nombre][split]=confianza(orden)
            if split=='calibration':
                umbral=orden[math.ceil(len(orden)*.8)-1][0]
            cubiertos=[v for v in orden if v[0]>=umbral]
            conf[nombre][split]['umbral_80']=dict(umbral=umbral,n=len(cubiertos),cobertura=len(cubiertos)/len(orden),
                 riesgo=1-sum(t[2] for t in cubiertos)/len(cubiertos) if cubiertos else None)
        assert sum(v['fever'] for v in por_clase.values())==final['corridas'][nombre]['correctos']
        res[nombre]=dict(por_clase=por_clase,errores=errores)
    recuperacion={}
    for tag,archivo in [('R1_lexico','principal300_R1_limpio'),('R2_lexico','principal300_R2'),
                        ('R3_lexico','principal300_R3'),('R2_bge','bge_principal300_R2'),('R3_bge','bge_principal300_R3')]:
        candidatos=filas(ROOT/'artifacts/candidatos'/(archivo+'.jsonl'))
        recuperacion[tag]=medir(gold['evaluation'],candidatos)
    with sqlite3.connect(f"file:{ROOT/'data/indice_piloto/indice.sqlite'}?mode=ro",uri=True) as db:
        paginas=set(db.execute('SELECT page_id,revision_id FROM paginas'))
    ver=[g for g in gold['evaluation'] if g['evidence_groups']]
    en_indice=sum(any(all((k[1],k[2]) in paginas for k in grp) for grp in g['evidence_groups']) for g in ver)
    pool={r['claim_id']:{tuple(c['sentence_key']) for c in r['candidates']} for r in candidatos}
    en_pool=sum(any(set(map(tuple,grp))<=pool[g['claim_id']] for grp in g['evidence_groups']) for g in ver)
    limites=dict(n=len(ver),grupo_con_paginas_en_indice=en_indice,grupo_en_pool_R3=en_pool)
    (OUT/'diagnostico_final.json').write_text(json.dumps(dict(sistemas=res,recuperacion=recuperacion,limites=limites),indent=2)+'\n')
    (CONF/'metricas.json').write_text(json.dumps(conf,indent=2)+'\n')


if __name__=='__main__':
    ejecutar()
