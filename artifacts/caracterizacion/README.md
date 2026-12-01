# Caracterización del corpus de recuperación y cambios observados

El índice incluye 121.891 páginas del espacio principal de la exportación enwiki del 1 de octubre de 2026. De ellas, 71.854 son redirecciones y 50.037 son artículos sin redirección. El segmentador prosa-en-v1 conserva 1.398.135 oraciones en 47.442 artículos. En 2.595 artículos faltan oraciones que cumplan las reglas del segmentador. La mediana es de 10 oraciones y el percentil 95 es 116 entre los 50.037 artículos, incluidos los que tienen cero. Otras 26 páginas marcadas como redirección contienen 47 oraciones residuales que también admite la versión prosa-en-v1. El catálogo completo cubre 47.468 páginas y 1.398.182 oraciones. Se conservaron 667.692.122 bytes UTF-8 de wikitext en una base SQLite de 1.008.824.320 bytes. Los prefijos suman 369.098.752 bytes de los 46.611.684.453 bytes comprimidos del volcado. La proporción de bytes (0,79 %) no estima la proporción de artículos o de conocimiento cubierto.

Entre los 30 claims piloto, los 20 verificables en FEVER 2017 citaban 20 títulos históricos distintos. Ninguno apareció bajo el mismo título normalizado en la muestra indexada de 2026. La consulta cotejó escapes de FEVER y usó equivalencia de mayúsculas. Cambios de título, redirecciones no capturadas y páginas ubicadas fuera de los prefijos afectan esta medida. Otra página indexada podría sustentar la misma afirmación.

Para estudiar el cambio textual se usaron por separado las revisiones dirigidas obtenidas del XML completo para anotación. La comparación conserva cada oración gold de 2017 y busca el mismo texto (palabras normalizadas y escapes FEVER) entre las oraciones del artículo en 2026. En el piloto hubo 28 referencias históricas únicas (título y número de oración). Para 26 se obtuvo la revisión 2026 del título correspondiente. Una oración coincidió tras normalizar y 25 tuvieron otra redacción o segmentación. Dos referencias quedaron sin revisión dirigida del mismo título. La falta de coincidencia puede provenir de redacción, segmentación o extracción. Los casos de Birmingham y Brazzers ilustran reformulaciones: cambió la redacción sobre la ubicación de Birmingham, mientras que el artículo de Brazzers conservó Montreal como sede y añadió información sobre el domicilio legal. La etiqueta de una afirmación requiere examinar el significado.

[Mediciones](corpus.json) · [Cobertura por título](paginas_gold_piloto.json) · [Diferencias por oración](cambio_oraciones_piloto.jsonl)

Para repetir, ejecutar desde la raíz:

```sh
python3 data/processed/fever/caracterizar.py
python3 data/processed/fever/comparar_piloto.py
```

El catálogo persistente catalogo_prosa_v1.jsonl.gz contiene una fila JSON por página con prosa elegible: [page_id, revision_id, título, lista de oraciones]. La posición desde cero en la lista es el sentence_id. El snapshot es enwiki-2026-10-01. Los textos reconstruyen las claves de los candidatos y pueden reutilizarse en anotación y evaluación.

La comparación usa el corpus histórico completo de FEVER, con datos originales y licencia en data/raw/fever/wiki-pages.zip. La tabla de cambios conserva la oración histórica y referencias a las revisiones 2026 seleccionadas. Los títulos cotejados dirigidamente se usaron solo para adjudicación y auditoría textual. Los candidatos de los 300 provienen de la muestra de prefijos.
