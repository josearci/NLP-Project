# Predicciones previas a la apertura de las anotaciones

Cada archivo contiene 300 predicciones, en el orden de la reserva, con su partición, etiqueta, tres probabilidades y hasta cinco claves de evidencia. La fuente de afirmaciones contiene únicamente identificador, partición y texto. El runner lee las filas de candidatos y los verificadores ya entrenados. Conserva la evidencia según el orden elegido por el selector, incluso cuando el clasificador predice NOT ENOUGH INFO. M0 y M1 entregan evidencia vacía.

| Uso | Recuperador | Selector | Verificador | Archivo o patrón |
| --- | --- | --- | --- | --- |
| Candidatos al sistema clásico | R1 TF-IDF, R2 BM25 y R3 BM25 con títulos | Léxico | M2 completo | R1_lexico_M2.jsonl, R2_lexico_M2.jsonl, R3_lexico_M2.jsonl |
| Sistema moderno | R3 | BGE | M4 con orden corregido | R3_bge_M4_orden.jsonl |
| Aporte del selector y del verificador dentro del mismo pool | R2 y R3, por separado | Léxico y BGE | M2 y M4 con orden corregido | R{2,3}_{lexico,bge}_{M2,M4_orden}.jsonl |
| Comparación con supervisión común de 1.536 pares históricos | R1, R2 y R3 | Léxico en los tres y BGE en R2 y R3 | M2 equiparado, M3 GloVe y M4 con orden corregido | Archivos con sufijo M2_equiparado, M3 o M4_orden |
| Controles del texto de la afirmación | Sin recuperación | Sin selector | M0 mayoritaria y uniforme, M1 logística y Naive Bayes | M0_mayoria.jsonl, M0_uniforme.jsonl, M1_logistica.jsonl, M1_naive_bayes.jsonl |

Los tres candidatos clásicos se comparan **exclusivamente en la partición de calibración**, sobre los mismos IDs adjudicados, por FEVER adaptado. La regla de desempate del protocolo utiliza el tiempo de consulta en el mismo equipo. Para los 300 claims se midieron 8,506 s en R1, 26,730 s en R2 y 27,220 s en R3. El M4 moderno se seleccionó con 400 casos históricos. Después de fijar el clásico, se puntúa la comparación principal sobre los IDs adjudicados dentro de los 200 reservados para evaluación. El cálculo con evidencia anotada se ejecuta por separado cuando haya evidencia adjudicada. [Mediciones de recuperación](../../candidatos/mediciones_principal300.json) · [Selección histórica de M4](../../verificacion/M4_revision/README.md)

La inferencia usa los pesos y tokenizadores locales. M4 preserva la afirmación y trunca el contexto a una longitud conjunta de 256 tokens. Las probabilidades de M0 uniforme son 1/3 en cada clase y la etiqueta se sortea con la semilla 42. Para regenerar los archivos desde la raíz del proyecto:

```sh
python src/verificacion/inferencia_ciega.py
```

El [manifiesto](manifiesto.json) contiene las huellas SHA-256 de las entradas, los pesos y cada salida.
