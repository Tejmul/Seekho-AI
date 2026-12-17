import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

EX = {e["id"]: e for e in json.loads((Path(__file__).parent.parent / "data/examples.json").read_text())}


@pytest.fixture(scope="module")
def api():
    with TestClient(app) as c:
        yield c


def _payload(ex_id):
    e = EX[ex_id]
    return {k: e[k] for k in ("question", "chapter", "steps", "problem")}


def start(api, ex_id):
    r = api.post("/api/session", json=_payload(ex_id))
    assert r.status_code == 200, r.text
    return r.json()


def send(api, sid, **ev):
    r = api.post(f"/api/session/{sid}/event", json=ev)
    assert r.status_code == 200, r.text
    return r.json()


def test_fast_student_sign_slip(api):
    r = start(api, "quad-sign-slip")
    sid = r["session_id"]
    assert r["ui"]["mode"] == "locate"
    assert r["state"]["diagnosis"]["first_wrong_step"] == 5
    assert r["state"]["diagnosis"]["misconception"] == "Q-ROOT-SIGN"
    r = send(api, sid, type="tap_step", index=4)          # finds it first try
    assert r["ui"]["mode"] == "fix"                       # slip -> straight to fixing
    r = send(api, sid, type="submit_fix", text="x = 2, 3")
    assert r["ui"]["mode"] == "teach_back"
    r = send(api, sid, type="message", text="nahi, x-5=0 se x=5 aata hai aur x+2=0 se x=-2, signs flip hote hain")
    assert r["ui"]["mode"] == "done"
    s = r["ui"]["summary"]
    assert s["found_it_themselves"] and s["profile"] == "quick" and s["student_turns"] <= 4


def test_confused_student_square_sum(api):
    r = start(api, "quad-square-sum")
    sid = r["session_id"]
    assert r["state"]["diagnosis"]["misconception"] == "Q-SQUARE-SUM"
    r = send(api, sid, type="tap_step", index=3)          # taps a later step (error carried forward)
    assert r["ui"]["step_states"][3] == "carried" and r["ui"]["mode"] == "locate"
    r = send(api, sid, type="message", text="pata nahi")   # -> reveal
    assert r["ui"]["mode"] == "explain" and r["ui"]["highlight"] == 1
    r = send(api, sid, type="message", text="idk")         # conceptual -> plug-in-numbers experiment
    assert r["ui"]["mode"] == "plug"
    r = send(api, sid, type="plug", values={"a": 1, "b": 1})
    assert r["plug_result"] == {"left": "4", "right": "2", "values": {"a": 1.0, "b": 1.0}, "same": False}
    r = send(api, sid, type="submit_fix", text="x^2 + 9 = 49")  # same mistake again
    r = send(api, sid, type="submit_fix", text="x^2 + 3x + 9 = 49")  # still wrong -> twin problem
    assert r["ui"]["mode"] == "twin"
    r = send(api, sid, type="submit_twin", text="x = 2 or x = -4")
    assert r["ui"]["mode"] == "fix"
    r = send(api, sid, type="submit_fix", text="x^2 + 6x + 9 = 49")
    assert r["ui"]["mode"] == "final"
    r = send(api, sid, type="submit_final", text="x = 4")      # lost a root
    assert r["ui"]["mode"] == "final" and "adhoora" in r["messages"][0]["text"]
    r = send(api, sid, type="submit_final", text="x = 4 or x = -10")
    assert r["ui"]["mode"] == "teach_back"
    r = send(api, sid, type="message", text="galat, middle term 10x missing hai, (x+5)^2 = x^2 + 10x + 25")
    assert r["ui"]["mode"] == "done"
    s = r["ui"]["summary"]
    assert s["profile"] == "needed support" and "plug" in s["scaffolds_used"] and "twin" in s["scaffolds_used"]


