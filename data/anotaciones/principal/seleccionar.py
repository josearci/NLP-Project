"""Selecciona una parte estratificada de las reservas previamente congeladas."""
import csv
import hashlib
import json
from pathlib import Path

destino = Path(__file__).resolve().parent
raiz = destino.parents[2]
splits = json.loads((raiz / "manifests/fever_splits.json").read_text())
filas = {r["id"]: r for r in map(json.loads, (raiz / "data/raw/fever/shared_task_dev.jsonl").read_text().splitlines())}
def exportar(total):
    """Escribe el lote ciego de tamaño total con cuotas por estrato histórico."""
    etiquetas = ("SUPPORTS", "REFUTES", "NOT ENOUGH INFO")
    lotes = []
    for split, cuotas in (("calibration",(34,33,33)), ("evaluation",(66,67,67))):
        for etiqueta, cuota in zip(etiquetas,cuotas):
            ids = [i for i in splits[split] if filas[i]["label"] == etiqueta]
            ordenados = sorted(ids, key=lambda i: hashlib.sha256(f"42-{i}".encode()).digest())
            n = cuota if total==300 else len(ids)
            lotes.extend((i,split,filas[i]["claim"]) for i in ordenados[:n])
    assert len(lotes)==len({i for i,_,_ in lotes})==total
    with (destino/f"claims_{total}.csv").open("w") as f:
        w=csv.writer(f);w.writerow(("claim_id","split","claim"));w.writerows(sorted(lotes))
if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("total",type=int,choices=[300,600])
    exportar(parser.parse_args().total)
