"""Puntuación estricta FEVER por afirmación, conforme a docs/protocolo.md."""

import json

NEI = "NOT ENOUGH INFO"
LABELS = {NEI, "SUPPORTS", "REFUTES"}


def scorer_pair(key, snapshot):
    """Convierte una clave versionada en el par de evidencia del scorer.

    Args:
        key: Clave JSON de cuatro campos del protocolo T01.
        snapshot: Identificador de la versión que se evalúa.

    Returns:
        Tupla (página, número de oración), compatible con el scorer histórico.

    Raises:
        ValueError: Si la clave es inválida o pertenece a otro corpus.
    """
    if len(key) != 4 or key[0] != snapshot:
        raise ValueError("Clave de evidencia de formato o versión incorrectos")
    _, page, revision, sentence = key
    if type(sentence) is not int or sentence < 0:
        raise ValueError("Índice de oración inválido")
    if isinstance(page, str) and page and revision is None:
        return page, sentence
    if type(page) is not int or type(revision) is not int or min(page, revision) < 0:
        raise ValueError("Identificadores de página o revisión inválidos")
    return json.dumps([snapshot, page, revision], separators=(",", ":")), sentence


def strict_score(gold, prediction=None):
    """Calcula el indicador de acierto FEVER según la anotación adjudicada.

    Args:
        gold: Registro de anotación de T01.
        prediction: Registro del mismo claim y snapshot o None si falta.

    Returns:
        1 por acierto, 0 por error, None por anotación sin resolver.

    Raises:
        ValueError: Si los datos incumplen el contrato de etiquetas o versiones.
    """
    if gold["status"] == "unresolved" and gold["label"] is None:
        return None
    snapshot = gold["snapshot_id"]
    label = gold["label"]
    if gold["status"] != "resolved" or label not in LABELS:
        raise ValueError("Gold sin estado o etiqueta válidos")
    groups = [{scorer_pair(key, snapshot) for key in group}
              for group in gold["evidence_groups"]]
    if (label == NEI and groups) or (label != NEI and (not groups or not all(groups))):
        raise ValueError("Evidencia gold incompatible con la etiqueta")
    if prediction is None:
        return 0
    if prediction["snapshot_id"] != snapshot or prediction["claim_id"] != gold["claim_id"]:
        raise ValueError("Gold y predicción corresponden a distintos registros")
    if prediction["predicted_label"] not in LABELS:
        raise ValueError("Etiqueta predicha inválida")
    ordered = dict.fromkeys(scorer_pair(key, snapshot) for key in prediction["predicted_evidence"])
    top_five = set(list(ordered)[:5])
    return int(prediction["predicted_label"] == label and
               (label == NEI or any(group <= top_five for group in groups)))
