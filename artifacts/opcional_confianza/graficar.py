"""Traza la curva de riesgo selectivo sobre las afirmaciones adjudicadas."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

base=Path(__file__).resolve().parent
datos=json.loads((base/'metricas.json').read_text())
fig,ax=plt.subplots(figsize=(6.2,3.8),layout='constrained')
for k,et,c,marca in [('R3_lexico_M2','Clásico','#175274','o'),('R3_bge_M4_orden','Moderno','#a34a24','s')]:
    puntos=datos[k]['evaluation']['curva']
    ax.plot([p['cobertura'] for p in puntos],[p['riesgo'] for p in puntos],label=et,
            marker=marca,color=c,linewidth=1.8,markersize=4)
ax.set(xlabel='Proporción de afirmaciones conservadas',ylabel='Error entre veredictos emitidos',ylim=(0,1))
ax.xaxis.set_major_formatter(PercentFormatter(1))
ax.yaxis.set_major_formatter(PercentFormatter(1))
ax.grid(axis='y',alpha=.22)
ax.legend(frameon=False)
fig.savefig(base/'riesgo_cobertura.pdf')
