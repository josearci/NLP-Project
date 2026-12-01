# Verificadores históricos

Las corridas de esta carpeta usan afirmaciones del archivo histórico FEVER de entrenamiento. Las divisiones internas están fijadas en `manifests/fever_splits.json`. Los IDs oficiales de desarrollo reservados para calibración y evaluación de 2026 permanecen fuera de estos experimentos.

## Pares de afirmación y evidencia

El ZIP histórico íntegro pesa 1.713.485.474 bytes. El SHA-256 calculado coincide con la huella publicada en el registro histórico de la distribución. Se verificaron los CRC de todos sus miembros antes de usarlo. La licencia incluida en el archivo está en `pares/LICENSE-FEVER.html`. Las referencias de cada oración conservan el título FEVER y el número de línea del volcado de 2017. [Fuente oficial](https://fever.ai/dataset/fever.html) · [Registro de distribución](https://huggingface.co/datasets/fever/fever/commit/02b9d33b9f87c3da3d539258b3a67d4853a22e60)

Con semilla 42 se eligieron 18.000 afirmaciones del entrenamiento interno y 2.000 de validación. El selector de contexto histórico compara fragmentos consecutivos del claim con títulos normalizados. Toma hasta ocho páginas y ordena sus oraciones por similitud de Jaccard, con desempate por orden de página y oración. El barrido del ZIP conserva temporalmente los títulos candidatos y las páginas necesarias para reconstruir el oro. La función de recuperación recibe únicamente el texto del claim y consulta títulos coincidentes. Esta recuperación por título permite construir contextos verificables para M2 y M4. La comparación central de R1–R3 y BGE se evalúa en T11/T17.

Generamos dos vistas de las entradas. La vista recuperada contiene hasta cinco oraciones candidatas. En la vista de referencia, para SUPPORTS y REFUTES se sitúa primero un grupo gold completo y se completa con candidatos recuperados. Si se recuperó un grupo completo, se utiliza ese grupo. Para NEI se usa la propia vista recuperada. Esta construcción permite que las tres clases tengan entradas de longitud comparable, aunque el orden del oro y la distribución de los contextos todavía pueden brindar pistas. El evaluador histórico conserva también las filas sin candidatos o con evidencia incompleta.

El entrenamiento de M2 omite filas verificables sin un grupo íntegro y filas NEI sin contexto recuperado. Se admitieron 17.853 de 18.000 filas. En 6.613 casos verificables se recuperó un grupo íntegro. El manifiesto informa las cantidades por etiqueta. M4 añade un control de longitud que exige que la afirmación más el grupo íntegro quepan en 256 tokens. Se eligen 512 ejemplos por clase para una primera corrida realizable en el equipo local. Estos tamaños corresponden a una decisión de cómputo del proyecto. Las probabilidades de M4 pueden reflejar el balance de entrenamiento.

## Modelos y evaluación

M0 y M1 usan todas las afirmaciones de la partición de entrenamiento. M2 combina TF-IDF de las dos entradas con coseno, cobertura léxica y de título, marcas de negación y coincidencia de cifras. M4 ajusta DeBERTa-v3-base con tres salidas y tasa 0,00002. Se fija semilla 42, una época, lotes de cuatro y AdamW. Se comparan los pasos 192 y 384 por macro-F1 sobre 400 casos de selección de la validación interna. Los 1.600 restantes permiten comparar los métodos sobre IDs idénticos. La carpeta `M2_equiparado` corresponde a una segunda regresión logística entrenada con exactamente los 1.536 ejemplos de M4. Esta variante permite medir el efecto del modelo con un conjunto común de entrenamiento. La condición recuperada mide la clasificación cuando cambia el contexto. El FEVER adaptado de 2026 requiere sus anotaciones y el sistema completo.

## Reproducir

Desde la raíz, usando las revisiones de [las fuentes](../../docs/fuentes.md), la ruta al checkpoint base descargado y el entorno de cada modelo:

```sh
python src/verificacion/pares.py
python src/verificacion/controles.py
python src/verificacion/con_evidencia.py
python src/verificacion/deberta.py ruta/a/deberta-v3-base
python src/verificacion/comparar.py
```

El registro de M0/M1 contiene las versiones de scikit-learn, NumPy y SciPy utilizadas por los modelos clásicos. Para M4 se usó Python 3.12, torch 2.15.0, transformers 4.57.6, sentencepiece 0.2.3, protobuf 6.33.6, NumPy 2.4.6 y scikit-learn 1.6.1. El cargador identifica automáticamente MPS. En CPU la duración es distinta. Los checkpoints y los tokenizadores se guardan en `models/`. Cada fila de predicción incluye el identificador histórico, el del modelo, las claves de evidencia y las probabilidades de las tres clases.

## Resultados sobre los 1.600 casos comunes

| Modelo | Entrada | Exactitud | Macro-F1 |
| --- | --- | ---: | ---: |
| M0_mayoria | solo_claim | 0.534 | 0.232 |
| M0_uniforme | solo_claim | 0.343 | 0.331 |
| M1_logistica | solo_claim | 0.258 | 0.301 |
| M1_naive_bayes | solo_claim | 0.176 | 0.192 |
| M2 | contexto | 0.551 | 0.516 |
| M2 | recuperado | 0.431 | 0.422 |
| M2_equiparado | contexto | 0.546 | 0.523 |
| M2_equiparado | recuperado | 0.458 | 0.454 |
| M4 | contexto | 0.534 | 0.232 |
| M4 | recuperado | 0.534 | 0.232 |

El M4 seleccionado correspondió al paso 192. Predijo SUPPORTS en los 1.600 casos de ambas vistas, incluidos 354 REFUTES y 391 NEI. Al restaurar el checkpoint en CPU, ocho casos dieron las mismas clases que en Metal y una diferencia máxima de 1,2 × 10⁻⁷ en probabilidad. El ajuste y las dos inferencias duraron 207,7 segundos en este Mac. Esta corrida pequeña obtuvo un resultado adverso. La comparación que evalúa el impacto temporal requiere ejecutar los modelos congelados sobre el conjunto común reanotado.

## Ajustes revisados y ablación GloVe

El ajuste seleccionado fue **M4_orden**. Alcanzó un macro-F1 de 0,812 con contexto de referencia y 0,490 con evidencia recuperada en 1.600 afirmaciones históricas. El [diagnóstico de M4](M4_revision/README.md) describe el orden de las etiquetas y ambas corridas adicionales. Los [pesos y el tokenizador seleccionados](../../models/M4_orden/README.md) se pueden restaurar desde disco. La [ablación M3](M3/README.md) usa las mismas 1.536 filas de supervisión que M2 equiparado y M4 con orden corregido.
