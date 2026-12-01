"""Indexa por título todas las páginas del espacio principal de la exportación completa.

A diferencia de data/indice_piloto, no usa prefijos: lee los 19 archivos enteros.
Guarda título, identificadores, destino de redirección y wikitext comprimido con
zlib. No construye FTS5; solo admite búsqueda por título (análisis exploratorio).

Uso: python src/exploratorio/indice_completo.py CARPETA_DUMP SALIDA.sqlite
"""
import bz2
import sqlite3
import sys
import time
import xml.etree.ElementTree as ET
import zlib
from multiprocessing import Pool
from pathlib import Path

REDIRECCION = "{*}redirect"


def base_titulo(titulo):
    """Quita el desambiguador final, p. ej. 'Philomena (film)' -> 'Philomena'."""
    return titulo.rsplit(" (", 1)[0] if titulo.endswith(")") and " (" in titulo else titulo


def fragmento(args):
    """Vuelca un archivo bz2 completo a una base SQLite propia.

    Args:
        args: Tupla (archivo .xml.bz2, ruta de la base parcial).

    Returns:
        Nombre del archivo, páginas guardadas y segundos.
    """
    archivo, destino = args
    inicio = time.monotonic()
    destino.unlink(missing_ok=True)
    db = sqlite3.connect(destino)
    db.executescript("""PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE paginas(page_id INTEGER PRIMARY KEY, revision_id INTEGER NOT NULL,
            titulo TEXT NOT NULL, base TEXT NOT NULL, redirige TEXT, texto BLOB);""")
    n = 0
    raiz = None
    # bz2.open admite archivos multistream; ET.iterparse lee en flujo.
    # Un error se propaga y aborta construir(); el finally solo cierra la base.
    try:
        with bz2.open(archivo, "rb") as origen:
            for evento, elem in ET.iterparse(origen, events=("start", "end")):
                if raiz is None:
                    raiz = elem
                if evento != "end" or not elem.tag.endswith("}page"):
                    continue
                if elem.findtext("{*}ns") == "0":
                    titulo = elem.findtext("{*}title")
                    red = elem.find(REDIRECCION)
                    destino_red = red.get("title") if red is not None else None
                    texto = elem.findtext("{*}revision/{*}text") or ""
                    db.execute("INSERT INTO paginas VALUES(?,?,?,?,?,?)",
                               (int(elem.findtext("{*}id")), int(elem.findtext("{*}revision/{*}id")),
                                titulo, base_titulo(titulo), destino_red,
                                None if destino_red else zlib.compress(texto.encode(), 6)))
                    n += 1
                    if n % 200_000 == 0:
                        db.commit()
                raiz.clear()
    finally:
        db.commit()
        db.close()
    return archivo.name, n, round(time.monotonic() - inicio, 1)


def construir(carpeta, salida):
    """Procesa los 19 archivos en paralelo y los une en una sola base indexada."""
    archivos = sorted(carpeta.glob("enwiki-2026-10-01-p*.xml.bz2"))
    assert len(archivos) == 19, len(archivos)
    partes = [(a, salida.parent / f"parte_{i:02d}.sqlite") for i, a in enumerate(archivos)]
    with Pool(len(partes)) as pool:
        for nombre, n, seg in pool.imap_unordered(fragmento, partes):
            print(nombre, n, seg, flush=True)
    tmp = salida.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.executescript("""PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE paginas(page_id INTEGER PRIMARY KEY, revision_id INTEGER NOT NULL,
            titulo TEXT NOT NULL, base TEXT NOT NULL, redirige TEXT, texto BLOB);""")
    for _, parte in partes:
        db.execute("ATTACH ? AS p", (str(parte),))
        db.execute("INSERT INTO paginas SELECT * FROM p.paginas")
        db.commit()
        db.execute("DETACH p")
    db.executescript("""CREATE INDEX titulo ON paginas(titulo COLLATE NOCASE);
        CREATE INDEX base ON paginas(base COLLATE NOCASE);""")
    total = db.execute("SELECT COUNT(*), SUM(redirige IS NULL) FROM paginas").fetchone()
    db.close()
    tmp.replace(salida)
    for _, parte in partes:
        parte.unlink()
    print("total paginas, articulos:", total)


if __name__ == "__main__":
    construir(Path(sys.argv[1]), Path(sys.argv[2]))
