"""Construye pistas ciegas de consulta y las resuelve en el XML local."""

import csv
import gzip
import json
import re
import sqlite3
import time
import unicodedata
import zlib
from collections import defaultdict
from pathlib import Path

from adquirir import BASE, CACHE, PROGRESO, RAIZ, normalizar

SEG = RAIZ / "src/recuperacion/lexica.py"
import importlib.util

spec = importlib.util.spec_from_file_location("segmentacion", SEG)
lexica = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lexica)

VACIAS = set(
    "the a an and or but if is are was were have has had had that there this as in the by for from of on at to had who has he she it is has not no one two three its his her with film movie song actor american united states another some only most first many an person people their they".split()
)


def titulo_historico(t):
    """Decodifica la notación de títulos de FEVER sin leer su etiqueta."""
    for a, b in [
        ("-LRB-", "("),
        ("-RRB-", ")"),
        ("-LSB-", "["),
        ("-RSB-", "]"),
        ("-COLON-", ":"),
        ("_", " "),
    ]:
        t = t.replace(a, b)
    return normalizar(t)


def pistas(muestra):
    """Genera cadenas de búsqueda a partir del claim y de títulos históricos."""
    res = {}
    for c in muestra:
        terminos = re.findall(r"[\w]+(?:['’.-][\w]+)*", c["claim"])
        k = {}
        for j in range(len(terminos)):
            for n in range(1, min(8, len(terminos) - j) + 1):
                frase = terminos[j : j + n]
                key = normalizar(" ".join(frase))
                if n == 1 and (
                    len(key) < 3 or key in VACIAS or not frase[0][0].isupper()
                ):
                    continue
                if n > 1 and not any(x[0].isupper() for x in frase):
                    continue
                peso = min(n, 5) + sum(x[0].isupper() for x in frase) / max(n, 1)
                k[key] = max(k.get(key, 0), peso)
        res[int(c["claim_id"])] = k
    with (RAIZ / "data/raw/fever/shared_task_dev.jsonl").open() as f:
        for l in f:
            h = json.loads(l)
            if h["id"] not in res:
                continue
            for g in h["evidence"]:
                for e in g:
                    if len(e) >= 3 and e[2]:
                        t = titulo_historico(e[2])
                        res[h["id"]][t] = max(6, res[h["id"]].get(t, 0))
    return res


