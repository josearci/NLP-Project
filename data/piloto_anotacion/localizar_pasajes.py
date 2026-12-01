"""Reproduce los candidatos revisables del prefijo de 64 MiB del volcado."""
import argparse
import bz2
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

HUELLA = "09a2e4497ec1c71da5b30b453561b0455ea3ec2260be01f8bcabaa78371c4ed5"
CONSULTAS = {
    "British Museum": (27777, r"Segment of a decorated marble [^\n]*Colosseum[^\n]*"),
    "Concrete": (27777, r"The \[\[Colosseum\]\] in Rome was built largely of concrete\."),
    "Balsall Heath": (54136, r"Inner-city area of Birmingham, England"),
}


def extraer(ruta):
    """Localiza pasajes en las revisiones del prefijo y devuelve registros con offsets.

    Args:
        ruta: Prefijo binario oficial de 64 MiB.

    Returns:
        Registros con el pasaje y posiciones en caracteres dentro del wikitext XML.

    Raises:
        ValueError: Si el prefijo o el número de coincidencias cambia.
    """
    if hashlib.sha256(ruta.read_bytes()).hexdigest() != HUELLA:
        raise ValueError("Prefijo desconocido")
    xml = ET.XMLPullParser(events=["end"])
    bz = bz2.BZ2Decompressor()
    registros = []
    with ruta.open("rb") as archivo:
        while bloque := archivo.read(131072):
            xml.feed(bz.decompress(bloque))
            for _, elem in xml.read_events():
                if not elem.tag.endswith("}page"):
                    continue
                titulo = elem.findtext("{*}title")
                if titulo in CONSULTAS:
                    claim, patron = CONSULTAS[titulo]
                    texto = elem.findtext(".//{*}revision//{*}text")
                    for m in re.finditer(patron, texto):
                        rev = int(elem.findtext("{*}revision/{*}id"))
                        registros.append(dict(claim_id=claim,snapshot_id="enwiki-2026-10-01",
                            titulo=titulo,page_id=int(elem.findtext("{*}id")),revision_id=rev,
                            url=f"https://en.wikipedia.org/w/index.php?oldid={rev}",
                            inicio=m.start(),fin=m.end(),wikitext=m.group()))
                elem.clear()
    if len(registros) != len(CONSULTAS):
        raise ValueError("Cambió la cantidad de pasajes")
    return registros


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefijo",type=Path)
    args = parser.parse_args()
    for registro in extraer(args.prefijo):
        print(json.dumps(registro,ensure_ascii=False))
