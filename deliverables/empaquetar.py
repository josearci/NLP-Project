"""Empaqueta las fuentes de reproducción y comprueba su integridad en el ZIP."""
import hashlib
import json
import os
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parents[1]
PATRONES = [
    'README.md', 'requirements.txt', 'presentation/*.md', 'presentation/*.py', 'deliverables/diapositivas.pdf', 'deliverables/*.py', 'manifests/*.json',
    'docs/*.md', 'docs/*.SHA256SUMS', 'docs/formularios/*.csv', 'paper/references.bib',
    'data/gold/*.jsonl', 'src/**/*.py', 'notebooks/*.ipynb', 'data/raw/fever/*.jsonl',
    'data/anotaciones/**/*.jsonl', 'data/anotaciones/principal/revisiones_fuente.jsonl.gz', 'data/anotaciones/**/*.csv', 'data/anotaciones/**/*.py',
    'data/processed/**/*.py', 'data/indice_piloto/*.py', 'data/indice_piloto/*.json',
    'data/indice_piloto/README.md', 'data/consulta_principal/*.py',
    'data/consulta_principal/README.md', 'data/consulta_principal/cobertura.json',
    'data/consulta_principal/candidatos.jsonl', 'data/consulta_principal/articulos/*.gz',
    'data/consulta_principal/progreso/*.json', 'data/consulta_piloto/*.*', 'data/consulta_piloto/xml_exacto/*', 'data/consulta_piloto/revisiones/*.gz',
    'data/piloto_anotacion/*.*', 'artifacts/**/*', 'models/controles/*',
    'models/M2/*', 'models/M2_equiparado/*', 'models/M3/*', 'models/M4_orden/*',
]
SUFIJOS = {'.md','.txt','.json','.jsonl','.csv','.py','.ipynb','.gz','.safetensors',
           '.pt','.joblib','.model','.html','.bib','.SHA256SUMS','.png','.pdf'}
def archivos():
    """Lista los archivos que entran al paquete de reproducción.

    Returns:
        Lista ordenada de rutas que coinciden con PATRONES y tienen una extensión de
        SUFIJOS, sin archivos ocultos, cachés de Python ni índices de R1.
    """
    return sorted({p for patron in PATRONES for p in ROOT.glob(patron)
                   if p.is_file() and not p.is_symlink() and p.suffix in SUFIJOS
                   and '__pycache__' not in p.parts and not p.name.startswith('.')
                   and not any(x.startswith('indice_r1_') for x in p.parts)})


if __name__ == '__main__':
    destino = ROOT / 'deliverables/datos.zip'
    temporal = destino.with_suffix('.zip.part')
    with ZipFile(temporal, 'w', compression=ZIP_DEFLATED, compresslevel=1) as zipf:
        huellas = {}
        for p in archivos():
            nombre = p.relative_to(ROOT).as_posix()
            with p.open('rb') as fuente:
                huellas[nombre] = hashlib.file_digest(fuente, 'sha256').hexdigest()
            zipf.write(p, nombre, ZIP_STORED if p.suffix in {'.gz','.safetensors'} else ZIP_DEFLATED)
        zipf.writestr('manifests/contenido_zip.json', json.dumps(huellas, indent=2)+'\n')
    with ZipFile(temporal) as zipf:
        for nombre, huella in huellas.items():
            with zipf.open(nombre) as f:
                if hashlib.file_digest(f,'sha256').hexdigest() != huella:
                    raise ValueError(nombre)
    os.replace(temporal, destino)
    print(f'{len(huellas)} archivos verificados, {destino.stat().st_size:,} bytes')
