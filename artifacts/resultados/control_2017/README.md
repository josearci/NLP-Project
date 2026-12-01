# Control de Wikipedia y FEVER 2017

Tomamos las mismas 300 afirmaciones y su partición de 100/200 IDs. Recuperamos evidencia del ZIP oficial en inglés de FEVER y puntuamos las etiquetas y los grupos alternativos del desarrollo histórico con el evaluador estricto. Ambos verificadores usan exactamente los pesos congelados para 2026 y reciben las mismas cinco oraciones históricas como máximo.

| Partición de IDs | N | FEVER M2 | FEVER M4 | Macro-F1 M2 | Macro-F1 M4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Calibración | 100 | 0,430 | 0,390 | 0,534 | 0,490 |
| Evaluación | 200 | 0,350 | 0,435 | 0,501 | 0,559 |
| Total | 300 | 0,377 | 0,420 | 0,512 | 0,536 |

La recuperación recorre el corpus FEVER histórico, identifica títulos por fragmentos contiguos de la afirmación y considera un máximo de ocho páginas. Ordena las oraciones por solapamiento de términos. Las 300 afirmaciones obtuvieron algún candidato. Para generar candidatos, la búsqueda consultó el texto de la afirmación y no recibió páginas de referencia.

El sistema actualizado usa otro índice, otro recuperador y, en la variante moderna, BGE. Por tanto, las diferencias temporales observadas combinan cambios de corpus, anotación y recuperación. Los resultados de esta tabla describen los IDs preseleccionados en su totalidad. La comparación entre versiones se recalcula sobre los mismos IDs adjudicados en ambas. El resultado de la partición de calibración de 2017 queda fuera de la elección del clásico para 2026.

La [salida por clase y versión](metricas.json) incluye las huellas del corpus, las etiquetas, los pesos y las predicciones. Para regenerar desde la raíz:

```sh
python src/verificacion/control_2017.py
```
