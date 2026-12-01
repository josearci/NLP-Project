"""Casos sintéticos para el indicador estricto. Ejecutar con unittest."""
import unittest

from src.evaluacion.scorer import NEI, scorer_pair, strict_score


def check_fixtures():
    """Comprueba las reglas de puntuación en dos versiones de corpus."""
    keys = [["en-current", 51, 104, i] for i in range(8)]
    gold = dict(claim_id=1, snapshot_id="en-current", status="resolved",
                label="REFUTES", evidence_groups=[keys[:2], [keys[7]]])
    pred = dict(claim_id=1, snapshot_id="en-current", predicted_label="REFUTES")
    for evidence, expected in [(keys[:2], 1), (keys[:1], 0), ([keys[7]], 1),
                               (keys[2:8], 0), (keys[:1]*5+keys[1:2], 1), ([], 0)]:
        assert strict_score(gold, dict(pred, predicted_evidence=evidence)) == expected
    assert strict_score(gold) == 0
    assert strict_score(gold, dict(pred, predicted_label="SUPPORTS", predicted_evidence=keys[:2])) == 0
    assert strict_score(dict(gold, label=NEI, evidence_groups=[]),
                        dict(pred, predicted_label=NEI, predicted_evidence=[])) == 1
    assert strict_score(dict(gold, status="unresolved", label=None)) is None
    assert scorer_pair(["2017", "A_B", None, 4], "2017") == ("A_B", 4)
    assert scorer_pair(keys[0], "en-current") == ('["en-current",51,104]', 0)
    with unittest.TestCase().assertRaises(ValueError):
        strict_score(gold, dict(pred, predicted_evidence=[["other", 51, 104, 0]]))
    with unittest.TestCase().assertRaises(ValueError):
        strict_score(dict(gold, evidence_groups=[[]]))


def load_tests(loader, tests, pattern):
    """Registra los casos sintéticos en el descubridor de unittest."""
    return unittest.TestSuite([unittest.FunctionTestCase(check_fixtures)])
