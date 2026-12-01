"""Experimento exploratorio R4: recuperación por título sobre la exportación completa.

Análisis posterior a la congelación. No modifica freeze.json, el manifiesto ni las
predicciones ciegas. R4 aplica la regla de títulos de R3 (n-gramas de hasta ocho
palabras, redirecciones) sobre todas las páginas de enwiki 2026-10-01, agrega
variantes con desambiguador ('Philomena (film)') y completa el presupuesto de 20
páginas con la lista original de R3. El resto del pipeline no cambia: selector
léxico de 100 oraciones, BGE para el top 5 y los verificadores congelados M2 y M4.

Uso: python src/exploratorio/titulos.py RUTA/indice_completo.sqlite RUTA/checkpoint_bge
"""
import csv
import json
import re
import sqlite3
import sys
import time
import zlib
from pathlib import Path

import joblib
import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ROOT = Path(__file__).resolve().parents[2]
for sub in ("recuperacion", "verificacion", "evaluacion"):
    sys.path.insert(0, str(ROOT / "src" / sub))
from lexica import SEGMENTADOR, SNAPSHOT, seleccionar, tokens  # noqa: E402
from con_evidencia import ETIQUETAS, rasgos  # noqa: E402
from deberta import predecir  # noqa: E402
from inferencia_ciega import construir_filas  # noqa: E402
from scorer import strict_score  # noqa: E402

OUT = ROOT / "artifacts/exploratorio/titulos"
CAND = ROOT / "artifacts/candidatos"
PRED = ROOT / "artifacts/resultados/predicciones_ciegas"
CLAIMS = ROOT / "data/anotaciones/principal/claims_300.csv"
PAGINAS = 20
DISPOSITIVO = "cuda" if torch.cuda.is_available() else "cpu"


def fila(db, sql, args):
    """Devuelve la primera página como dict con el wikitext descomprimido."""
    r = db.execute(sql, args).fetchone()
    if r is None:
        return None
    r = dict(r)
    r["texto"] = zlib.decompress(r["texto"]).decode() if r["texto"] else ""
    return r


def por_titulo(db, titulo):
    """Busca un título exacto (sin distinguir mayúsculas) y sigue una redirección."""
    r = fila(db, "SELECT * FROM paginas WHERE titulo=? COLLATE NOCASE ORDER BY titulo=? DESC, page_id LIMIT 1",
             (titulo, titulo))
    if r and r["redirige"]:
        r = fila(db, "SELECT * FROM paginas WHERE titulo=? COLLATE NOCASE AND redirige IS NULL "
                     "ORDER BY titulo=? DESC, page_id LIMIT 1", (r["redirige"], r["redirige"]))
    return r


def paginas_r4(db, claim, previas, k=PAGINAS):
    """Ordena páginas por coincidencia de título y completa con las de R3.

    Args:
        db: Índice completo con sqlite3.Row.
        claim: Afirmación inglesa.
        previas: page_ids de R3 en su orden original.
        k: Presupuesto de páginas.

    Returns:
        Lista de dicts con page_id, revision_id, titulo y texto.
    """
    palabras = re.findall(r"[\w'-]+", claim)
    elegidas = {}

    def agregar(r):
        if r and r["page_id"] not in elegidas and len(elegidas) < k:
            elegidas[r["page_id"]] = r

    for largo in range(min(8, len(palabras)), 0, -1):
        for inicio in range(len(palabras) - largo + 1):
            titulo = " ".join(palabras[inicio:inicio + largo])
            if not tokens(titulo):
                continue
            agregar(por_titulo(db, titulo))
            # ponytail: variantes solo para n-gramas en mayúscula (entidades); tope de 3 por base.
            if titulo[0].isupper():
                for (pid,) in db.execute(
                        "SELECT page_id FROM paginas WHERE base=? COLLATE NOCASE AND titulo<>base "
                        "AND redirige IS NULL AND titulo NOT LIKE '%(disambiguation)' ORDER BY page_id LIMIT 3",
                        (titulo,)).fetchall():
                    agregar(fila(db, "SELECT * FROM paginas WHERE page_id=?", (pid,)))
    for pid in previas:
        agregar(fila(db, "SELECT * FROM paginas WHERE page_id=? AND redirige IS NULL", (pid,)))
    return list(elegidas.values())


def recuperar(db, claims, previas):
    """Genera el pool R4 en el formato de artifacts/candidatos."""
    ruta = OUT / "principal300_R4.jsonl"
    with ruta.open("w") as out:
        for c in claims:
            cid = int(c["claim_id"])
            filas = paginas_r4(db, c["claim"], previas[cid])
            sent = seleccionar(c["claim"], filas)
            out.write(json.dumps(dict(
                claim_id=cid, split=c["split"], snapshot_id=SNAPSHOT, run_id=f"principal300-R4-{SEGMENTADOR}",
                segmentador=SEGMENTADOR, page_ids=[f["page_id"] for f in filas], candidates=sent,
                predicted_evidence=[s["sentence_key"] for s in sent[:5]]), ensure_ascii=False) + "\n")
    return ruta


