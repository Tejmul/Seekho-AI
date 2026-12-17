"""The knowledge base is hand-written, so test it like code."""
import json
from pathlib import Path

import pytest

from app.checker import Problem, evaluate, solve_problem

DATA = Path(__file__).resolve().parent.parent / "data"
BANK = json.loads((DATA / "misconceptions.json").read_text())
REQUIRED = {"id", "chapter", "error_kind", "title", "pattern", "description", "why", "signals",
            "probe", "explanation", "rule", "teach_back", "teach_back_key"}


def test_ids_unique_and_fields_present():
    assert len({m["id"] for m in BANK}) == len(BANK)
    for m in BANK:
        assert REQUIRED <= m.keys(), m["id"]
        assert m["error_kind"] in {"slip", "procedural", "conceptual", "misread"}
        assert m["chapter"] in {"quadratics", "ap", "linear", "general"}


@pytest.mark.parametrize("m", [m for m in BANK if m.get("counterexample")], ids=lambda m: m["id"])
def test_counterexample_actually_breaks_the_wrong_rule(m):
    ce = m["counterexample"]
    left, right = evaluate([ce["left"], ce["right"]], ce["vars"])
    if ce["expect"] == "differ":  # "your rule breaks with these numbers"
        assert left != right, f"{m['id']}: {ce['left']} and {ce['right']} agree at {ce['vars']}"
    else:  # "this value also works" (e.g. (-7)^2 = 7^2)
        assert left == right, f"{m['id']}: expected equal at {ce['vars']}"


@pytest.mark.parametrize("m", [m for m in BANK if m.get("twin")], ids=lambda m: m["id"])
def test_twin_problem_is_solvable(m):
    t = m["twin"]
    truth = solve_problem(Problem(t["equations"], t["unknowns"], t["target"]))
    assert truth.solutions, f"{m['id']} twin has no real solution"


def test_incomplete_index_is_rebuilt():
    """Regression: a multimodal embedder once returned ONE vector for a list of texts, silently
    leaving 1 of 47 documents in Qdrant. Startup must detect a partial index and rebuild it."""
    from qdrant_client import models

    from app import rag

    rag.ensure_ready()
    c, name = rag.client(), rag.collection_name()
    expected = c.count(name).count
    first = c.scroll(name, limit=1)[0][0].id
    c.delete(name, points_selector=models.PointIdsList(points=[first]))
    assert c.count(name).count == expected - 1
    rag.ensure_ready()
    assert c.count(name).count == expected == len(rag.load_bank()) + len(rag.load_concepts())
