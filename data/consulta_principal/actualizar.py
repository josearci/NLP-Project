"""Actualiza los candidatos ciegos cuando la adquisición avanza."""

import fcntl
import json
import time
from preparar import BASE, PROGRESO, preparar


def actualizar():
    """Publica resultados parciales y un último lote tras verificar los 19 fragmentos."""
    with (BASE / "actualizacion.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        ultimo = -1
        while True:
            registros = [json.loads(p.read_text()) for p in PROGRESO.glob("*.bz2.json")]
            completos = sum(x["sha256_verificado"] for x in registros)
            bytes_leidos = sum(x["bytes_leidos"] for x in registros)
            if bytes_leidos != ultimo:
                cobertura = preparar()
                print(
                    f"{completos}/19 completos; {bytes_leidos:,} bytes; {cobertura['con_pagina']}/300 con algún candidato",
                    flush=True,
                )
                ultimo = bytes_leidos
            if completos == 19:
                break
            time.sleep(120)


if __name__ == "__main__":
    actualizar()
