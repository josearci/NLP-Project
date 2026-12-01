"""Conserva el wikitext original de las revisiones citadas por los anotadores."""
import gzip
import json
import sqlite3
import zlib
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'data/consulta_principal'


def exportar():
    """Extrae el wikitext de las revisiones citadas en las anotaciones.

    Reúne los pares (página, revisión) citados en las anotaciones y en el gold, los busca
    en la caché local del volcado y escribe revisiones_fuente.jsonl.gz con su URL de atribución.

    Raises:
        ValueError: Si una cita es de otro volcado o una revisión no está en la caché.
    """
    carpeta = ROOT / 'data/anotaciones/principal'
    claves = set()
    for origen in sorted([*carpeta.glob('*.jsonl'), *(ROOT/'data/gold').glob('*.jsonl')]):
        if origen.name.startswith('revisiones_fuente'):
            continue
        for linea in origen.read_text().splitlines():
            for grupo in json.loads(linea).get('evidence_groups', []):
                for snapshot, pagina, revision, _ in grupo:
                    if snapshot != 'enwiki-2026-10-01':
                        raise ValueError(snapshot)
                    claves.add((pagina, revision))
    fragmentos = []
    with ExitStack() as stack:
        for progreso in sorted((BASE / 'progreso').glob('*.bz2.json')):
            informe = json.loads(progreso.read_text())
            if informe['sha256_verificado']:
                db = sqlite3.connect((BASE / 'cache' / (informe['fragmento'] + '.sqlite')).as_uri() + '?mode=ro', uri=True)
                stack.callback(db.close)
                fragmentos.append((informe['fragmento'], db))
        archivo = carpeta / 'revisiones_fuente.jsonl.gz'
        with archivo.with_suffix('.part').open('wb') as f, gzip.GzipFile(fileobj=f, mode='wb', mtime=0, filename='') as salida:
            for pagina, revision in sorted(claves):
                for fragmento, db in fragmentos:
                    fila = db.execute('SELECT titulo,texto FROM paginas WHERE page_id=? AND revision_id=?', (pagina, revision)).fetchone()
                    if fila:
                        registro = dict(page_id=pagina, revision_id=revision, title=fila[0], fragmento=fragmento,
                                        url=f'https://en.wikipedia.org/w/index.php?oldid={revision}',
                                        wikitext=zlib.decompress(fila[1]).decode())
                        salida.write((json.dumps(registro, ensure_ascii=False) + '\n').encode())
                        break
                else:
                    raise ValueError(f'Revisión ausente: {pagina}/{revision}')
        archivo.with_suffix('.part').replace(archivo)
    print(f'{len(claves)} revisiones verificadas')


if __name__ == '__main__':
    exportar()
