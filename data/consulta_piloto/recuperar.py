"""Recupera wikitext histórico para consulta independiente de los índices."""

import gzip
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
TITULOS = {
    122910: ["The Sex Factor", "XHamster"],
    130576: ["Bruce Shand"],
    100233: ["The Fame"],
    45226: ["Harold Macmillan"],
    141328: ["Reign Over Me"],
    69716: ["Rupert Murdoch", "Fox News"],
    72890: ["John McEnroe", "Tatum O'Neal"],
    62048: ["Michigan"],
    211803: ["Brick (film)"],
    133680: ["State of Palestine"],
    4555: ["The Catcher in the Rye"],
    15834: ["Shane Black"],
    16581: ["Hindu Kush"],
    54136: ["Birmingham"],
    46666: ["Gin"],
    110961: ["Eva Green"],
    185186: ["You Only Live Twice (film)", "Lewis Gilbert"],
    27777: ["Colosseum"],
    200260: ["Natural Born Killers"],
    122652: ["Brazzers"],
    120747: ["Bones (TV series)", "Hart Hanson"],
    127363: ["Colin Kaepernick"],
    53734: ["Georgians"],
    90220: ["Matt Bomer"],
    173499: ["Sancho Panza", "Don Quixote"],
    98406: ["Gin"],
    121052: ["Always (1989 film)", "Always (2011 film)"],
    118160: ["Gray Matters (film)"],
    38444: ["The dress"],
    38807: ["Lockheed Martin F-35 Lightning II"],
}
CLAVES = [
    "eight|contestants|eight women",
    "died|death",
    "digital|million",
    "British|Britain",
    "written|directed",
    "chairman|chair",
    "children|married",
    "total area|largest",
    "neo-noir|released",
    "Gaza Strip|territor",
    "innocence|symbol",
    "born",
    "highest|Tirich",
    "England|West Midlands",
    "flavour|juniper",
    "theatre|stage",
    "directed|Gilbert",
    "Rome|Italy",
    "Tarantino|screenplay",
    "Montreal|Canada",
    "cancel|final season",
    "quarterback|49ers",
    "Colchis|Iberia|ancient",
    "Matthew|born",
    "novel|Cervantes",
    "flavour|juniper",
    "released|premiere",
    "film|romantic",
    "research|scientist|investigat",
    "cost|expensive",
]
CORTE = "2026-10-01T00:00:00Z"


def consultar(titulo):
    """Busca la última revisión anterior al corte. Args: titulo, página. Returns: página y metadatos."""
    q = dict(
        action="query",
        format="json",
        formatversion=2,
        prop="revisions",
        titles=titulo,
        redirects=1,
        rvstart=CORTE,
        rvdir="older",
        rvlimit=1,
        rvprop="ids|timestamp|content|sha1",
        rvslots="main",
    )
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(
        urllib.request.Request(
            url,
            headers={
                "User-Agent": "Uniandes-FEVER-course-pilot/1.0 (academic annotation corpus)"
            },
        ),
        timeout=30,
    ) as resp:
        return json.load(resp)["query"], url


def main():
    """Guarda revisiones completas y extractos orientativos por claim en archivos locales."""
    cache = {}
    anterior = BASE / "consulta.jsonl"
    if anterior.exists():
        for linea in anterior.read_text().splitlines():
            for a in json.loads(linea)["articulos"]:
                if "file" in a:
                    registro = {
                        k: v for k, v in a.items() if k not in ("consulta", "pasajes")
                    }
                    cache[a["consulta"]] = (
                        registro,
                        gzip.decompress((BASE / a["file"]).read_bytes()).decode(),
                    )
    datos = []
    textos = BASE / "revisiones"
    textos.mkdir(exist_ok=True)
    for (i, titulos), palabras in zip(TITULOS.items(), CLAVES):
        inicio = time.monotonic()
        fichas = []
        for titulo in titulos:
            if titulo not in cache:
                try:
                    for intento in range(4):
                        time.sleep(7)
                        try:
                            query, url = consultar(titulo)
                            break
                        except urllib.error.HTTPError as ex:
                            if ex.code != 429 or intento == 3:
                                raise
                            time.sleep(
                                max(65, int(ex.headers.get("Retry-After", "65")))
                            )
                    p = query["pages"][0]
                    rev = p["revisions"][0]
                    raw = rev["slots"]["main"]["content"]
                    path = textos / f"{p['pageid']}-{rev['revid']}.txt.gz"
                    path.write_bytes(gzip.compress(raw.encode(), mtime=0))
                    registro = dict(
                        title=p["title"],
                        page_id=p["pageid"],
                        revision_id=rev["revid"],
                        revision_timestamp=rev["timestamp"],
                        url=f"https://en.wikipedia.org/w/index.php?oldid={rev['revid']}",
                        source_query=url,
                        consulta_utc=datetime.now(timezone.utc).isoformat(),
                        redirects=query.get("redirects", []),
                        file=str(path.relative_to(BASE)),
                        sha256_wikitext=hashlib.sha256(raw.encode()).hexdigest(),
                    )
                    cache[titulo] = (registro, raw)
                except Exception as e:
                    fichas.append(dict(consulta=titulo, error=str(e)))
                    continue
            registro, raw = cache[titulo]
            pasajes = []
            for m in re.finditer(r"[^\n]+", raw):
                if len(m[0]) > 45 and re.search(palabras, m[0], re.I):
                    hit = re.search(palabras, m[0], re.I).start()
                    pos = m.start() + max(0, hit - 130)
                    fin = min(m.end(), pos + 700)
                    pasajes.append(dict(inicio=pos, fin=fin, texto=raw[pos:fin]))
                if len(pasajes) >= 7:
                    break
            fichas.append(dict(consulta=titulo, **registro, pasajes=pasajes))
        datos.append(
            dict(
                claim_id=i,
                corte_utc=CORTE,
                fuente="api_historica_auxiliar",
                duracion_consulta_s=round(time.monotonic() - inicio, 3),
                articulos=fichas,
            )
        )
        (BASE / "consulta_tmp.jsonl").write_text(
            "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in datos)
        )
    (BASE / "consulta_tmp.jsonl").replace(BASE / "consulta.jsonl")
    print(len(datos), len(cache))


if __name__ == "__main__":
    main()
