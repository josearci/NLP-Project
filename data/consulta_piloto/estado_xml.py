"""Resume el cotejo exacto por claim y artículo a partir de los puntos de control."""

import csv
import gzip
import hashlib
import json
from pathlib import Path

CARPETA = Path(__file__).resolve().parent


def resumen():
    """Actualiza una tabla de cotejo y devuelve los conteos y bytes del lote."""
    grupos = [
        json.loads(p.read_text())
        for p in (CARPETA / "xml_exacto").glob("*.xml.bz2.json")
    ]
    grupos_por_id = {pid: g for g in grupos for pid in g["objetivos"]}
    comparados = {d["page_id"]: d for g in grupos for d in g["coincidencias"]}
    for d in comparados.values():
        ruta = CARPETA / "xml_exacto" / d["archivo"]
        contenido = gzip.decompress(ruta.read_bytes())
        if hashlib.sha256(contenido).hexdigest() != d["sha256_wikitext"]:
            raise ValueError(f"Texto XML guardado con hash incorrecto: {ruta.name}")
    for g in grupos:
        if g["sha256_verificado"] and g["bytes_leidos"] != g["bytes_esperados"]:
            raise ValueError(f"Longitud inconsistente: {g['fragmento']}")
    filas = list(csv.DictReader((CARPETA / "referencias.csv").open()))
    conteo = {}
    claims = {}
    tmp = CARPETA / "cotejo_completo.tmp"
    with tmp.open("w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "claim_id",
                "titulo_consulta",
                "page_id",
                "revision_api",
                "revision_xml",
                "fecha_xml",
                "estado",
                "fragmento",
                "sha256_fragmento_verificado",
                "texto_xml",
            ]
        )
        for fila in filas:
            pid = int(fila["page_id"])
            g = grupos_por_id.get(pid, {})
            d = comparados.get(pid, {})
            if d:
                estado = (
                    "coincide revisión y texto"
                    if d["misma_revision"] and d["mismo_texto"]
                    else (
                        "misma revisión, texto distinto"
                        if d["misma_revision"]
                        else "revisión distinta"
                    )
                )
            else:
                estado = (
                    "ausente del fragmento íntegro"
                    if g.get("sha256_verificado")
                    else "pendiente"
                )
            conteo[estado] = conteo.get(estado, 0) + 1
            claims.setdefault(fila["claim_id"], []).append(bool(d))
            w.writerow(
                [
                    fila["claim_id"],
                    fila["titulo"],
                    pid,
                    fila["revision_id"],
                    d.get("revision_id"),
                    d.get("fecha_revision"),
                    estado,
                    g.get("fragmento"),
                    g.get("sha256_verificado", False),
                    d.get("archivo"),
                ]
            )
    tmp.replace(CARPETA / "cotejo_completo.csv")
    return dict(
        claims_con_alguna=sum(map(any, claims.values())),
        claims_con_todas=sum(map(all, claims.values())),
        articulos_en_xml=len(comparados),
        asociaciones=conteo,
        fragmentos_ok=sum(g["sha256_verificado"] for g in grupos),
        bytes_leidos=sum(g["bytes_leidos"] for g in grupos),
        bytes_meta=sum(g["bytes_esperados"] for g in grupos),
    )


if __name__ == "__main__":
    print(json.dumps(resumen(), ensure_ascii=False, indent=2))
