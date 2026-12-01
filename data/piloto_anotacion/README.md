# Piloto de reanotación

claims.csv contiene 30 afirmaciones reales del desarrollo público de FEVER. Se excluyeron los IDs y textos de las particiones congeladas, además de duplicados normalizados. Se eligieron diez por etiqueta histórica ordenando cada estrato por SHA-256 de «piloto-42-ID». Los revisores reciben únicamente ID, texto, split y snapshot.

Para regenerar, descargar el prefijo descrito en [el piloto de recursos](../../artifacts/piloto/README.md) y ejecutar desde la raíz:

```sh
python3 data/piloto_anotacion/preparar.py /ruta/al/prefijo.bz2
```

El prefijo de 4 MiB contiene 292 páginas completas del espacio principal. La búsqueda local por títulos de al menos tres caracteres encontró una coincidencia, Aircraft (revisión 1377006551), para la afirmación 38807. candidatos.jsonl incluye tres pasajes de inspección extraídos del wikitext mediante puntuación y saltos de línea. Los identificadores definitivos de oración requieren el segmentador versionado de T05. El corpus disponible cubre solamente el inicio del primer fragmento. Para resolver estos casos hace falta el índice del corpus acordado y búsqueda por entidades y alias. Los 30 casos siguen pendientes de etiquetar.

## Ampliación de búsqueda para la revisión de Astra

Se repitió la descarga del mismo archivo con rango 0–67108863 y límite de 67108864 bytes. El SHA-256 del prefijo de 64 MiB es 09a2e4497ec1c71da5b30b453561b0455ea3ec2260be01f8bcabaa78371c4ed5. Se buscaron menciones de entidades en el texto de los artículos. Para reconstruir los tres pasajes elegidos:

```sh
python3 data/piloto_anotacion/localizar_pasajes.py /ruta/al/prefijo64.bz2
```

[Pasajes para revisión](pasajes_revisables.jsonl) contiene candidatos para los claims 27777 y 54136, con título, revisión exacta, enlace permanente y offsets Unicode [inicio, fin) en el wikitext decodificado desde XML. Los offsets permiten verificar literalmente el pasaje mientras T05 define los IDs definitivos del segmentador. Se conserva también un pasaje procedente de la descripción corta de Balsall Heath, que debe evaluarse de acuerdo con la política definitiva de extracción de plantillas. Fuente: colaboradores de Wikipedia en inglés, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). No se asignaron etiquetas.
