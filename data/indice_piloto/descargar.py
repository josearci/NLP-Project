"""Descarga y verifica los 19 prefijos de recuperación definidos en el manifiesto."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

BASE = "https://dumps.wikimedia.org/other/mediawiki_content_current/enwiki/2026-10-01/xml/bzip2/"
CARPETA = Path(__file__).resolve().parent


def comprobar(ruta, fragmento):
    """Verifica la longitud y la huella del prefijo."""

    return (ruta.is_file() and ruta.stat().st_size == fragmento["bytes"]
            and hashlib.sha256(ruta.read_bytes()).hexdigest() == fragmento["sha256_prefijo"])


def descargar(fragmento):
    """Publica el prefijo solo después de verificarlo."""

    nombre = fragmento["archivo"]
    n = fragmento["bytes"]
    destino = CARPETA / "prefijos" / nombre
    destino.parent.mkdir(parents=True, exist_ok=True)
    if comprobar(destino, fragmento):
        return
    with tempfile.NamedTemporaryFile(dir=destino.parent, delete=False) as tmp:
        temporal = Path(tmp.name)
    try:
        subprocess.run(["curl", "-fsSL", "--retry", "2", "--range", f"0-{n-1}",
                        "--max-filesize", str(n), "--max-time", "900", "-o", str(temporal),
                        BASE + nombre], check=True)
        if not comprobar(temporal, fragmento):
            raise ValueError(f"El prefijo difiere del manifiesto para {nombre}")
        temporal.replace(destino)
    finally:
        temporal.unlink(missing_ok=True)


if __name__ == "__main__":
    fragmentos = json.loads((CARPETA / "manifiesto.json").read_text())["fragmentos"]
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(descargar, fragmentos))
