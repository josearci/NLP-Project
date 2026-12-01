"""Lee los XML de enwiki en lotes y guarda una caché de consulta por título."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import time
import unicodedata
import xml.etree.ElementTree as ET
import zlib
import bz2
import re

BASE = Path(__file__).resolve().parent
RAIZ = BASE.parents[1]
MAN = RAIZ / "manifests/enwiki_archivos.json"
FUENTES = RAIZ / "data/consulta_piloto/cotejar_xml.py"
spec = importlib.util.spec_from_file_location("lector_xml", FUENTES)
lector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lector)
CACHE = BASE / "cache"
PROGRESO = BASE / "progreso"


def normalizar(titulo):
    """Normaliza espacios, subrayados, mayúsculas y Unicode para la consulta."""
    return " ".join(
        unicodedata.normalize("NFKC", titulo.replace("_", " ")).casefold().split()
    )


def adquirir(meta, origen):
    """Guarda páginas de un fragmento y verifica el flujo comprimido completo."""
    nombre = meta["nombre"]
    dbfile = CACHE / (nombre + ".sqlite")
    log = PROGRESO / (nombre + ".json")
    with (PROGRESO / (nombre + ".lock")).open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        if log.exists():
            anterior = json.loads(log.read_text())
            if (
                anterior.get("sha256_verificado")
                and anterior["sha256_oficial"] == meta["sha256"]
                and dbfile.exists()
            ):
                return
        db = sqlite3.connect(dbfile, timeout=60)
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=NORMAL")
        db.execute(
            "CREATE TABLE IF NOT EXISTS paginas(titulo_norm TEXT NOT NULL,titulo TEXT NOT NULL,page_id INTEGER PRIMARY KEY,revision_id INTEGER NOT NULL,ts TEXT,texto BLOB NOT NULL)"
        )
        db.execute("CREATE INDEX IF NOT EXISTS por_titulo ON paginas(titulo_norm)")
        dec = bz2.BZ2Decompressor()
        h = hashlib.sha256()
        inicio = time.monotonic()
        estado = dict(
            fragmento=nombre,
            sha256_oficial=meta["sha256"],
            bytes_total=meta["bytes"],
            bytes_leidos=0,
            paginas=0,
            sha256_verificado=False,
        )
        buffer = b""
        ultimo = 0
        try:
            prefijo = RAIZ / "data/indice_piloto/prefijos" / nombre
            for chunk in lector.bloques(origen + nombre, meta["bytes"], prefijo):
                h.update(chunk)
                estado["bytes_leidos"] += len(chunk)
                if dec.eof:
                    dec = bz2.BZ2Decompressor()
                buffer += dec.decompress(chunk)
                while dec.eof and dec.unused_data:
                    sobrante = dec.unused_data
                    dec = bz2.BZ2Decompressor()
                    buffer += dec.decompress(sobrante)
                partes = buffer.split(b"</page>")
                buffer = partes.pop()
                lote = []
                for pieza in partes:
                    i = pieza.find(b"<page>")
                    if i < 0 or not re.search(rb"<ns>0</ns>", pieza[i : i + 16384]):
                        continue
                    elem = ET.fromstring(pieza[i:] + b"</page>")
                    if elem.findtext("ns") != "0":
                        continue
                    titulo = elem.findtext("title")
                    pid = int(elem.findtext("id"))
                    rid = int(elem.findtext("revision/id"))
                    texto = elem.findtext("revision/text") or ""
                    lote.append(
                        (
                            normalizar(titulo),
                            titulo,
                            pid,
                            rid,
                            elem.findtext("revision/timestamp"),
                            zlib.compress(texto.encode(), 1),
                        )
                    )
                if lote:
                    db.executemany(
                        "INSERT OR REPLACE INTO paginas VALUES(?,?,?,?,?,?)", lote
                    )
                    estado["paginas"] += len(lote)
                if estado["bytes_leidos"] - ultimo >= 8 * 1024 * 1024:
                    ultimo = estado["bytes_leidos"]
                    db.commit()
                    estado["segundos"] = round(time.monotonic() - inicio, 1)
                    lector.guardar(log, estado)
            if (
                not dec.eof
                or h.hexdigest() != meta["sha256"]
                or estado["bytes_leidos"] != meta["bytes"]
            ):
                raise ValueError("La integridad del archivo no coincide con la fuente")
            db.commit()
            assert db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
            estado["sha256_verificado"] = True
        except Exception as exc:
            estado["error"] = str(exc)
            raise
        finally:
            db.close()
            estado["segundos"] = round(time.monotonic() - inicio, 1)
            lector.guardar(log, estado)


def main():
    """Procesa los fragmentos pendientes con un límite explícito de lectores."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--lectores", type=int, default=3)
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True)
    PROGRESO.mkdir(exist_ok=True)
    man = json.loads(MAN.read_text())
    archivos = sorted(
        man["archivos"], key=lambda a: int(re.search(r"-p(\d+)p", a["nombre"])[1])
    )
    with ThreadPoolExecutor(max_workers=args.lectores) as pool:
        tareas = [pool.submit(adquirir, a, man["origen"]) for a in archivos]
        for t in tareas:
            t.result()


if __name__ == "__main__":
    main()
