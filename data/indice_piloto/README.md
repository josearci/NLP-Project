# Índice piloto de Wikipedia en inglés

La regla toma un prefijo binario de cada uno de los 19 archivos de la exportación enwiki del 1 de octubre de 2026. Se conservan los primeros 64 MiB del primer archivo (el prefijo ampliado del piloto inicial) y los primeros 16 MiB de cada archivo restante. El orden sigue el [manifiesto oficial](../../docs/enwiki-2026-10-01.SHA256SUMS). Esta regla depende de la posición de las páginas en las exportaciones. No constituye muestreo aleatorio uniforme de Wikipedia.

Desde la raíz del proyecto:

```sh
python3 data/indice_piloto/descargar.py
python3 data/indice_piloto/construir.py
python3 data/indice_piloto/consultar.py '"Colosseum" AND "Rome"' --limite 3
python3 data/indice_piloto/consultar.py --pagina 4675
```

Se indexan únicamente páginas completas del espacio principal extraídas antes del corte de cada archivo. Se conservan título, page_id, revision_id y wikitext. SQLite FTS5 busca por palabras en el título y el texto y ordena los candidatos con BM25. La expresión de consulta acepta frases entre comillas y los operadores AND y OR. Para auditar una evidencia se puede recuperar el artículo completo por ID y registrar las posiciones Unicode de la cita en el wikitext. Los extractos de búsqueda aportan contexto para la revisión. La segmentación definitiva de T05 proporcionará las claves de oración para la evaluación.

El manifiesto de mediciones contiene la huella de cada prefijo descargado, la huella publicada del archivo completo, cantidad e intervalo de IDs de páginas, bytes consumidos y tiempo de indexación por fragmento. El índice persistente contiene la lista exacta de IDs y revisiones. Las redirecciones y plantillas siguen presentes como wikitext y una búsqueda infructuosa en esta muestra tiene cobertura limitada.

Fuente y atribución: colaboradores de Wikipedia en inglés, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). El historial de cada artículo puede consultarse desde https://en.wikipedia.org/w/index.php?oldid=REVISION_ID reemplazando el valor por la revisión registrada.
