"""Coteja páginas seleccionadas con la exportación oficial sin crear índices ni guardar fragmentos completos."""

import argparse
import bz2
import csv
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import re
import time
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / "xml_exacto"
MANIFIESTO = BASE.parents[1] / "manifests/enwiki_archivos.json"
CHUNK = 128 * 1024


def guardar(ruta, datos):
    """Publica un punto de control JSON sin interrumpir las lecturas concurrentes.

    Args:
        ruta: Ruta del documento de destino.
        datos: Registro serializable como JSON.
    """
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(ruta)


def bloques(url, size, prefijo):
    """Emite los bytes comprimidos en el orden del archivo oficial.

    Args:
        url: Dirección del fragmento en Wikimedia.
        size: Tamaño publicado en bytes.
        prefijo: Ruta donde se busca un prefijo local ya descargado.
    Yields:
        Bloques consecutivos cuya concatenación reproduce el archivo.
    Raises:
        ValueError: La respuesta no corresponde al rango solicitado.
        IOError: La longitud descargada no coincide con la esperada.
    """
    inicio = 0
    if prefijo.is_file():
        with prefijo.open("rb") as f:
            while trozo := f.read(CHUNK):
                inicio += len(trozo)
                yield trozo
    while inicio < size:
        fin = min(size - 1, inicio + 16 * 1024 * 1024 - 1)
        for intento in range(4):
            try:
                with tempfile.NamedTemporaryFile() as cabecera:
                    proceso = subprocess.run(
                        [
                            "curl",
                            "-fsSL",
                            "--range",
                            f"{inicio}-{fin}",
                            "--max-time",
                            "120",
                            "--max-filesize",
                            str(fin - inicio + 1),
                            "-D",
                            cabecera.name,
                            url,
                        ],
                        check=True,
                        stdout=subprocess.PIPE,
                    )
                    if (
                        f"content-range: bytes {inicio}-{fin}/{size}"
                        not in Path(cabecera.name).read_text().lower()
                    ):
                        raise ValueError("Servidor no confirmó el rango solicitado")
                    datos = proceso.stdout
                if len(datos) != fin - inicio + 1:
                    raise IOError("Rango incompleto")
                break
            except (OSError, ValueError, subprocess.CalledProcessError):
                if intento == 3:
                    raise
                time.sleep(2**intento)
        inicio = fin + 1
        for j in range(0, len(datos), CHUNK):
            yield datos[j : j + CHUNK]


