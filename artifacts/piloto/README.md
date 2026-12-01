# Piloto de lectura e indexación

Se descargaron los bytes 0–4194303 del primer fragmento del [volcado enwiki](https://dumps.wikimedia.org/other/mediawiki_content_current/enwiki/2026-10-01/xml/bzip2/enwiki-2026-10-01-p10p1113635.xml.bz2). SHA-256 del prefijo: d102464d6ed3682dbac2e11224e1c857fa8a78c2bbf601d527b50eb5fc60024a. El manifiesto oficial contiene las huellas de los archivos completos.

Para repetir la medición desde esta carpeta, usar una ruta de destino libre:

```sh
curl -fLsS --range 0-4194303 --max-filesize 4194304 -o prefijo.bz2 https://dumps.wikimedia.org/other/mediawiki_content_current/enwiki/2026-10-01/xml/bzip2/enwiki-2026-10-01-p10p1113635.xml.bz2
python3 medir_indice.py prefijo.bz2 indice.db --limite 100
```

La medición incluye la lectura incremental del XML y la indexación de título y wikitext de las primeras 100 páginas del espacio principal en SQLite FTS5. Después se ejecutó una consulta ordenada por BM25. El tiempo excluye la descarga y la consulta. Falta medir la limpieza de wikitext, segmentación e indexación del corpus definitivo sobre lotes distribuidos en distintos fragmentos antes de extrapolar. Los resultados locales se conservan en medicion.json. Las mediciones de los modelos dependen del hardware de entrenamiento.

Hardware local observado: Apple M4 Pro, CPU de 14 núcleos, 48 GiB de memoria unificada. Al iniciar la prueba había aproximadamente 504 GiB libres en el volumen compartido. El espacio disponible varía y no representa una reserva para el proyecto.
