"""Construye contextos históricos de referencia y recuperados para M2/M4."""
import gzip
import hashlib
import json
import random
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

SEMILLA = 42
ETIQUETAS = ['SUPPORTS','REFUTES','NOT ENOUGH INFO']
PALABRAS = re.compile(r"[a-z0-9]+")
ID_INICIAL = re.compile(br'^\s*\{\s*"id"\s*:\s*("(?:[^"\\]|\\.)*")')
STOP = set('a an the is are was were be been of by on to as from and or has have had for by at in with only not no'.split())


def terminos(texto):
    """Normaliza una cadena y devuelve los términos que sirven para buscar títulos."""
    return PALABRAS.findall(texto.lower())


def claves_titulo(texto):
    """Devuelve los fragmentos contiguos de una afirmación ordenados por longitud."""
    palabras = terminos(texto)
    return list(dict.fromkeys(' '.join(palabras[i:i+k]) for k in range(min(len(palabras),8),0,-1)
                              for i in range(len(palabras)-k+1) if k>1 or palabras[i] not in STOP))


def sha(ruta):
    """Calcula y devuelve SHA-256 del archivo indicado leyendo por bloques."""
    h=hashlib.sha256()
    with ruta.open('rb') as f:
        for trozo in iter(lambda:f.read(2**20), b''):
            h.update(trozo)
    return h.hexdigest()


def paginas_para_pares(archivo, claves, oro):
    """Extrae oraciones de las páginas gold o con título candidato.

    Args:
        archivo: ZIP oficial de FEVER.
        claves: Fragmentos normalizados de los claims.
        oro: Títulos literales de grupos históricos.
    Returns:
        Mapas de página a oración y de título normalizado a páginas candidatas.
    """
    textos={}
    indice=defaultdict(list)
    with zipfile.ZipFile(archivo) as corpus:
        for miembro in sorted(x for x in corpus.namelist() if re.fullmatch(r'wiki-pages/wiki-\d+\.jsonl',x)):
            with corpus.open(miembro) as f:
                for linea in f:
                    m=ID_INICIAL.match(linea)
                    titulo=json.loads(m[1]) if m else json.loads(linea)['id']
                    normal=' '.join(terminos(titulo))
                    if normal not in claves and titulo not in oro:
                        continue
                    oraciones={}
                    for s in json.loads(linea)['lines'].splitlines():
                        partes=s.split('\t')
                        if len(partes)>1 and partes[0].isdigit() and partes[1].strip():
                            oraciones[int(partes[0])]=partes[1]
                    if oraciones:
                        textos[titulo]=oraciones
                        if normal in claves:
                            indice[normal].append(titulo)
    return textos,indice


def recuperar(claim,indice,textos):
    """Recupera hasta cinco referencias por título y solapamiento léxico.

    Args:
        claim: Afirmación de entrenamiento o validación.
        indice: Títulos normalizados y páginas disponibles.
        textos: Diccionario de textos por página y oración.
    Returns:
        Referencias ordenadas y deduplicadas; la lista puede estar vacía.
    """
    titulos=[]
    for clave in claves_titulo(claim):
        for titulo in indice.get(clave,[]):
            if titulo not in titulos:
                titulos.append(titulo)
        if len(titulos)>=8:
            break
    pregunta=set(terminos(claim))-STOP
    puntos=[]
    for rango,titulo in enumerate(titulos[:8]):
        for numero,frase in textos[titulo].items():
            tokens=set(terminos(frase))-STOP
            similitud=len(pregunta & tokens)/max(1,len(tokens|pregunta))
            puntos.append((-similitud,rango,numero,titulo))
    return [(t,n) for _,_,n,t in sorted(puntos)[:5]]


def preparar(raiz):
    """Genera y guarda pares históricos y sus estadísticas.

    Args:
        raiz: Directorio de proyecto con el ZIP histórico y los splits congelados.
    Returns:
        Resumen de casos muestreados y contextos válidos por split.
    """
    origen=raiz/'data/raw/fever'
    destino=raiz/'artifacts/verificacion/pares'
    destino.mkdir(parents=True,exist_ok=True)
    splits=json.loads((raiz/'manifests/fever_splits.json').read_text())
    with (origen/'train.jsonl').open() as archivo:
        claims={r['id']:r for r in map(json.loads,archivo)}
    rng=random.Random(SEMILLA)
    listas={k:sorted(rng.sample(sorted(splits[k]),n)) for k,n in [('train',18000),('validation',2000)]}
    relevantes=[claims[i] for ids in listas.values() for i in ids]
    claves={g for r in relevantes for g in claves_titulo(r['claim'])}
    oro={a[2] for r in relevantes for grupo in r['evidence'] for a in grupo if a[2]}
    textos,indice=paginas_para_pares(origen/'wiki-pages.zip',claves,oro)
    resumen={'wiki_sha256':sha(origen/'wiki-pages.zip'),'wiki_bytes':(origen/'wiki-pages.zip').stat().st_size,
             'claims_sha256':sha(origen/'train.jsonl'),'splits_sha256':sha(raiz/'manifests/fever_splits.json'),
             'codigo_sha256':sha(Path(__file__)), 'semilla':SEMILLA}
    for split,ids in listas.items():
        estados=Counter()
        with gzip.open(destino/(split+'.jsonl.gz'),'wt',encoding='utf-8') as salida:
            for i in ids:
                r=claims[i]
                recuperadas=recuperar(r['claim'],indice,textos)
                grupos=[list(dict.fromkeys((a[2],a[3]) for a in grupo)) for grupo in r['evidence']]
                validos=[g for g in grupos if 0<len(g)<=5 and all(n in textos.get(t,{}) for t,n in g)]
                validos.sort(key=lambda g:(len(g),g))
                grupos_rec=[g for g in validos if set(g)<=set(recuperadas)]
                # Un grupo completo se sitúa primero para poder auditar el truncamiento.
                seleccionado=(grupos_rec or validos or [[]])[0]
                referencias=(seleccionado+[x for x in recuperadas if x not in seleccionado])[:5]
                admisible=bool(seleccionado) or (r['label']=='NOT ENOUGH INFO' and bool(recuperadas))
                def empaquetar(refs):
                    """Devuelve título, número de oración y texto para las referencias."""
                    return [[t,n,textos[t][n]] for t,n in refs]
                fila=dict(claim_id=i,claim=r['claim'],label=r['label'],split=split,
                          utilizacion=admisible,grupo_suficiente=seleccionado,
                          contexto=empaquetar(referencias),recuperado=empaquetar(recuperadas),
                          recupera_grupo=bool(grupos_rec))
                salida.write(json.dumps(fila,ensure_ascii=False)+'\n')
                estados['seleccionados']+=1
                estados['utilizables']+=int(admisible)
                estados['con_candidatos']+=int(bool(recuperadas))
                estados['verificables_con_grupo_recuperado']+=int(bool(grupos_rec))
                estados['utilizables_'+r['label']]+=int(admisible)
        resumen[split]=estados
    (destino/'manifiesto.json').write_text(json.dumps(resumen,indent=2)+'\n')
    return resumen


if __name__=='__main__':
    preparar(Path(__file__).resolve().parents[2])
