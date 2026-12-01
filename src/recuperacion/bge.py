"""Reordena pools fijos de oraciones sin acceder a etiquetas."""
import argparse
import csv
import json
import math
import platform
import resource
import time
from pathlib import Path
import torch
import transformers
from transformers import AutoModelForSequenceClassification, AutoTokenizer

REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"


def ejecutar(raiz, modelo, variantes, archivo_claims=None, lote_datos="piloto"):
    """Aplica el cross-encoder a todos los pares únicos y guarda sus puntuaciones.

    Args:
        raiz: Raíz del proyecto.
        modelo: Directorio local del checkpoint BGE fijado en T02.
        variantes: Nombres de los pools que se evaluarán.
        archivo_claims: Archivo CSV con IDs y texto.
        lote_datos: Prefijo de los rankings de entrada.
    Returns:
        Mediciones de la corrida y número de pares únicos.
    """
    inicio = time.monotonic()
    torch.manual_seed(42)
    dispositivo=torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    tok=AutoTokenizer.from_pretrained(modelo,local_files_only=True)
    red=AutoModelForSequenceClassification.from_pretrained(modelo,local_files_only=True).eval().to(dispositivo)
    carpeta=raiz/"artifacts/candidatos"
    with (archivo_claims or raiz/"data/piloto_anotacion/claims.csv").open() as archivo:
        claims={int(x["claim_id"]):x["claim"] for x in csv.DictReader(archivo)}
    datos={}
    unicos={}
    for variante in variantes:
        registros=list(map(json.loads,(carpeta/f"{lote_datos}_{variante}.jsonl").read_text().splitlines()))
        datos[variante]=registros
        for r in registros:
            for c in r["candidates"]:
                clave=(r["claim_id"],tuple(c["sentence_key"]))
                unicos[clave]=(claims[r["claim_id"]],c["title"]+" — "+c["text"])
    claves=sorted(unicos,key=lambda x:len(unicos[x][0])+len(unicos[x][1]))
    puntajes={}
    preparacion=time.monotonic()-inicio
    antes=time.monotonic()
    with torch.inference_mode():
        for j in range(0,len(claves),8):
            lote=claves[j:j+8]
            entradas=tok([unicos[x][0] for x in lote],[unicos[x][1] for x in lote],
                          padding=True,truncation=True,max_length=256,return_tensors="pt").to(dispositivo)
            valores=red(**entradas).logits[:,0].cpu().tolist()
            if len(valores)!=len(lote) or not all(math.isfinite(v) for v in valores):
                raise ValueError("Logits BGE inválidos")
            puntajes.update(zip(lote,valores))
    latencia=time.monotonic()-antes
    for variante,registros in datos.items():
        ruta=carpeta/f"bge_{lote_datos}_{variante}.jsonl"
        temporal=ruta.with_suffix(".tmp")
        with temporal.open("w") as out:
            for r in registros:
                ids_antes = {tuple(c["sentence_key"]) for c in r["candidates"]}
                for c in r["candidates"]:
                    c["lexical_score"]=c["score"]
                    c["score"]=puntajes[r["claim_id"],tuple(c["sentence_key"])]
                r["candidates"].sort(key=lambda x:(-x["score"],x["sentence_key"]))
                assert ids_antes=={tuple(c["sentence_key"]) for c in r["candidates"]}
                r["predicted_evidence"]=[c["sentence_key"] for c in r["candidates"][:5]]
                r["run_id"]+="-bge-v2-m3"
                out.write(json.dumps(r,ensure_ascii=False)+"\n")
        temporal.replace(ruta)
    return dict(revision=REVISION,dispositivo=str(dispositivo),plataforma=platform.platform(),
                torch=torch.__version__,transformers=transformers.__version__,semilla=42,longitud_maxima=256,
                lote=8,variantes=variantes,pares_unicos=len(claves),segundos_preparacion=preparacion,
                segundos_inferencia=latencia,rss_max=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                memoria_driver_fin_bytes=torch.mps.driver_allocated_memory() if dispositivo.type=="mps" else None)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("modelo",type=Path)
    p.add_argument("variantes",nargs="+")
    p.add_argument("--claims",type=Path)
    p.add_argument("--lote-datos",default="piloto")
    args=p.parse_args()
    raiz=Path(__file__).resolve().parents[2]
    info=ejecutar(raiz,args.modelo,args.variantes,args.claims,args.lote_datos)
    prefijo="costo_bge_" if args.lote_datos=="piloto" else f"costo_bge_{args.lote_datos}_"
    (raiz/"artifacts/candidatos"/(prefijo+"_".join(args.variantes)+".json")).write_text(json.dumps(info,indent=2))
