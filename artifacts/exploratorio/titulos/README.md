# Exploratorio: recuperación por título sobre la exportación completa (R4)

**Este análisis es posterior a la congelación y no reemplaza la comparación principal.** `freeze.json`, el manifiesto de predicciones ciegas y `metricas_finales.json` no cambian. Se usan los mismos 300 IDs, las mismas anotaciones adjudicadas y los mismos verificadores (M2 y M4_orden), sin reentrenar ni ajustar parámetros sobre el gold.

## Motivación

El diagnóstico final mostró que solo 6 de los 140 grupos de evidencia verificables de evaluación tenían sus páginas en el índice de prefijos. La pregunta de este análisis es cuánto del error se debe a esa cobertura.

## Qué cambia

R4 aplica la misma regla de títulos de R3 (n-gramas de hasta ocho palabras y redirecciones), pero sobre **todas** las páginas del espacio principal de enwiki 2026-10-01: 19.304.708 páginas, de las cuales 7.246.296 son artículos. Además, para n-gramas en mayúscula agrega hasta tres variantes con desambiguador, como `Philomena (film)`. El presupuesto de 20 páginas se completa con la lista original de R3. El resto no cambia: selector léxico de 100 oraciones, BGE para el top 5 y verificador.

## Resultados (FEVER estricto, casos adjudicados)

| Partición | Sistema | Aciertos | FEVER | SUPPORTS | REFUTES | NEI |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Evaluación (167) | R3_lexico_M2 (clásico congelado) | 7 | 4,2 % | 3/67 | 0/73 | 4/27 |
| | R4_lexico_M2 | 37 | 22,2 % | 20/67 | 9/73 | 8/27 |
| | R3_bge_M4_orden (moderno congelado) | 22 | 13,2 % | 4/67 | 0/73 | 18/27 |
| | **R4_bge_M4_orden** | **72** | **43,1 %** | 34/67 | 29/73 | 9/27 |
| Calibración (88) | R3_bge_M4_orden | 16 | 18,2 % | 0/36 | 0/27 | 16/25 |
| | R4_bge_M4_orden | 40 | 45,5 % | 22/36 | 8/27 | 10/25 |

Diferencias pareadas en evaluación, con 10.000 réplicas bootstrap y semilla 42:

- R4_bge_M4_orden − R3_bge_M4_orden: **+29,9 pp** (IC 95 %: 21,0 a 38,3). Hay 62 casos que solo resuelve R4 y 12 que solo resuelve R3.
- R4_lexico_M2 − R3_lexico_M2: **+18,0 pp** (IC 95 %: 12,0 a 24,6).

Embudo de recuperación en evaluación (140 casos verificables; un grupo cuenta si queda completo):

| Etapa | R3 | R4 |
| --- | ---: | ---: |
| Páginas del grupo en el índice | 6 | 140 |
| Páginas del grupo entre las 20 recuperadas | 6 | 109 |
| Grupo dentro del pool de 100 oraciones | 6 | 88 |
| Grupo en el top 5 de BGE | 5 | 78 |

## Lectura

- La cobertura del índice explicaba la mayor parte del error. Con el corpus completo, el moderno pasa de 4 a 63 aciertos entre los 140 casos verificables.
- Los aciertos NEI bajan de 18 a 9: con más evidencia disponible, M4 se abstiene menos. Parte del puntaje congelado venía de abstenerse sin evidencia.
- Las pérdidas restantes se concentran en la selección de páginas (31 grupos fuera de las 20 páginas), en el preselector léxico (21 grupos fuera de las 100 oraciones) y en el verificador (78 grupos en el top 5, pero 63 aciertos SUPPORTS/REFUTES).

## Límites

- R4 se diseñó después de ver el diagnóstico de cobertura. No se ajustó sobre el gold, pero es una sola corrida exploratoria y no tiene el respaldo de la reserva ciega.
- La anotación buscó evidencia en páginas localizables por título. Eso puede favorecer a un recuperador por título frente a uno que no usa títulos.
- Los 33 casos pendientes de evaluación y los 12 de calibración siguen excluidos del denominador.

## Control de dispositivo

BGE y M4_orden se ejecutaron en una RTX 3080 Ti (CUDA 13.2) en lugar del Mac M4 Pro. Para medir la deriva, se repitió el pool R3 congelado. Las 300 etiquetas y las 300 listas de evidencia coinciden con `R3_bge_M4_orden` (archivo `R3_bge_M4_orden_cuda.jsonl`).

## Costos

Descarga de 46,6 GB, verificada contra `docs/enwiki-2026-10-01.SHA256SUMS`. El índice completo tarda unos 17 min con 19 procesos y ocupa 31,3 GB. La recuperación R4 tarda 17,5 s para los 300 claims. BGE tarda 157 s para los dos pools (R4 y el control R3), con 30.000 pares cada uno.

## Reproducción

Se necesitan unos 80 GB libres. El primer comando descarga los 19 archivos completos del volcado en `data/raw/enwiki` y verifica sus huellas. El resto de las entradas (candidatos de R3, pesos de M2 y M4_orden, afirmaciones y anotaciones) viene en `datos.zip`.

```sh
python deliverables/recursos.py enwiki     # 19 archivos, 46,6 GB, con SHA-256 verificado
python deliverables/recursos.py bge
python src/exploratorio/indice_completo.py data/raw/enwiki indice_completo.sqlite
python src/exploratorio/titulos.py indice_completo.sqlite models/base/bge
```

Archivos generados: `principal300_R4.jsonl` (pool léxico), `bge_principal300_R4.jsonl` (reordenado), `R4_lexico_M2.jsonl`, `R4_bge_M4_orden.jsonl`, el control CUDA y `metricas.json`.
