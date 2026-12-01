"""Exporta la segunda revisión de Astra y verifica cada cita en la copia SQLite."""
import csv,json,sqlite3,re
from pathlib import Path
p=Path(__file__).resolve().parent
base=p.parents[2]
db=sqlite3.connect(base/'data/indice_piloto/indice.sqlite')
decisiones={
211803:('REFUTES','Cowboy Bebop',['as a visual influence on his films, most notably'], 'La obra de 2005 se identifica como película.'),
15834:('SUPPORTS','December 16',['==Births==','[[Shane Black]]'], 'La lista de nacimientos del 16 de diciembre incluye al guionista.'),
54136:('REFUTES','Washwood Heath Academy',['ward of [[Birmingham]], England'], 'Claude Opus 5.5 encontró un enlace al título canónico. Astra acepta la ubicación en Inglaterra.'),
27777:('REFUTES','British Museum',['from the [[Colosseum]], Rome, Italy'], 'La procedencia del objeto sitúa el Coliseo en Italia.'),
118160:('SUPPORTS','Benjamin Immanuel',['=== Film ===','[[Gray Matters (2006 film)'], 'Aparece como película en la filmografía.'),
38807:('SUPPORTS','Lockheed Martin F-35 Lightning II procurement',['Initial estimates of US$50 million per aircraft'], 'Interpreto la errata Lockhead como Lockheed. La fuente da una estimación de al menos USD 92 millones por avión.')}
motivos=['La afirmación combina producción, participantes y audiencia.','Falta verificar el tipo de propiedad donde murió.','Las cifras deben distinguir ventas digitales de ventas totales.','El cargo británico por sí solo no prueba el lugar de origen.','Buscar crédito de guion y dirección para la misma película.','Hay que distinguir Fox News, Fox Corp y la vigencia del cargo.','Las menciones deportivas no establecen el número de hijos.','Falta definir a qué carretera se refiere.','','La reclamación y la disputa requieren evidencia de ambos componentes.','Falta un análisis que vincule ambos temas con simbolismo y metáfora.','','Los pasajes no identifican de forma suficiente la cumbre máxima.','','Una receta comercial no establece el sabor principal de toda la categoría.','Falta el intervalo de ocho años en teatro.','La dirección de una película no prueba ni contradice que también la criticara.','','Se requieren créditos formales diferenciando historia y guion.','Falta la sede de la compañía.','Falta atribución explícita de la cancelación.','La participación histórica no establece vigencia en el corte.','Las menciones geográficas no prueban el origen del pueblo.','Falta el nombre personal completo.','La novela identifica al personaje; su aparición en ella no excluye que aparezca además en un poema.','Una receta comercial no establece el sabor principal de toda la categoría.','El título Always requiere desambiguación.','','Los pasajes recuperados hablan de otros vestidos o ardillas.','']
prim=list(map(json.loads,(p/'candidatos.jsonl').read_text().splitlines()))
sec=list(map(json.loads,(p/'refinados.jsonl').read_text().splitlines()))
claims=list(csv.DictReader((base/'data/piloto_anotacion/claims.csv').open()))
result=[]
assert len(claims)==len(prim)==len(sec)==len(motivos)==30
for c,x,y,m in zip(claims,prim,sec,motivos):
 i=int(c['claim_id']); assert i==x['claim_id']==y['claim_id']
 label=None; cites=[]
 if i in decisiones:
  label,title,frases,m=decisiones[i]
  pid,rev,txt=db.execute('SELECT page_id,revision_id,texto FROM paginas WHERE titulo=?',(title,)).fetchone()
  for frase in frases:
   a=txt.index(frase);start=max(0,a-50);end=min(len(txt),a+len(frase)+115)
   cites.append(dict(titulo=title,page_id=pid,revision_id=rev,inicio=start,fin=end,texto=txt[start:end]))
 assert m
 result.append(dict(claim_id=i,claim=c['claim'],dictamen_piloto=label,motivo=m,pasajes=cites,ventanas_examinables=len(x['ventanas'])+len(y['ventanas']),segundos_consulta=x['segundos_busqueda']+y['segundos_busqueda']))
(p/'dictamenes.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in result))
print(len(result),sum(bool(r['dictamen_piloto']) for r in result),sum(r['segundos_consulta'] for r in result))