@torch.inference_mode()
def reordenar(entrada, salida, modelo, claims):
    """Reordena cada pool con el cross-encoder BGE y escribe el top 5 resultante."""
    tok = AutoTokenizer.from_pretrained(modelo, local_files_only=True)
    red = AutoModelForSequenceClassification.from_pretrained(modelo, local_files_only=True).eval().to(DISPOSITIVO)
    texto = {int(c["claim_id"]): c["claim"] for c in claims}
    registros = [json.loads(x) for x in entrada.read_text().splitlines()]
    pares = {(r["claim_id"], tuple(c["sentence_key"])): (texto[r["claim_id"]], c["title"] + " — " + c["text"])
             for r in registros for c in r["candidates"]}
    claves = sorted(pares, key=lambda x: len(pares[x][0]) + len(pares[x][1]))
    puntajes = {}
    for j in range(0, len(claves), 32):
        lote = claves[j:j + 32]
        x = tok([pares[c][0] for c in lote], [pares[c][1] for c in lote], padding=True, truncation=True,
                max_length=256, return_tensors="pt").to(DISPOSITIVO)
        puntajes.update(zip(lote, red(**x).logits[:, 0].float().cpu().tolist()))
    with salida.open("w") as out:
        for r in registros:
            for c in r["candidates"]:
                c["lexical_score"], c["score"] = c["score"], puntajes[r["claim_id"], tuple(c["sentence_key"])]
            r["candidates"].sort(key=lambda c: (-c["score"], c["sentence_key"]))
            r["predicted_evidence"] = [c["sentence_key"] for c in r["candidates"][:5]]
            out.write(json.dumps(r, ensure_ascii=False) + "\n")
    del red
    torch.cuda.empty_cache()
    return len(claves)


def verificar(nombre, archivo, claims, m2=None, m4=None):
    """Aplica M2 o M4_orden y guarda predicciones con el esquema de predicciones_ciegas."""
    datos = construir_filas(archivo, claims)
    if m2:
        vect, modelo = m2
        prob, clases = modelo.predict_proba(rasgos(vect, datos, "contexto")), list(modelo.classes_)
    else:
        modelo, tok = m4
        prob, clases = predecir(modelo, tok, datos, "contexto", DISPOSITIVO), ETIQUETAS
    with (OUT / f"{nombre}.jsonl").open("w") as f:
        for r, p in zip(datos, prob, strict=True):
            f.write(json.dumps(dict(claim_id=r["claim_id"], split=r["split"], snapshot_id=r["snapshot_id"],
                                    run_id=nombre, predicted_label=clases[int(np.argmax(p))],
                                    predicted_evidence=[list(k) for k in r["evidence"]],
                                    probabilities=dict(zip(clases, map(float, p))))) + "\n")


def leer(ruta):
    """Lee un JSONL y lo indexa por claim_id."""
    return {r["claim_id"]: r for r in map(json.loads, ruta.read_text().splitlines())}


