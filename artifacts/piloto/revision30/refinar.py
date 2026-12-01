"""Busca combinaciones específicas y conserva los offsets del wikitext original."""
import json, sqlite3,re,time
from pathlib import Path
carpeta=Path(__file__).resolve().parent
db=sqlite3.connect(carpeta.parents[2]/'data/indice_piloto/indice.sqlite')
consultas={
122910:'"Sex Factor" AND xHamster',130576:'"Bruce Shand" AND (home OR died)',100233:'"The Fame" AND "digital copies"',45226:'"Harold Macmillan" AND (London OR birthplace)',141328:'"Reign Over Me" AND Binder',69716:'"Fox News" AND Murdoch AND chairman',72890:'McEnroe AND "O’Neal"',62048:'Michigan AND "east of the Mississippi"',211803:'"Rian Johnson" AND Brick',133680:'Palestine AND "claims" AND Gaza',4555:'"Catcher in the Rye" AND innocence',15834:'"Shane Black" AND December',16581:'"Hindu Kush" AND "Tirich Mir"',54136:'"Birmingham England"',46666:'gin AND juniper',110961:'"Eva Green" AND theatre',185186:'"You Only Live Twice" AND "Lewis Gilbert"',27777:'"Colosseum Rome Italy"',200260:'"Natural Born Killers" AND Tarantino',122652:'Brazzers AND (Canada OR Montreal)',120747:'"Hart Hanson" AND Bones AND cancel*',127363:'Kaepernick AND "free agent"',53734:'Georgians AND (Kartvelian OR Ethiopia)',90220:'"Matthew Staton Bomer"',173499:'"Sancho Panza" AND novel',98406:'gin AND juniper',121052:'Always AND premiered AND 1492',118160:'"Gray Matters" AND film',38444:'"the dress" AND squirrel*',38807:'"F-35" AND "most expensive"'}
with (carpeta/'refinados.jsonl').open('w') as f:
 for i,q in consultas.items():
  t=time.monotonic();out=[]
  for pid,rev,titulo,txt in db.execute('SELECT page_id,revision_id,p.titulo,p.texto FROM paginas_fts JOIN paginas p ON p.page_id=paginas_fts.rowid WHERE paginas_fts MATCH ? ORDER BY bm25(paginas_fts) LIMIT 8',(q,)):
   terms=re.findall(r'"([^"]+)"|([\w’-]+)',q)
   tokens=[x or y for x,y in terms if (x or y) not in ['AND','OR']]
   candidatos=[]
   for term in tokens:
    for m in list(re.finditer(re.escape(term),txt,re.I))[:50]:
     a=max(0,m.start()-110);b=min(len(txt),m.end()+150);v=txt[a:b]
     candidatos.append((sum(x.lower() in v.lower() for x in tokens),a,b,v))
   if candidatos:
    _,a,b,v=max(candidatos)
    out.append(dict(page_id=pid,revision_id=rev,titulo=titulo,inicio=a,fin=b,texto=v))
  print(json.dumps(dict(claim_id=i,consulta=q,segundos_busqueda=time.monotonic()-t,ventanas=out),ensure_ascii=False),file=f)
