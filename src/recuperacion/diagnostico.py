"""Métricas de recuperación para etiquetas y grupos de evidencia adjudicados."""


def medir(oro, predicciones):
    """Calcula métricas macro sobre afirmaciones verificables con evidencia.

    Args:
        oro: Registros adjudicados con claim_id, snapshot_id y evidence_groups.
        predicciones: Candidatos por claim con page_ids_top50 y predicted_evidence.
    Returns:
        Métricas y denominador, con precisión, recall, MRR y AP a corte explícito.
    Raises:
        ValueError: Ante claves de distintas versiones, IDs repetidos o gold inválido.
    """
    por_id={}
    for fila in predicciones:
        if fila["claim_id"] in por_id:
            raise ValueError("Predicción repetida")
        por_id[fila["claim_id"]]=fila
    totales={}
    n=0
    vistos=set()
    for gold in oro:
        if gold["claim_id"] in vistos:
            raise ValueError("Claim repetido en gold")
        vistos.add(gold["claim_id"])
        if gold["status"]!="resolved" or gold["label"] not in ("SUPPORTS","REFUTES"):
            continue
        grupos=[{tuple(k) for k in g} for g in gold["evidence_groups"]]
        if not grupos or not all(grupos):
            raise ValueError("Claim verificable sin grupos completos")
        ref=set.union(*grupos)
        pred=por_id.get(gold["claim_id"],{})
        devueltas=list(map(tuple,pred.get("predicted_evidence",[])[:5]))
        if any(k[0]!=gold["snapshot_id"] for k in ref|set(devueltas)) or pred.get("snapshot_id",gold["snapshot_id"])!=gold["snapshot_id"]:
            raise ValueError("Snapshot incompatible")
        paginas=list(dict.fromkeys(pred.get("page_ids_top50",[])))
        relevantes={k[1] for k in ref}
        medidas={}
        for k in (5,10,20,50):
            hits=[j for j,p in enumerate(paginas[:k],1) if p in relevantes]
            medidas[f"Recall@{k}"]=len(hits)/len(relevantes)
            medidas[f"MRR@{k}"]=1/hits[0] if hits else 0
            medidas[f"MAP@{k}"]=sum(i/j for i,j in enumerate(hits,1))/len(relevantes)
        aciertos=len(set(devueltas)&ref)
        medidas["Precision_oraciones@5"]=aciertos/len(devueltas) if devueltas else 0
        medidas["Recall_oraciones@5"]=aciertos/len(ref)
        medidas["Grupo_completo@5"]=int(any(g<=set(devueltas) for g in grupos))
        for clave,valor in medidas.items():
            totales[clave]=totales.get(clave,0)+valor
        n+=1
    return {"n_verificables":n,**{clave:v/n for clave,v in totales.items()}}
