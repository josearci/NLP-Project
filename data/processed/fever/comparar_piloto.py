"""Compara oraciones gold históricas del piloto con las revisiones 2026 cotejadas."""
import csv
from collections import defaultdict, Counter
import gzip
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"src/recuperacion"))
from lexica import oraciones


def clave(s):
    """Devuelve palabras normalizadas para detectar coincidencias textuales."""
    s=re.sub(r'-(LRB|RRB|LSB|RSB|COLON)-',' ',s,flags=re.I)
    return ' '.join(re.findall(r"\w+",s.casefold()))


def ejecutar():
    """Contrasta todas las referencias gold del piloto y publica denominadores."""
    with (ROOT/'data/piloto_anotacion/claims.csv').open() as f:
        ids={int(r['claim_id']) for r in csv.DictReader(f)}
    buscar=defaultdict(set)
    claims=defaultdict(set)
    for line in (ROOT/'data/raw/fever/shared_task_dev.jsonl').open():
        claim=json.loads(line)
        if claim['id'] not in ids:
            continue
        for g in claim['evidence']:
            for x in g:
                if x[2] is not None:
                    buscar[x[2]].add(x[3]);claims[x[2],x[3]].add(claim['id'])
    ids_bytes={json.dumps(t,ensure_ascii=escapar).encode() for t in buscar for escapar in (False,True)}
    historico={}
    pattern=re.compile(rb'^\{"id":\s*("(?:[^"\\]|\\.)*")')
    with zipfile.ZipFile(ROOT/'data/raw/fever/wiki-pages.zip') as z:
        for name in z.namelist():
            if not re.fullmatch(r'wiki-pages/wiki-\d+\.jsonl',name):
                continue
            with z.open(name) as f:
                for line in f:
                    m=pattern.match(line)
                    if not m or m[1] not in ids_bytes:
                        continue
                    row=json.loads(line);titulo=row['id']
                    for raw in row['lines'].splitlines():
                        n,_,body=raw.partition('\t')
                        if n.isdigit() and int(n) in buscar[titulo]:
                            historico[titulo,int(n)]=body.split('\t',1)[0]
    con_xml={}
    with (ROOT/'data/consulta_piloto/cotejo_completo.csv').open() as f:
        for r in csv.DictReader(f):
            title=r['titulo_consulta'].casefold()
            con_xml[title]=r
    def convertir(titulo):
        """Convierte títulos de FEVER para consultar páginas cotejadas."""
        return titulo.replace('_',' ').replace('-LRB-','(').replace('-RRB-',')').replace('-COLON-',':').casefold()
    output=[]
    for t,j in sorted(claims):
        row=dict(titulo_historico=t,id_oracion_2017=j,claims=sorted(claims[t,j]),texto_2017=historico.get((t,j)),estado=None)
        if (t,j) not in historico:
            row['estado']='oracion_2017_no_recuperada'
        elif convertir(t) not in con_xml:
            row['estado']='sin_revision_dirigida'
        else:
            r=con_xml[convertir(t)]
            texto=gzip.open(ROOT/'data/consulta_piloto/xml_exacto'/r['texto_xml'],'rt').read()
            ss=oraciones(texto)
            query=clave(historico[t,j])
            exactos=[k for k,s in enumerate(ss) if clave(s)==query]
            row.update(page_id=int(r['page_id']),revision_id=int(r['revision_xml']),sentence_ids_2026=exactos,
                       estado='igual_normalizada' if exactos else 'sin_coincidencia_textual_exacta')
        output.append(row)
    dir=ROOT/'artifacts/caracterizacion';dir.mkdir(parents=True,exist_ok=True)
    (dir/'cambio_oraciones_piloto.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in output))
    print(dict(Counter(r['estado'] for r in output)))


if __name__=='__main__':
    ejecutar()
