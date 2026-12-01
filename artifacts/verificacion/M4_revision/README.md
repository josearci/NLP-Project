# Diagnóstico del orden de entrenamiento

M4 recibió 512 ejemplos de cada clase en el primer ajuste. El muestreador conservó el orden en que se llenaban esas cuotas. Las primeras 192 filas incluían 102 SUPPORTS. En las últimas 384 ya se habían agotado todos los ejemplos de esa clase. El [conteo por bloques](orden_original.json) fue reconstruido a partir de los IDs efectivamente utilizados por el primer modelo.

Usamos los 400 IDs históricos definidos para selección en el experimento original. Para cada variante medimos el checkpoint base con cabeza de tres clases inicializada con semilla 42, entrenamos una época y evaluamos los checkpoints intermedio y final sobre esos mismos IDs. La regla fija conserva el mayor macro-F1. Primero comparamos el mismo conjunto de 1.536 ejemplos y el mismo ajuste de AdamW con tasa 0,00002 y lotes de cuatro. La modificación experimental consiste en intercalar aleatoriamente una fila por etiqueta en cada terna. Después comparamos un ajuste de 4.608 ejemplos balanceados, lote de ocho y tasa 0,00001. Esta segunda comparación cambia tres factores simultáneamente, por lo que no identifica el efecto independiente de la tasa de aprendizaje. Los ejemplos verificables preservan un grupo íntegro dentro del límite de 256 tokens en las dos variantes.

Los 1.600 casos de reporte histórico permanecieron fuera del cálculo de las decisiones y de la elección del checkpoint. El resultado adverso previo en este mismo conjunto motivó el diagnóstico del muestreador. La nueva evaluación histórica es una revisión de desarrollo. La prueba final de 2026 permanece reservada.

Desde la raíz del proyecto, el comando siguiente regenera los checkpoints adicionales y el resumen de selección en carpetas propias. Los pesos de M4 del primer ajuste permanecen disponibles en su ubicación original.

```sh
python src/verificacion/diagnosticar_m4.py ruta/a/deberta-v3-base
```

Las revisiones de pesos, dependencias y construcción de las entradas están en [la receta de los verificadores](../README.md).

## Resultados de selección y reporte

| Variante | Paso | Macro-F1 en selección (400) | Predicciones SUPPORTS / REFUTES / NEI |
| --- | ---: | ---: | --- |
| M4_orden | 0 | 0.118 | 0 / 400 / 0 |
| M4_orden | 192 | 0.729 | 225 / 76 / 99 |
| M4_orden | 384 | 0.826 | 208 / 116 / 76 |
| M4_ampliado | 0 | 0.118 | 0 / 400 / 0 |
| M4_ampliado | 288 | 0.524 | 291 / 48 / 61 |
| M4_ampliado | 576 | 0.791 | 196 / 98 / 106 |

El checkpoint elegido por macro-F1 de selección fue **M4_orden**. El siguiente cuadro incluye dos ejecuciones del checkpoint elegido, una en CPU y otra en MPS. M3, M2 equiparado y M4 con orden corregido usan las mismas 1.536 filas de entrenamiento. La evaluación complementaria en CPU se regenera con `python src/verificacion/evaluar_orden.py`.

| Verificador | Entrada | N | Exactitud | Macro-F1 |
| --- | --- | ---: | ---: | ---: |
| M3 | contexto | 1600 | 0.404 | 0.378 |
| M3 | recuperado | 1600 | 0.366 | 0.345 |
| M4 con orden corregido (CPU) | contexto | 1600 | 0.841 | 0.812 |
| M4 con orden corregido (CPU) | recuperado | 1600 | 0.489 | 0.490 |
| M4_orden (MPS) | contexto | 1600 | 0.841 | 0.812 |
| M4_orden (MPS) | recuperado | 1600 | 0.489 | 0.490 |

| Vista | Etiqueta y cobertura de candidatos | Aciertos de etiqueta / total |
| --- | --- | ---: |
| contexto | NOT ENOUGH INFO | 255/391 |
| contexto | REFUTES / grupo ausente | 175/190 |
| contexto | REFUTES / grupo en candidatos | 146/164 |
| contexto | SUPPORTS / grupo ausente | 347/387 |
| contexto | SUPPORTS / grupo en candidatos | 422/468 |
| recuperado | NOT ENOUGH INFO | 255/391 |
| recuperado | REFUTES / grupo ausente | 50/190 |
| recuperado | REFUTES / grupo en candidatos | 111/164 |
| recuperado | SUPPORTS / grupo ausente | 53/387 |
| recuperado | SUPPORTS / grupo en candidatos | 314/468 |

La cobertura de un grupo completo se estableció antes de la predicción. El conjunto de 1.600 pertenece a validación interna de 2017. Las cifras del volcado actualizado se calculan aparte en T17.