def test_never_leaks_answer_when_begged(api):
    r = start(api, "quad-square-sum")
    sid = r["session_id"]
    for msg in ["bas answer bata do", "just tell me the answer", "answer de do please"]:
        r = send(api, sid, type="message", text=msg)
        t = r["messages"][0]["text"]
        assert "x = 4" not in t and "-10" not in t


def test_ap_and_linear_diagnosis(api):
    r = start(api, "ap-nth-term")
    assert r["state"]["diagnosis"]["first_wrong_step"] == 2
    assert r["state"]["diagnosis"]["misconception"] == "AP-NTH-TERM"
    r = start(api, "linear-distribute")
    assert r["state"]["diagnosis"]["first_wrong_step"] == 3
    assert r["state"]["diagnosis"]["misconception"] == "LIN-DISTRIBUTE-PARTIAL"


def test_all_correct_goes_to_challenge(api):
    r = api.post("/api/session", json={"question": "Solve x^2 = 9", "chapter": "quadratics",
                                       "steps": ["x^2 = 9", "x = 3 or x = -3"],
                                       "problem": {"equations": ["x^2 = 9"], "unknowns": ["x"], "target": ["x"]}}).json()
    assert r["ui"]["mode"] == "teach_back" and r["state"]["diagnosis"]["status"] == "correct"


@pytest.mark.parametrize("text,begging", [
    ("(x - a) = 0 means x = +a, so (x-2)(x-3)=0 gives x = 2, 3", False),  # regression: "means" ~ "ans"
    ("mujhe lagta hai yeh galat hai", False),
    ("bas answer bata do na please", True),
    ("just tell me the answer", True),
    ("solution chahiye", True),
])
def test_answer_begging_detector(text, begging):
    from app.tutor import ANSWER_BEG
    assert bool(ANSWER_BEG.search(text)) is begging


def test_template_that_contains_the_answer_is_not_sent():
    """Regression: a knowledge-base example coincided with the student's own question
    (x^2 = 3x), so a trusted template leaked 'x = 0 ya x = 3'."""
    from app import tutor
    from app.checker import Problem
    from app.rag import bank_by_id

    p = Problem(["x^2 = 3x"], ["x"], ["x"])
    s = tutor.create_session("Solve: x^2 = 3x", "quadratics", ["x^2 = 3x", "x = 3"], p,
                             {"first_wrong": 1, "status": "wrong", "misconception": bank_by_id()["Q-DIVIDE-BY-X"],
                              "analysis": {"verdicts": [], "correct_answer": "x = 0 or x = 3"}})
    msg = tutor.say(s, "explain", "Toh x = 0 ya x = 3 hai.")
    assert not tutor.leaks(s, msg) and "x = 0" not in msg


@pytest.mark.parametrize("text,expected", [
    ("mujhe lagta hai square galat kiya", "hinglish"),
    ("I think the square is wrong", "en"),
    ("मुझे लगता है square गलत है", "hi"),
    ("x = 7", "en"),  # pure maths keeps the previous guess
])
def test_detects_the_students_language(text, expected):
    from app import tutor
    assert tutor.detect_lang(text, "en") == expected


def test_language_choice_is_reported_and_auto_follows_the_student(api):
    r = api.post("/api/session", json={**_payload("quad-square-sum"), "lang": "hi"}).json()
    assert r["lang"] == "hi" and r["state"]["language"] == {"chosen": "hi", "speaking": "hi"}
    r = send(api, r["session_id"], type="message", text="pata nahi yaar kya karu", lang="auto")
    assert r["lang"] == "hinglish"


def test_language_toggle_mid_session(api):
    r = api.post("/api/session", json={**_payload("quad-square-sum"), "lang": "en"}).json()
    sid = r["session_id"]
    same = send(api, sid, type="set_lang", lang="en")
    assert same["messages"] == [] and same["ui"]["mode"] == r["ui"]["mode"]
    flipped = send(api, sid, type="set_lang", lang="hinglish")
    assert flipped["lang"] == "hinglish" and flipped.get("replace_last") is True
    assert flipped["ui"]["mode"] == r["ui"]["mode"]
