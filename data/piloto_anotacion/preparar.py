"""Construye un piloto ciego y busca títulos candidatos en un fragmento de enwiki."""
import bz2
import csv
import hashlib
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
import argparse

SNAPSHOT = "enwiki-2026-10-01"
HASH_PREFIJO = "d102464d6ed3682dbac2e11224e1c857fa8a78c2bbf601d527b50eb5fc60024a"


def normalizar(texto):
    """Devuelve el texto normalizado con la misma regla usada al separar FEVER."""
    return " ".join(unicodedata.normalize("NFKC", texto).casefold().split())


def muestra(raiz):
    """Devuelve diez claims por estrato histórico, excluyendo textos e IDs reservados."""
    splits = json.loads((raiz / "manifests/fever_splits.json").read_text())
    reservados = set().union(*splits.values())
    datos = raiz / "data/raw/fever"
    with (datos / "train.jsonl").open() as archivo:
        vistos = {normalizar(json.loads(linea)["claim"]) for linea in archivo}
    with (datos / "shared_task_dev.jsonl").open() as archivo:
        desarrollo = sorted(map(json.loads, archivo), key=lambda x: x["id"])
    vistos.update(normalizar(x["claim"]) for x in desarrollo if x["id"] in reservados)
    estratos = defaultdict(list)
    for fila in desarrollo:
        clave = normalizar(fila["claim"])
        if fila["id"] not in reservados and clave not in vistos:
            estratos[fila["label"]].append(fila)
        vistos.add(clave)
    def orden(fila):
        """Devuelve una clave pseudoaleatoria determinista por ID."""
        return hashlib.sha256(f'piloto-42-{fila["id"]}'.encode()).digest()
    elegidas = [x for grupo in estratos.values() for x in sorted(grupo,key=orden)[:10]]
    assert len(elegidas) == 30
    return sorted(elegidas,key=orden)


def paginas(prefijo):
    """Lee páginas XML completas de un prefijo bz2 identificado por SHA-256."""
    datos = prefijo.read_bytes()
    if hashlib.sha256(datos).hexdigest() != HASH_PREFIJO:
        raise ValueError("El fragmento difiere del usado en T04.")
    xml = bz2.BZ2Decompressor().decompress(datos)
    for pagina in re.findall(rb"<page>(.*?)</page>",xml,re.S):
        elem = ET.fromstring(b"<page>"+pagina+b"</page>")
        if elem.findtext("ns") == "0":
            yield elem.findtext("title"), int(elem.findtext("id")), int(elem.findtext("revision/id")), elem.findtext("revision/text") or ""


def candidatos(claims, prefijo):
    """Busca títulos literales en cada claim y devuelve pasajes de inspección."""
    resultados = []
    for titulo, pagina, revision, texto in paginas(prefijo):
        if len(titulo) < 3:
            continue
        patron = re.compile(r"(?<!\w)"+re.escape(titulo)+r"(?!\w)",re.I)
        for fila in claims:
            if patron.search(fila["claim"]):
                partes = re.split(r"(?<=[.!?])\s+|\n+",texto)
                pasajes = [s for s in partes if len(s)>40 and not s.lstrip().startswith(("{","|","*","#","="))]
                resultados.append(dict(claim_id=fila["id"],snapshot_id=SNAPSHOT,page_id=pagina,revision_id=revision,title=titulo,pasajes=pasajes[:3]))
    return resultados


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefijo",type=Path)
    args = parser.parse_args()
    carpeta = Path(__file__).resolve().parent
    filas = muestra(carpeta.parents[1])
    with (carpeta/"claims.csv").open("w",newline="") as salida:
        tabla = csv.writer(salida)
        tabla.writerow(["claim_id","claim","split","snapshot_id"])
        tabla.writerows((f["id"],f["claim"],"pilot",SNAPSHOT) for f in filas)
    matches = candidatos(filas,args.prefijo)
    (carpeta/"candidatos.jsonl").write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in matches))
    print("Claims:",len(filas),"páginas:",sum(1 for _ in paginas(args.prefijo)),"coincidencias:",len(matches))
