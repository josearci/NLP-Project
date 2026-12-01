"""Indexa páginas completas de los prefijos XML de Wikipedia mediante SQLite FTS5."""
import bz2
import hashlib
import json
import os
import sqlite3
import time
import xml.etree.ElementTree as ET
from pathlib import Path

CARPETA = Path(__file__).resolve().parent


def insertar_fragmento(conexion, archivo):
    """Lee páginas completas del espacio principal y guarda título y wikitext.

    Args:
        conexion: Conexión SQLite con tablas ya creadas.
        archivo: Prefijo comprimido local.

    Returns:
        Medidas del fragmento, identificadores y huella de los bytes leídos.
    """
    inicio = time.monotonic()
    dec = bz2.BZ2Decompressor()
    xml = ET.XMLPullParser(events=["start","end"])
    huella = hashlib.sha256()
    ids = []
    raiz = None
    with archivo.open("rb") as origen:
        while bloque := origen.read(65536):
            huella.update(bloque)
            xml.feed(dec.decompress(bloque))
            for evento, elem in xml.read_events():
                if raiz is None and evento=="start":
                    raiz = elem
                if evento != "end" or not elem.tag.endswith("}page"):
                    continue
                if elem.findtext("{*}ns")=="0":
                    id_pagina = int(elem.findtext("{*}id"))
                    revision = int(elem.findtext("{*}revision/{*}id"))
                    titulo = elem.findtext("{*}title")
                    texto = elem.findtext("{*}revision/{*}text") or ""
                    conexion.execute("INSERT INTO paginas VALUES(?,?,?,?)",(id_pagina,revision,titulo,texto))
                    conexion.execute("INSERT INTO paginas_fts(rowid,titulo,texto) VALUES(?,?,?)",(id_pagina,titulo,texto))
                    ids.append(id_pagina)
                raiz.clear()
    conexion.commit()
    return dict(archivo=archivo.name,bytes=archivo.stat().st_size,sha256_prefijo=huella.hexdigest(),
                paginas=len(ids),id_min=min(ids,default=None),id_max=max(ids,default=None),
                segundos=round(time.monotonic()-inicio,3))


def construir():
    """Genera el índice y manifiesto. Publica la base una vez completada."""
    firmas = (CARPETA.parents[1]/"docs/enwiki-2026-10-01.SHA256SUMS").read_text().splitlines()
    ruta = CARPETA/f"indice.{os.getpid()}.tmp"
    db = sqlite3.connect(ruta)
    db.executescript("""PRAGMA journal_mode=OFF;
        CREATE TABLE paginas(page_id INTEGER PRIMARY KEY, revision_id INTEGER NOT NULL,titulo TEXT NOT NULL,texto TEXT NOT NULL);
        CREATE VIRTUAL TABLE paginas_fts USING fts5(titulo,texto,content='paginas',content_rowid='page_id');
        CREATE INDEX titulos ON paginas(titulo COLLATE NOCASE);""")
    mediciones = []
    for linea in firmas:
        firma,nombre = linea.split()
        archivo = CARPETA/"prefijos"/nombre
        limite = time.monotonic()+145
        while not archivo.exists():
            if time.monotonic()>limite:
                raise FileNotFoundError(archivo)
            time.sleep(1)
        medicion = insertar_fragmento(db,archivo)
        medicion["sha256_archivo_completo_publicado"] = firma
        mediciones.append(medicion)
        print(nombre,medicion["paginas"],flush=True)
    assert db.execute("PRAGMA quick_check").fetchone()==("ok",)
    assert db.execute("SELECT COUNT(*) FROM paginas").fetchone()[0]==sum(x["paginas"] for x in mediciones)
    db.execute("INSERT INTO paginas_fts(paginas_fts,rank) VALUES('integrity-check',1)")
    db.commit()
    db.close()
    resultado=dict(snapshot_id="enwiki-2026-10-01",fragmentos=mediciones,
                   bytes_indice=ruta.stat().st_size)
    manifiesto = CARPETA / "manifiesto.json"
    if manifiesto.exists():
        esperado = json.loads(manifiesto.read_text())
        campos = ("archivo", "bytes", "sha256_prefijo", "paginas", "id_min", "id_max",
                  "sha256_archivo_completo_publicado")
        def identidad(registro):
            """Devuelve los campos que identifican cada fragmento de un registro.

            Args:
                registro: Manifiesto con la lista de fragmentos.

            Returns:
                Lista de tuplas, una por fragmento.
            """
            return [tuple(f[c] for c in campos) for f in registro["fragmentos"]]
        if identidad(esperado) != identidad(resultado):
            raise ValueError("El corpus reconstruido difiere de la referencia.")
        print("Manifiesto original verificado; se conservaron sus tiempos de referencia.")
    else:
        manifiesto.write_text(json.dumps(resultado, indent=2) + "\n")
    ruta.replace(CARPETA/"indice.sqlite")


if __name__=="__main__":
    construir()
