"""Mide la lectura del XML y la construcción de un índice léxico piloto."""
import argparse
import bz2
import json
import platform
import resource
import sqlite3
import time
import xml.etree.ElementTree as ET
from pathlib import Path


def medir(origen, destino, limite):
    """Indexa hasta limite artículos de un XML bz2 nuevo y devuelve métricas.

    Args:
        origen: Ruta al fragmento comprimido de MediaWiki.
        destino: Ruta libre para una base SQLite FTS5.
        limite: Máximo de artículos del espacio principal.

    Returns:
        Diccionario con tiempos de pared, bytes y memoria máxima del proceso.

    Raises:
        FileExistsError: Si ya existe el índice de destino.
    """
    if limite < 1:
        raise ValueError("El límite debe ser positivo.")
    destino.touch(exist_ok=False)
    inicio = time.monotonic()
    paginas = 0
    with sqlite3.connect(destino) as db, bz2.open(origen) as archivo:
        db.execute("CREATE VIRTUAL TABLE paginas USING fts5(titulo, wikitext)")
        eventos = ET.iterparse(archivo, events=("start", "end"))
        _, raiz = next(eventos)
        for evento, nodo in eventos:
            if evento != "end" or nodo.tag.split("}")[-1] != "page":
                continue
            if nodo.findtext("{*}ns") == "0":
                titulo = nodo.findtext("{*}title")
                texto = nodo.findtext(".//{*}revision//{*}text")
                if titulo and texto:
                    db.execute("INSERT INTO paginas VALUES (?,?)", (titulo, texto))
                    paginas += 1
            raiz.clear()
            if paginas >= limite:
                break
        db.commit()
        segundos = time.monotonic() - inicio
        db.execute("SELECT rowid FROM paginas WHERE paginas MATCH 'history' ORDER BY bm25(paginas) LIMIT 5").fetchall()
    db.close()
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(articulos=paginas, segundos=segundos, bytes_indice=destino.stat().st_size,
                bytes_fragmento=origen.stat().st_size, rss_max_bytes=rss if platform.system()=="Darwin" else rss*1024,
                sqlite=sqlite3.sqlite_version, plataforma=platform.platform())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origen", type=Path)
    parser.add_argument("destino", type=Path)
    parser.add_argument("--limite", type=int, default=10000)
    args = parser.parse_args()
    print(json.dumps(medir(args.origen, args.destino, args.limite), indent=2))
