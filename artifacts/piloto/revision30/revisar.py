"""Recupera ventanas de revisión por entidad y atributo desde el índice congelado."""
import csv
import json
import re
import sqlite3
import time
from pathlib import Path

carpeta = Path(__file__).resolve().parent
base = carpeta.parents[2]
db = sqlite3.connect(f"file:{base}/data/indice_piloto/indice.sqlite?mode=ro", uri=True)
with (carpeta/'candidatos.jsonl').open('w') as salida:
    for ident, aliases, atributos in csv.reader((carpeta/'consultas.tsv').read_text().splitlines(), delimiter='\t'):
        inicio = time.perf_counter()
        ventanas = []
        for alias in aliases.split('|'):
            expr = '"' + alias.replace('"','""') + '"'
            for pid, rev, titulo, texto in db.execute('SELECT p.page_id,p.revision_id,p.titulo,p.texto FROM paginas_fts f JOIN paginas p ON p.page_id=f.rowid WHERE paginas_fts MATCH ? ORDER BY bm25(paginas_fts,8,1) LIMIT 12',(expr,)):
                for m in list(re.finditer(r'(?<!\w)'+re.escape(alias)+r'(?!\w)',texto,re.I))[:30]:
                    a,b=max(0,m.start()-160),m.end()+200
                    pasaje=texto[a:b]
                    if not re.search(atributos,pasaje,re.I): continue
                    ventanas.append(dict(page_id=pid,revision_id=rev,titulo=titulo,inicio=a,fin=b,texto=pasaje))
                    break
        print(json.dumps(dict(claim_id=int(ident),segundos_busqueda=time.perf_counter()-inicio,ventanas=ventanas),ensure_ascii=False),file=salida)
