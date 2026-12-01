"""Genera particiones FEVER reproducibles desde los dos archivos originales."""
import hashlib
import json
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


def construir(raiz):
    """Crea manifiestos y auditoría.

    Args:
        raiz: Directorio del proyecto con data/raw/fever.
    Returns:
        Diccionario de mediciones de las particiones.
    Raises:
        AssertionError: Si los IDs, las cuotas o las particiones son inconsistentes.
    """
    raiz = Path(raiz)
    origen = raiz / "data/raw/fever"
    destino = raiz / "manifests"
    destino.mkdir(exist_ok=True)
    etiquetas = ("SUPPORTS", "REFUTES", "NOT ENOUGH INFO")
    fuentes = {}
    vistas = {}
    registros = {}
    duplicados = Counter()
    conflictos = Counter()
    ids = set()
    for archivo in ("train.jsonl", "shared_task_dev.jsonl"):
        ruta = origen / archivo
        contenido = ruta.read_bytes()
        filas = sorted((json.loads(linea) for linea in contenido.splitlines()), key=lambda fila: fila["id"])
        fuentes[archivo] = {"sha256": hashlib.sha256(contenido).hexdigest(), "n": len(filas),
                            "url": "https://fever.ai/download/fever/" + archivo}
        unicos = []
        for fila in filas:
            i = fila["id"]
            assert i not in ids and fila["label"] in etiquetas
            ids.add(i)
            clave = " ".join(unicodedata.normalize("NFKC", fila["claim"]).casefold().split())
            if clave in vistas:
                anterior, etiqueta = vistas[clave]
                duplicados[f"{anterior} -> {archivo}"] += 1
                conflictos[archivo] += int(etiqueta != fila["label"])
                continue
            vistas[clave] = (archivo, fila["label"])
            paginas = {e[2] for grupo in fila["evidence"] for e in grupo if e[2] is not None}
            unicos.append((i, fila["label"], paginas))
        registros[archivo] = unicos

    train, dev = registros.values()
    padres = {i: i for i, _, _ in train}
    def representante(i):
        """Resuelve un componente de páginas. Args: i, ID. Returns: ID raíz."""
        while padres[i] != i:
            padres[i] = padres[padres[i]]
            i = padres[i]
        return i
    primera = {}
    for i, _, paginas in train:
        for pagina in sorted(paginas):
            otro = primera.setdefault(pagina, i)
            a, b = representante(i), representante(otro)
            padres[max(a, b)] = min(a, b)
    grupos = defaultdict(list)
    for i, _, _ in train:
        grupos[representante(i)].append(i)
    # Asignar componentes completos minimizando el desvío de las cuotas por clase.
    clases = {i: et for i, et, _ in train}
    meta = {et: round(sum(e == et for e in clases.values()) * .1) for et in etiquetas}
    saldo = meta.copy()
    valid = set()
    rng = np.random.Generator(np.random.PCG64(42))
    orden = list(grupos.values())
    rng.shuffle(orden)
    for grupo in sorted(orden, key=len, reverse=True):
        cuenta = Counter(clases[i] for i in grupo)
        if sum((saldo[e]-cuenta[e])**2 - saldo[e]**2 for e in etiquetas) < 0:
            valid.update(grupo)
            for e in etiquetas:
                saldo[e] -= cuenta[e]
    muestras = {"train": sorted(set(clases) - valid), "validation": sorted(valid),
                "calibration": [], "evaluation": []}
    rng = np.random.Generator(np.random.PCG64(42))
    for et, nc, ne in zip(etiquetas, (67,67,66), (133,133,134)):
        pool = sorted(i for i, e, _ in dev if e == et)
        seleccion = rng.permutation(pool)[:nc+ne].tolist()
        muestras["calibration"].extend(seleccion[:nc])
        muestras["evaluation"].extend(seleccion[nc:])
    assert [len(muestras[k]) for k in ("calibration","evaluation")] == [200,400]
    assert sum(map(len,muestras.values())) == len(set().union(*muestras.values()))
    por_id = {i: (et, paginas) for i,et,paginas in train+dev}
    referencias = {k: {p for i in lista for p in por_id[i][1]} for k,lista in muestras.items()}
    cruces = {a+" / "+b:len(referencias[a]&referencias[b]) for n,a in enumerate(muestras) for b in list(muestras)[n+1:]}
    assert cruces["train / validation"] == 0
    auditoria = {"fuentes":fuentes,"semilla":42,"numpy":np.__version__,"duplicados_texto":dict(duplicados),
                 "duplicados_con_etiqueta_distinta":dict(conflictos),
                 "mayor_componente_train":max(map(len,grupos.values())),"paginas_compartidas":cruces,
                 "particiones":{k:dict(Counter(por_id[i][0] for i in v)) for k,v in muestras.items()}}
    for nombre, datos in (("fever_splits",muestras),("fever_auditoria",auditoria)):
        (destino/(nombre+".json")).write_text(json.dumps(datos,indent=2,sort_keys=True)+"\n")
    return auditoria
