# Recuperación y selección de evidencia

El notebook 03 produce los archivos piloto_R1, piloto_R2 y piloto_R3 con los primeros 50 IDs de página y un máximo de 100 oraciones procedentes de las primeras 20 páginas por afirmación. El campo score de esos archivos contiene similitudes coseno. Los archivos bge_piloto contienen exactamente los mismos candidatos, ordenados por el logit del cross-encoder. El coseno se conserva en lexical_score. predicted_evidence identifica las primeras cinco oraciones disponibles. Las salidas siguen el contrato de T01 y la versión de segmentación prosa-en-v1.

R1 usa TF-IDF con coseno sobre unigramas de título y wikitext, con hashing de 2²⁰ columnas. El índice R1 (217.562.009 bytes) se reconstruye con el script src/recuperacion/tfidf.py. Su primera construcción tomó 30,65 s. El archivo costo_R1 registra la última corrida, que puede reutilizar la matriz. R2 emplea SQLite FTS5 BM25, y R3 antepone coincidencias de título y resuelve redirecciones cuando hay destino indexado. Los títulos y las páginas que solo contienen redirecciones son especialmente relevantes para interpretar los candidatos de R1. Se conservaron todos los casos sin evidencia recuperada.

BGE se ejecutó con revisión 953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e en el Mac M4 Pro, con lotes de ocho y longitud máxima 256. La memoria al final del proceso y los tiempos están en costo_bge_R1_R2_R3.json. El script comparte resultados solamente para el mismo claim y la misma clave de oración. La auditoría comprueba la correspondencia con el texto original de todos los candidatos, los IDs y la igualdad de los pools. El cambio de selección entre métodos por sí solo no mide calidad. La evaluación con evidencia adjudicada se calcula mediante src/recuperacion/diagnostico.py una vez alineadas las anotaciones a oraciones.

Para ejecutar el notebook completo se requieren SciPy y NumPy en el kernel. Definir BGE_MODELO como directorio local del checkpoint fijado y, si hace falta, BGE_PYTHON como intérprete con PyTorch y Transformers. Las versiones neuronales efectivas están en la medición. La creación previa del índice léxico se describe en data/indice_piloto/README.md.

Para reproducir la corrección de R1 y los tres lotes principales desde la raíz:

```sh
python3 src/recuperacion/lote.py data/piloto_anotacion/claims.csv piloto R1_limpio
python3 src/recuperacion/lote.py data/anotaciones/principal/claims_300.csv principal300 R1_limpio R2 R3
```

Los 300 IDs y las huellas quedan en los registros según su orden y partición. La columna split únicamente identifica la partición para posteriores análisis. Los módulos de recuperación no consultan anotaciones para calcular estos candidatos.

La [auditoría del lote principal](auditoria_principal300.json) verificó en el catálogo las 44.859 oraciones distintas seleccionadas entre los tres pools. Cada fila conserva el mismo orden de IDs que la reserva y hasta cinco claves. En total, de 1.500 posiciones posibles por variante, R1 corregido entregó 1.499, R2 entregó 1.500 y R3 entregó 1.500.

El reranking de las variantes R2 y R3 principales se reproduce con el mismo checkpoint y configuración usados en el piloto:

```sh
python src/recuperacion/bge.py ruta/al/checkpoint_bge R2 R3 --claims data/anotaciones/principal/claims_300.csv --lote-datos principal300
python src/recuperacion/auditar_bge.py
```

El primer comando requiere PyTorch y Transformers en el intérprete activo. La auditoría contrasta las 300 filas por variante, la identidad y texto de todos sus candidatos, los logits finitos en orden descendente y la extracción del top cinco. Las dos salidas incluyen evidencias candidatas; las etiquetas de veredicto se calculan en el verificador.
