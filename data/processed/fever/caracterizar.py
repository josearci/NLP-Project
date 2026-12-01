"""Mide cobertura del índice y estadísticas de las oraciones de prosa-en-v1."""
import csv
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path
import numpy as np

RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ/"src/recuperacion"))
from lexica import conectar,oraciones


def medir():
    """Devuelve conteos de páginas, redirecciones, bytes y oraciones por artículo."""
    db=conectar(RAIZ/"data/indice_piloto/indice.sqlite")
    c=Counter()
    longitudes=[]
    base=RAIZ/'artifacts/caracterizacion'
    base.mkdir(parents=True,exist_ok=True)
    with gzip.open(base/'catalogo_prosa_v1.jsonl.gz','wt',encoding='utf8',compresslevel=1) as catalogo:
        for page_id,revision_id,titulo,texto in db.execute("SELECT page_id,revision_id,titulo,texto FROM paginas ORDER BY page_id"):
            c["paginas"]+=1
            c["bytes_wikitext_utf8"]+=len(texto.encode("utf8"))
            s=oraciones(texto)
            if texto.lstrip().lower().startswith("#redirect"):
                c["redirecciones"]+=1
                c["redirecciones_con_prosa_residual"]+=bool(s)
                c["oraciones_residuales_redirecciones"]+=len(s)
            else:
                c["articulos_sin_redireccion"]+=1
                c["paginas_sin_oraciones"]+=not s
                longitudes.append(len(s))
            c["paginas_con_oraciones"]+=bool(s)
            c["oraciones_elegibles"]+=len(s)
            if s:
                catalogo.write(json.dumps([page_id,revision_id,titulo,s],ensure_ascii=False,separators=(",",":"))+"\n")
    m=json.loads((RAIZ/"data/indice_piloto/manifiesto.json").read_text())
    c["bytes_comprimidos_inspeccionados"]=sum(f["bytes"] for f in m["fragmentos"])
    c["bytes_indice_sqlite"]=m["bytes_indice"]
    c["fragmentos_muestreados"]=len(m["fragmentos"])
    # Página histórica de referencia: primera alternativa determinista del piloto
    # humano anterior ya incluye un sesgo temático; medir en cambio todas las
    # páginas de referencia de los claims verificables del piloto estratificado.
    with (RAIZ/"data/piloto_anotacion/claims.csv").open() as src:
        pilot={int(r['claim_id']) for r in csv.DictReader(src)}
    titulos=set()
    n_ver=0
    def titulo_fever(t):
        """Convierte escapes FEVER a caracteres de título."""
        return t.replace('_',' ').replace('-LRB-','(').replace('-RRB-',')').replace('-COLON-',':').replace('-LSB-','[').replace('-RSB-',']')
    for line in (RAIZ/'data/raw/fever/shared_task_dev.jsonl').open():
        r=json.loads(line)
        if r["id"] in pilot and r["label"] in ("SUPPORTS","REFUTES"):
            n_ver+=1
            titulos.update(titulo_fever(x[2]) for g in r["evidence"] for x in g if x[2])
    hits=[]
    for titulo in sorted(titulos):
        f=db.execute("SELECT page_id,revision_id,titulo,texto FROM paginas WHERE titulo=? COLLATE NOCASE ORDER BY page_id LIMIT 1",(titulo,)).fetchone()
        hits.append(dict(titulo_historico=titulo,en_indice=bool(f),page_id=f['page_id'] if f else None,
                         revision_id=f['revision_id'] if f else None,
                         redireccion=f['texto'].lstrip().lower().startswith('#redirect') if f else None))
    c["piloto_claims_verificables_historicos"]=n_ver
    c["piloto_titulos_gold_historicos"]=len(hits)
    c["piloto_titulos_presentes"]=sum(r["en_indice"] for r in hits)
    base=RAIZ/"artifacts/caracterizacion"
    base.mkdir(parents=True,exist_ok=True)
    (base/'paginas_gold_piloto.json').write_text(json.dumps(hits,indent=2,ensure_ascii=False)+'\n')
    res=dict(c,percentiles_oraciones_sin_redireccion=dict(zip(["p0","p25","p50","p75","p95","p100"],np.percentile(longitudes,[0,25,50,75,95,100]).tolist())))
    (base/'corpus.json').write_text(json.dumps(res,indent=2)+'\n')
    return res


if __name__=="__main__":
    print(json.dumps(medir(),indent=2))
