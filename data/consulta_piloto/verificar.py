"""Contrasta las referencias históricas con el índice y comprueba los extractos."""

import csv
import gzip
import hashlib
import json
import sqlite3
from pathlib import Path


def verificar():
    """Escribe una tabla por claim y página. Returns: conteos de cobertura y pasajes."""
    carpeta = Path(__file__).resolve().parent
    claims = {
        int(r["claim_id"]): r["claim"]
        for r in csv.DictReader((carpeta.parent / "piloto_anotacion/claims.csv").open())
    }
    docs = [
        json.loads(r) for r in (carpeta / "consulta.jsonl").read_text().splitlines()
    ]
    assert set(claims) == {r["claim_id"] for r in docs}
    db = sqlite3.connect(
        (carpeta.parent / "indice_piloto/indice.sqlite").as_uri() + "?mode=ro", uri=True
    )
    encontrados = set()
    verificadas = set()
    pasajes = 0
    with (carpeta / "referencias.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "claim_id",
                "claim",
                "titulo",
                "page_id",
                "revision_id",
                "fecha_revision",
                "url",
                "cotejo_con_xml_indexado",
                "pasajes",
                "consulta_s",
            ]
        )
        for r in docs:
            for a in r["articulos"]:
                if "file" not in a:
                    continue
                raw = gzip.decompress((carpeta / a["file"]).read_bytes()).decode()
                assert hashlib.sha256(raw.encode()).hexdigest() == a["sha256_wikitext"]
                for pasaje in a["pasajes"]:
                    assert raw[pasaje["inicio"] : pasaje["fin"]] == pasaje["texto"]
                    pasajes += 1
                encontrados.add(r["claim_id"])
                page = db.execute(
                    "SELECT revision_id,texto FROM paginas WHERE page_id=?",
                    (a["page_id"],),
                ).fetchone()
                cotejo = "página ausente del índice parcial"
                if page:
                    cotejo = "revisión distinta"
                    if page[0] == a["revision_id"]:
                        cotejo = "revisión coincide"
                        if page[1] == raw:
                            cotejo = "revisión y texto idénticos"
                        verificadas.add(r["claim_id"])
                w.writerow(
                    [
                        r["claim_id"],
                        claims[r["claim_id"]],
                        a["title"],
                        a["page_id"],
                        a["revision_id"],
                        a["revision_timestamp"],
                        a["url"],
                        cotejo,
                        len(a["pasajes"]),
                        r["duracion_consulta_s"],
                    ]
                )
    return {
        "claims_con_referencia": len(encontrados),
        "claims_con_revision_cotejada": len(verificadas),
        "pasajes": pasajes,
    }


if __name__ == "__main__":
    print(verificar())