def cotejar(meta, filas, origen, solo_prefijo=False):
    """Extrae las páginas objetivo a medida que recorre el XML del fragmento.

    Args:
        meta: Nombre, tamaño y SHA-256 oficial del fragmento.
        filas: Referencias del piloto cuyo page_id pertenece al fragmento.
        origen: Directorio base de descarga de Wikimedia.
        solo_prefijo: Detiene el análisis al acabar los bytes guardados localmente.
    Raises:
        ValueError: La huella final o el final del flujo no es válido.
    """
    nombre = meta["nombre"]
    ruta = OUT / (nombre + ".json")
    refs = {int(r["page_id"]): r for r in filas}
    if ruta.exists():
        previo = json.loads(ruta.read_text())
        if (
            previo.get("sha256_verificado")
            and previo["objetivos"] == sorted(refs)
            and previo["sha256_oficial"] == meta["sha256"]
            and all(
                d["revision_api"] == int(refs[d["page_id"]]["revision_id"])
                for d in previo["coincidencias"]
            )
        ):
            return
    firmas = {
        str(pid): a["sha256_wikitext"]
        for linea in (BASE / "consulta.jsonl").read_text().splitlines()
        for a in json.loads(linea)["articulos"]
        if (pid := a.get("page_id")) in refs
    }
    prefijo = BASE.parent / "indice_piloto/prefijos" / nombre
    estado = dict(
        fragmento=nombre,
        objetivos=sorted(refs),
        bytes_esperados=meta["bytes"],
        sha256_oficial=meta["sha256"],
        sha256_verificado=False,
        coincidencias=[],
        bytes_leidos=0,
    )
    h = hashlib.sha256()
    dec = bz2.BZ2Decompressor()
    acumulado = b""
    ultimo = 0
    t = time.monotonic()
    for chunk in bloques(origen + nombre, meta["bytes"], prefijo):
        h.update(chunk)
        estado["bytes_leidos"] += len(chunk)
        if dec.eof:
            dec = bz2.BZ2Decompressor()
        acumulado += dec.decompress(chunk)
        while dec.eof and dec.unused_data:
            resto = dec.unused_data
            dec = bz2.BZ2Decompressor()
            acumulado += dec.decompress(resto)
        partes = acumulado.split(b"</page>")
        acumulado = partes.pop()
        for pieza in partes:
            comienzo = pieza.find(b"<page>")
            if comienzo < 0:
                continue
            xml = pieza[comienzo:] + b"</page>"
            idm = re.search(rb"<id>(\d+)</id>", xml)
            if not idm or (pid := int(idm[1])) not in refs:
                continue
            elem = ET.fromstring(xml)
            rid = int(elem.findtext("revision/id"))
            contenido = (elem.findtext("revision/text") or "").encode()
            firma = hashlib.sha256(contenido).hexdigest()
            archivo = OUT / f"{pid}-{rid}.txt.gz"
            archivo.write_bytes(gzip.compress(contenido, mtime=0))
            estado["coincidencias"].append(
                dict(
                    page_id=pid,
                    revision_id=rid,
                    title=elem.findtext("title"),
                    revision_api=int(refs[pid]["revision_id"]),
                    fecha_revision=elem.findtext("revision/timestamp"),
                    misma_revision=rid == int(refs[pid]["revision_id"]),
                    mismo_texto=firma == firmas[str(pid)],
                    sha256_wikitext=firma,
                    archivo=archivo.name,
                )
            )
            guardar(ruta, estado)
        if estado["bytes_leidos"] - ultimo >= 8 * 1024 * 1024:
            ultimo = estado["bytes_leidos"]
            estado["segundos"] = round(time.monotonic() - t, 1)
            guardar(ruta, estado)
        if solo_prefijo and estado["bytes_leidos"] == prefijo.stat().st_size:
            break
    if estado["bytes_leidos"] == meta["bytes"]:
        if not dec.eof or h.hexdigest() != meta["sha256"]:
            raise ValueError("Hash o fin de flujo inválido")
        estado["sha256_verificado"] = True
        estado["ausentes"] = sorted(
            set(refs) - {d["page_id"] for d in estado["coincidencias"]}
        )
    estado["segundos"] = round(time.monotonic() - t, 1)
    guardar(ruta, estado)


def main():
    """Selecciona solo fragmentos que contienen IDs de las páginas de consulta."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--limite", type=int, default=19)
    parser.add_argument("--omitir", type=int, default=0)
    parser.add_argument("--trabajadores", type=int, default=1)
    parser.add_argument("--solo-prefijos", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    man = json.loads(MANIFIESTO.read_text())
    filas = list(csv.DictReader((BASE / "referencias.csv").open()))
    relevantes = []
    for f in man["archivos"]:
        a, b = map(int, re.search(r"-p(\d+)p(\d+)\.", f["nombre"]).groups())
        candidatas = [r for r in filas if a <= int(r["page_id"]) <= b]
        if candidatas:
            relevantes.append((f, candidatas))
    seleccion = sorted(relevantes, key=lambda fc: -len(fc[1]))[
        args.omitir : args.omitir + args.limite
    ]
    with ThreadPoolExecutor(max_workers=args.trabajadores) as pool:
        tareas = [
            pool.submit(cotejar, f, c, man["origen"], args.solo_prefijos)
            for f, c in seleccion
        ]
        for tarea in tareas:
            tarea.result()


if __name__ == "__main__":
    main()
