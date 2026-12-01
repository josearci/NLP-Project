# Piloto neuronal en el Mac M4 Pro

El reranker BGE procesó cuatro pares de texto en 0,0652 s y un paso de entrenamiento completo de DeBERTa tomó 0,2220 s. Se midió la mediana de tres repeticiones, precedidas de una de calentamiento. Se usaron Metal (MPS), memoria unificada de 48 GiB, FP32 y secuencias rellenadas a 128 tokens. Ambos procesos se ejecutaron por separado.

| Modelo y operación | Ejemplos por segundo | Memoria del driver al final del lote (GiB) | RSS máximo del proceso (GiB) |
| --- | ---: | ---: | ---: |
| BGE, inferencia de relevancia | 61,4 | 2,98 | 0,88 |
| DeBERTa, pasada hacia delante, retropropagación y actualización AdamW | 18,0 | 5,04 | 1,44 |

Las cuatro afirmaciones pertenecen a la partición interna de entrenamiento y se emparejaron con una oración anotada de 2017 que por sí sola forma un grupo de evidencia completo. Los archivos JSON registran los identificadores de afirmación, página y oración, longitudes reales, versiones y tiempos individuales. El script repite el lote para medir recursos y descarta los pesos modificados. Los tiempos excluyen lectura, tokenización y calentamiento. La memoria del driver se leyó después de sincronizar cada paso y puede omitir el máximo instantáneo. La memoria unificada impide sumar directamente RSS y memoria del driver.

Con el mismo tamaño de lote y longitud, puntuar 100 candidatos por cada una de 600 afirmaciones tomaría unos 16,3 minutos de inferencia. Una época de 121.870 ejemplos de entrenamiento tomaría 1,88 horas, calculadas como 30.468 lotes por 0,2220 segundos. Esta estimación supone una entrada por claim. Al concatenar varias oraciones de evidencia, superar 128 tokens o generar más entradas por claim conviene repetir la medición en esas condiciones. Para estimar el tiempo total habrá que sumar preparación, validación y guardado de checkpoints. El piloto se ejecutó localmente sin cargos de nube.

## Reproducción

Usar desde la raíz del proyecto un entorno Python 3.12 con torch 2.15.0, transformers 4.57.6, sentencepiece 0.2.3 y protobuf 6.33.6. Descargar los pesos y archivos de tokenización de BGE y DeBERTa con las revisiones indicadas en [fuentes](../../../docs/fuentes.md). Situar cada modelo en su propia carpeta y pasar su ruta como segundo argumento.

```sh
curl -fL --range 0-4194303 --max-filesize 4194304 https://fever.ai/download/fever/wiki-pages.zip -o wiki-pages.part
python artifacts/piloto/neural/medir.py bge ruta/al/bge wiki-pages.part artifacts/piloto/neural/bge.json
python artifacts/piloto/neural/medir.py deberta ruta/al/deberta wiki-pages.part artifacts/piloto/neural/deberta.json
```

El programa comprueba el SHA-256 del prefijo histórico y obtiene las oraciones del miembro wiki-pages/wiki-001.jsonl. Requiere el fichero oficial de entrenamiento y el manifiesto de particiones producido en T05. La medición excluye las afirmaciones reservadas para calibración y evaluación.

## Sensibilidad a la longitud física

Repetimos el piloto con los mismos cuatro ejemplos y entradas rellenadas hasta 256 tokens. El cronómetro empieza tras cargar datos al dispositivo y sincronizar Metal. Cada repetición termina con otra sincronización antes de leer el tiempo. La comprobación posterior de finitud usa una lectura escalar síncrona. Las medianas se recalcularon desde los tres tiempos registrados por combinación.

| Modelo | Longitud | Mínimo (ms/lote) | Mediana (ms/lote) | Máximo (ms/lote) | Factor frente a 128 |
| --- | ---: | ---: | ---: | ---: | ---: |
| bge | 128 | 65.0 | 65.2 | 67.0 | 1.00× |
| bge | 256 | 125.6 | 126.6 | 127.0 | 1.94× |
| deberta | 128 | 221.2 | 222.0 | 225.6 | 1.00× |
| deberta | 256 | 382.3 | 392.0 | 453.1 | 1.77× |

Los rangos describen tres observaciones sucesivas del mismo lote. Las nuevas entradas tienen más posiciones de relleno y conservan el texto original. Esta prueba mide sensibilidad al tamaño del tensor. Para reproducirla, agregar `--longitud 256` a cada comando y elegir un archivo de salida diferente.
