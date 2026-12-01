"""Descarga y verifica un grupo de recursos externos desde la raíz del paquete."""
import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def descargar(recurso):
    """Descarga un recurso externo y verifica su SHA-256.

    Si el archivo ya existe y su huella coincide, no descarga nada.

    Args:
        recurso: Diccionario con las claves 'ruta', 'url' y 'sha256'.

    Raises:
        ValueError: Si el archivo existente o el descargado no coincide con la huella.
    """
    destino = ROOT / recurso['ruta']
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        with destino.open('rb') as origen:
            if hashlib.file_digest(origen, 'sha256').hexdigest() == recurso['sha256']:
                return
        raise ValueError(f'El archivo existente difiere del manifiesto: {destino}')
    temporal = tempfile.NamedTemporaryFile(dir=destino.parent, delete=False)
    try:
        huella = hashlib.sha256()
        with temporal, urlopen(recurso['url'], timeout=120) as fuente:
            while bloque := fuente.read(1024 * 1024):
                temporal.write(bloque)
                huella.update(bloque)
        if huella.hexdigest() != recurso['sha256']:
            raise ValueError(f'Falló SHA-256 de {destino}')
        os.replace(temporal.name, destino)
    finally:
        Path(temporal.name).unlink(missing_ok=True)


if __name__ == '__main__':
    recursos = json.loads((ROOT / 'manifests/recursos_externos.json').read_text())
    opciones = argparse.ArgumentParser(description=__doc__)
    opciones.add_argument('grupo', choices=sorted({r['grupo'] for r in recursos}))
    grupo = opciones.parse_args().grupo
    for recurso in recursos:
        if recurso['grupo'] == grupo:
            descargar(recurso)