def preparar():
    """Publica hasta ocho páginas candidatas por claim con evidencia navegable."""
    inicio = time.monotonic()
    muestra = list(
        csv.DictReader((RAIZ / "data/anotaciones/principal/claims_300.csv").open())
    )
    assert len(muestra) == len({r["claim_id"] for r in muestra}) == 300
    por_claim = pistas(muestra)
    por_titulo = defaultdict(dict)
    for i, ks in por_claim.items():
        for t, s in ks.items():
            por_titulo[t][i] = s
    bases = []
    for meta in PROGRESO.glob("*.xml.bz2.json"):
        m = json.loads(meta.read_text())
        path = CACHE / (m["fragmento"] + ".sqlite")
        if path.exists():
            db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=10)
            bases.append((db, m["fragmento"], m["sha256_verificado"]))
    # Cache independiente del piloto, ya cotejada con los hashes de fragmento.
    piloto = sqlite3.connect(":memory:")
    piloto.execute(
        "CREATE TABLE paginas(titulo_norm,titulo,page_id INTEGER PRIMARY KEY,revision_id,ts,texto)"
    )
    piloto.execute("CREATE INDEX t ON paginas(titulo_norm)")
    for f in (RAIZ / "data/consulta_piloto/xml_exacto").glob("*.bz2.json"):
        m = json.loads(f.read_text())
        if not m["sha256_verificado"]:
            continue
        for a in m["coincidencias"]:
            text = gzip.decompress((f.parent / a["archivo"]).read_bytes())
            piloto.execute(
                "INSERT OR REPLACE INTO paginas VALUES(?,?,?,?,?,?)",
                (
                    normalizar(a["title"]),
                    a["title"],
                    a["page_id"],
                    a["revision_id"],
                    a["fecha_revision"],
                    zlib.compress(text, 1),
                ),
            )
    bases.append((piloto, "piloto_validado", True))
    candidatos = defaultdict(dict)
    tabla = []
    for j, (db, fragmento, ok) in enumerate(bases):
        db.execute(
            "CREATE TEMP TABLE consulta(busqueda TEXT PRIMARY KEY) WITHOUT ROWID"
        )
        db.executemany("INSERT INTO consulta VALUES(?)", [(t,) for t in por_titulo])
        for q in (
            """SELECT c.busqueda,p.page_id,p.titulo,p.revision_id FROM consulta c CROSS JOIN paginas p WHERE p.titulo_norm=c.busqueda""",
            """SELECT c.busqueda,p.page_id,p.titulo,p.revision_id FROM consulta c CROSS JOIN paginas p WHERE p.titulo_norm>=c.busqueda||' (' AND p.titulo_norm<c.busqueda||' )'""",
        ):
            for t, pid, titulo, rid in db.execute(q):
                for cid, peso in por_titulo[t].items():
                    score = peso + 0.25 * (normalizar(titulo) == t)
                    anterior = candidatos[cid].get(pid)
                    if anterior is None or (score, ok) > (anterior[0], anterior[1]):
                        candidatos[cid][pid] = (score, ok, j, titulo, rid)
        if fragmento != "piloto_validado":
            tabla.append({"fragmento": fragmento, "verificado": ok})
    registros = []
    salidas = BASE / "articulos"
    salidas.mkdir(exist_ok=True)

    def resolver(j, pid, titulo, rid):
        """Sigue redirecciones en las bases disponibles, con máximo cuatro saltos."""
        vistos = set()
        for _ in range(5):
            if pid in vistos:
                return None
            vistos.add(pid)
            fila = (
                bases[j][0]
                .execute("SELECT ts,texto FROM paginas WHERE page_id=?", (pid,))
                .fetchone()
            )
            if not fila:
                return None
            tex = zlib.decompress(fila[1]).decode()
            red = re.match(r"^\s*#redirect\s*:?\s*\[\[([^\]|#]+)", tex, re.I)
            if not red:
                return j, pid, titulo, rid, fila[0], tex
            target = normalizar(red[1])
            for jj, (db, _, _) in enumerate(bases):
                sig = db.execute(
                    "SELECT page_id,titulo,revision_id FROM paginas WHERE titulo_norm=? ORDER BY titulo=? DESC LIMIT 1",
                    (target, red[1]),
                ).fetchone()
                if sig:
                    j, pid, titulo, rid = jj, *sig
                    break
            else:
                return None
        return None

    for c in muestra:
        cid = int(c["claim_id"])
        lista = []
        usadas = set()
        claim_tokens = set(lexica.tokens(c["claim"]))
        for pid, (s, ok, j, t, rid) in sorted(
            candidatos[cid].items(), key=lambda x: (-x[1][0], x[1][3], x[0])
        ):
            if len(lista) >= 8:
                break
            destino = resolver(j, pid, t, rid)
            if not destino:
                continue
            jj, p, t, r, ts, raw = destino
            if p in usadas:
                continue
            ss = lexica.oraciones(raw)
            if not ss:
                continue
            usadas.add(p)
            pas = sorted(
                range(len(ss)),
                key=lambda n: (-len(claim_tokens & set(lexica.tokens(ss[n]))), n),
            )[:4]
            path = salidas / f"{p}-{r}.json.gz"
            if not path.exists():
                obj = {
                    "page_id": p,
                    "revision_id": r,
                    "title": t,
                    "timestamp": ts,
                    "segmentador": lexica.SEGMENTADOR,
                    "oraciones": ss,
                }
                temp = path.with_suffix(".tmp")
                temp.write_bytes(
                    gzip.compress(json.dumps(obj, ensure_ascii=False).encode(), mtime=0)
                )
                temp.replace(path)
            lista.append(
                {
                    "page_id": p,
                    "revision_id": r,
                    "title": t,
                    "fragmento": bases[jj][1],
                    "sha256_fragmento_verificado": bases[jj][2],
                    "archivo": str(path.relative_to(BASE)),
                    "pasajes": [
                        {"sentence_key": [lexica.SNAPSHOT, p, r, n], "text": ss[n]}
                        for n in pas
                    ],
                }
            )
        registros.append(
            {
                "claim_id": cid,
                "claim": c["claim"],
                "split": c["split"],
                "paginas": lista,
            }
        )
    tmp = BASE / "candidatos.tmp"
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in registros))
    tmp.replace(BASE / "candidatos.jsonl")
    cobertura = {
        "total": len(registros),
        "con_pagina": sum(bool(r["paginas"]) for r in registros),
        "con_pagina_de_fragmento_verificado": sum(
            any(a["sha256_fragmento_verificado"] for a in r["paginas"])
            for r in registros
        ),
        "fragmentos": tabla,
        "segundos_busqueda": round(time.monotonic() - inicio, 2),
    }
    tmp = BASE / "cobertura.tmp"
    tmp.write_text(json.dumps(cobertura, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(BASE / "cobertura.json")
    for db, _, _ in bases:
        db.close()
    return cobertura


if __name__ == "__main__":
    print(json.dumps(preparar(), ensure_ascii=False))