def evaluar(db):
    """Compara R4 con los sistemas congelados sobre los casos adjudicados de cada partición."""
    corridas = {"R3_lexico_M2": PRED / "R3_lexico_M2.jsonl", "R3_bge_M4_orden": PRED / "R3_bge_M4_orden.jsonl",
                "R3_bge_M4_orden_cuda": OUT / "R3_bge_M4_orden_cuda.jsonl",
                "R4_lexico_M2": OUT / "R4_lexico_M2.jsonl", "R4_bge_M4_orden": OUT / "R4_bge_M4_orden.jsonl"}
    pred = {k: leer(v) for k, v in corridas.items()}
    pools = {"R3": leer(CAND / "bge_principal300_R3.jsonl"), "R4": leer(OUT / "bge_principal300_R4.jsonl")}
    disponibles = set(map(tuple, db.execute("SELECT page_id, revision_id FROM paginas WHERE redirige IS NULL")))
    res = {}
    for split in ("calibration", "evaluation"):
        gold = [g for g in map(json.loads, (ROOT / f"data/gold/{split}.jsonl").read_text().splitlines())
                if g["status"] == "resolved"]
        ver = [g for g in gold if g["evidence_groups"]]
        marcas = {k: np.array([strict_score(g, p.get(g["claim_id"])) for g in gold]) for k, p in pred.items()}
        r = dict(n=len(gold), n_verificables=len(ver), aciertos={k: int(m.sum()) for k, m in marcas.items()},
                 fever={k: float(m.mean()) for k, m in marcas.items()},
                 etiqueta={k: float(np.mean([p[g["claim_id"]]["predicted_label"] == g["label"] for g in gold]))
                           for k, p in pred.items()})
        # NEI se acredita sin evidencia: el desglose evita confundir abstención con recuperación.
        r["aciertos_por_clase"] = {k: {lab: int(sum(m[i] for i, g in enumerate(gold) if g["label"] == lab))
                                       for lab in ETIQUETAS} for k, m in marcas.items()}
        r["n_por_clase"] = {lab: sum(g["label"] == lab for g in gold) for lab in ETIQUETAS}
        r["grupo_en_indice_completo"] = sum(
            any(all((k[1], k[2]) in disponibles for k in grp) for grp in g["evidence_groups"]) for g in ver)
        for nombre, pool in pools.items():
            def cuenta(f):
                return sum(any(set(map(tuple, grp)) <= f(pool[g["claim_id"]]) for grp in g["evidence_groups"])
                           for g in ver)
            paginas = {cid: set(p["page_ids"][:PAGINAS]) for cid, p in pool.items()}
            r[f"grupo_paginas_{nombre}"] = sum(
                any({k[1] for k in grp} <= paginas[g["claim_id"]] for grp in g["evidence_groups"]) for g in ver)
            r[f"grupo_pool100_{nombre}"] = cuenta(lambda p: {tuple(c["sentence_key"]) for c in p["candidates"]})
            r[f"grupo_top5_{nombre}"] = cuenta(lambda p: set(map(tuple, p["predicted_evidence"])))
        rng = np.random.default_rng(42)
        for a, b in (("R4_bge_M4_orden", "R3_bge_M4_orden"), ("R4_lexico_M2", "R3_lexico_M2")):
            d = marcas[a] - marcas[b]
            rep = d[rng.integers(0, len(d), size=(10000, len(d)))].mean(axis=1)
            r[f"{a}_menos_{b}"] = dict(pp=float(d.mean() * 100), IC95_pp=(np.quantile(rep, [.025, .975]) * 100).tolist(),
                                        solo_a=int((d == 1).sum()), solo_b=int((d == -1).sum()))
        res[split] = r
    a, b = pred["R3_bge_M4_orden"], pred["R3_bge_M4_orden_cuda"]
    res["control_cuda"] = dict(misma_etiqueta=sum(a[i]["predicted_label"] == b[i]["predicted_label"] for i in a),
                               misma_evidencia=sum(a[i]["predicted_evidence"] == b[i]["predicted_evidence"] for i in a),
                               n=len(a))
    return res


def ejecutar(indice, bge):
    """Corre recuperación, reranking, verificación y evaluación; guarda metricas.json."""
    OUT.mkdir(parents=True, exist_ok=True)
    with CLAIMS.open() as f:
        claims = list(csv.DictReader(f))
    assert len(claims) == 300
    db = sqlite3.connect(f"file:{indice}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    previas = {cid: r["page_ids_top50"] for cid, r in leer(CAND / "principal300_R3.jsonl").items()}
    tiempos = {}
    t = time.monotonic()
    lexico = recuperar(db, claims, previas)
    tiempos["recuperacion_R4"] = time.monotonic() - t
    t = time.monotonic()
    pares = reordenar(lexico, OUT / "bge_principal300_R4.jsonl", bge, claims)
    # Control: repetir BGE sobre el pool R3 congelado en CUDA para medir la deriva de dispositivo.
    reordenar(CAND / "principal300_R3.jsonl", OUT / "bge_principal300_R3_cuda.jsonl", bge, claims)
    tiempos["bge"] = time.monotonic() - t
    m2 = joblib.load(ROOT / "models/M2/clasificador.joblib")
    pesos = ROOT / "models/M4_orden"
    m4 = (AutoModelForSequenceClassification.from_pretrained(pesos, local_files_only=True).to(DISPOSITIVO),
          AutoTokenizer.from_pretrained(pesos, use_fast=False, local_files_only=True))
    assert [m4[0].config.id2label[i] for i in range(3)] == ETIQUETAS
    verificar("R4_lexico_M2", lexico, claims, m2=m2)
    verificar("R4_bge_M4_orden", OUT / "bge_principal300_R4.jsonl", claims, m4=m4)
    verificar("R3_bge_M4_orden_cuda", OUT / "bge_principal300_R3_cuda.jsonl", claims, m4=m4)
    res = evaluar(db)
    res.update(tiempos_s=tiempos, pares_bge_R4=pares, dispositivo=DISPOSITIVO,
               gpu=torch.cuda.get_device_name() if DISPOSITIVO == "cuda" else None)
    (OUT / "metricas.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    ejecutar(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
