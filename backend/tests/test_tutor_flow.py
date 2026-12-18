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
    r = send(api, sid, type="submit_fix", text="x^2 + 9 = 49")  # same mistake again -> "which rule is true?"
    assert r["ui"]["mode"] == "choice" and "repeated_mistake" in r["state"]["path"]
    true = next(o for o in r["ui"]["options"] if "2ab" in o["text"])
    assert all("correct" not in o for o in r["ui"]["options"])  # the answer stays on the server
    r = send(api, sid, type="choose", option=true["id"])
    assert r["ui"]["mode"] == "fix" and "2ab" in r["ui"]["rule"]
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
    assert s["believed"] == "(a+b)^2 = a^2 + b^2" and "tomorrow" in s["practice"]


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


# ---------------------------------------------------------------- more kinds of student ---

def _to_explain(api, ex_id="quad-square-sum"):
    r = start(api, ex_id)
    sid = r["session_id"]
    fw = r["state"]["diagnosis"]["first_wrong_step"] - 1
    r = send(api, sid, type="tap_step", index=fw)
    assert r["ui"]["mode"] == "explain"
    return sid


def test_student_who_insists_their_work_is_right_gets_a_test_not_an_argument(api):
    r = start(api, "quad-square-sum")
    sid = r["session_id"]
    r = send(api, sid, type="message", text="my steps are all correct")
    assert r["ui"]["mode"] == "plug" and r["ui"]["widget"]["source"] == "substitute_back"
    assert "defended_work" in r["state"]["path"] and r["state"]["diagnosis"]["first_wrong_step"] == 2
    r = send(api, sid, type="plug", values=r["ui"]["widget"]["vars"])
    assert r["plug_result"]["same"] is False
    assert r["ui"]["mode"] == "locate" and r["ui"]["highlight"] is None   # still theirs to find


def test_defending_a_located_step_goes_to_the_experiment(api):
    sid = _to_explain(api)
    r = send(api, sid, type="message", text="nahi, mera step sahi hai")
    assert r["ui"]["mode"] == "plug" and r["ui"]["widget"]["source"] == "misconception"


def test_a_why_question_is_answered_and_the_task_stays(api):
    sid = _to_explain(api)
    r = send(api, sid, type="message", text="why can't I just square both terms?")
    assert r["ui"]["mode"] == "explain" and "asked_why" in r["state"]["path"]
    assert r["state"]["confusion"] == 0          # curiosity is not confusion
    assert r["messages"][0]["text"]


def test_a_question_while_locating_does_not_give_away_the_step(api):
    r = start(api, "quad-square-sum")
    r = send(api, r["session_id"], type="message", text="how do I check which line is wrong?")
    assert r["ui"]["mode"] == "locate" and r["ui"]["highlight"] is None and r["state"]["hint_level"] == 0


def test_giving_up_gets_empathy_and_the_smallest_next_step(api):
    sid = _to_explain(api)
    r = send(api, sid, type="message", text="I give up, this is too hard")
    assert r["ui"]["mode"] == "choice" and len(r["ui"]["options"]) == 2
    assert "frustrated" in r["state"]["path"]
    assert r["messages"][0]["text"].startswith("Koi baat nahi")   # offline template opens with empathy
    wrong = next(o for o in r["ui"]["options"] if "2ab" not in o["text"])
    r = send(api, sid, type="choose", option=wrong["id"])          # picks the rule in their head
    assert r["ui"]["mode"] == "plug" and "picked_wrong_rule" in r["state"]["path"]


def test_unsure_but_right_is_told_to_trust_it(api):
    sid = _to_explain(api)
    r = send(api, sid, type="message", text="maybe (a+b)^2 = a^2 + 2ab + b^2 not a^2 + b^2, the middle term 2kx drops?")
    assert r["ui"]["mode"] == "fix" and "unsure_but_right" in r["state"]["path"]


def test_long_message_starting_with_idk_is_judged_as_an_attempt(api):
    sid = _to_explain(api)
    r = send(api, sid, type="message", text="pata nahi par shayad (a+b)^2 = a^2 + 2ab + b^2 hota hai, middle term 2kx drop hua")
    assert r["ui"]["mode"] == "fix"


def test_quick_student_gets_no_homework(api):
    r = start(api, "quad-sign-slip")
    sid = r["session_id"]
    send(api, sid, type="tap_step", index=4)
    send(api, sid, type="submit_fix", text="x = 2, 3")
    r = send(api, sid, type="message", text="nahi, x-5=0 se x=5 aata hai aur x+2=0 se x=-2, signs flip hote hain")
    assert r["ui"]["summary"]["practice"] is None


@pytest.mark.parametrize("text", ["I give up", "chhodo yaar, nahi hoga", "मैं हार मान गया, बहुत मुश्किल है"])
def test_giving_up_is_recognised_in_any_language(text):
    from app.tutor import FRUSTRATED
    assert FRUSTRATED.search(text)


def test_asking_if_their_work_is_right_is_not_defending_it(api):
    sid = _to_explain(api)
    r = send(api, sid, type="message", text="is my step correct?")
    assert "defended_work" not in r["state"]["path"]


# ------------------------------------------------------------- pictures and the report ---

def test_pictures_show_where_it_broke_and_why(api):
    r = start(api, "quad-square-sum")
    sid = r["session_id"]
    r = send(api, sid, type="tap_step", index=3)                       # wrong tap -> region hint with a picture
    v = r["messages"][0]["visual"]
    assert v["kind"] == "chain" and v["mode"] == "region" and "?" in v["marks"]
    r = send(api, sid, type="tap_step", index=1)                       # found it -> the chain marks the break
    v = r["messages"][0]["visual"]
    assert v["marks"][0] == "bad" and v["marks"][1:] == ["carried", "carried"] and v["label"] == "opened the bracket"
    assert r["ui"]["visual_available"]
    r = send(api, sid, type="visual")                                   # "show me with a picture"
    v = r["messages"][0]["visual"]
    assert v == {**v, "kind": "area", "a": "x", "b": "3", "sign": "+"} and r["ui"]["mode"] == "explain"
    assert not r["ui"]["visual_available"]


def test_report_after_a_confused_session(api):
    r = start(api, "quad-square-sum")
    sid = r["session_id"]
    send(api, sid, type="message", text="pata nahi")
    send(api, sid, type="message", text="pata nahi")
    send(api, sid, type="message", text="pata nahi")
    for _ in range(4):
        r = send(api, sid, type="message", text="pata nahi")
        if r["ui"]["mode"] in ("final", "teach_back"):
            break
    r = send(api, sid, type="submit_final", text="x = 4 or x = -10")
    r = send(api, sid, type="message", text="pata nahi")
    rep = r["ui"]["summary"]["report"]
    assert rep["misconception"]["believed"] == "(a+b)^2 = a^2 + b^2" and rep["misconception"]["where"]["line"] == 2
    assert rep["tally"]["help"] >= 3 and rep["responses"]
    assert {s["level"] for s in rep["skills"]} & {"weak"} and rep["upskill"]
    assert 2 <= len(rep["grind"]) <= 4 and rep["grind"][-1]["question"].startswith("Solve: (x + 3)")
    rev = rep["revision"]
    assert rev["chapter"] == "Quadratic equations" and len(rev["formulas"]) >= 6 and rev["patterns"]
    assert rev["traps"][0]["yours"] and len(rev["notes"]) == 8


def test_named_quick_student_gets_a_speed_verdict_and_can_ask_doubts(api):
    r = api.post("/api/session", json={**_payload("quad-sign-slip"), "name": "Tejmul"}).json()
    sid = r["session_id"]
    send(api, sid, type="tap_step", index=4)
    send(api, sid, type="submit_fix", text="x = 2, 3")
    r = send(api, sid, type="message", text="nahi, x-5=0 se x=5 aata hai aur x+2=0 se x=-2, signs flip hote hain")
    assert "Tejmul" in r["messages"][0]["text"] and "✅" in r["messages"][0]["text"]
    rep = r["ui"]["summary"]["report"]
    assert rep["coach"]["type"] == "speed" and rep["coach"]["headline"].startswith("Tejmul, you know quadratic")
    assert any(x.get("url", "").startswith("https://ncert.nic.in/") for x in rep["resources"])
    r = send(api, sid, type="message", text="why does the sign flip?")         # the loop stays open
    assert r["ui"]["mode"] == "done" and r["messages"][0]["text"]


def test_concept_gap_student_gets_a_concept_verdict(api):
    r = api.post("/api/session", json={**_payload("quad-square-sum"), "name": "Pukal"}).json()
    sid = r["session_id"]
    for _ in range(8):
        r = send(api, sid, type="message", text="pata nahi")
        if r["ui"]["mode"] == "final":
            break
    send(api, sid, type="submit_final", text="x = 4 or x = -10")
    r = send(api, sid, type="message", text="pata nahi")
    coach = r["ui"]["summary"]["report"]["coach"]
    assert coach["type"] == "concept" and coach["headline"].startswith("Pukal, your arithmetic is fine")


def _to_fix(api):
    sid = _to_explain(api)
    r = send(api, sid, type="message", text="(a+b)^2 = a^2 + 2ab + b^2, the middle term 6x got dropped")
    assert r["ui"]["mode"] == "fix"
    return sid, r


@pytest.mark.parametrize("texts", [
    ["which problem should i solve", "i mean the main problem"],
    ["kaunsi line likhni hai bhaiya"],
])
def test_a_sentence_in_the_maths_box_gets_a_reply_in_context(api, texts):
    sid, r0 = _to_fix(api)
    before = r0["state"]["attempts"]["fix"] if "attempts" in r0["state"] else None
    for t in texts:
        r = send(api, sid, type="submit_fix", text=t)
        assert r["ui"]["mode"] == "fix"
        reply = r["messages"][0]["text"]
        assert "samajh nahi aaya" not in reply and "6x + 9 = 49" not in reply.replace("^2", "²").replace("²", "^2")
        assert "side_chat" in r["state"]["path"]
    if before is not None:
        assert r["state"]["attempts"]["fix"] == before   # talking is not a wrong attempt
    r = send(api, sid, type="submit_fix", text="x^2 + 6x + 9 = 49")   # maths still goes to the checker
    assert r["ui"]["mode"] in ("final", "teach_back")


def test_maths_answers_are_not_mistaken_for_chat():
    from app.tutor import _is_chat
    assert not _is_chat("x = 4 or x = -10")
    assert not _is_chat("x^2 + 6x + 9 = 49")
    assert not _is_chat("x = sqrt(49) - 3")
    assert _is_chat("i mean the main problem")
    assert _is_chat("pata nahi yaar")


def test_two_squares_example_speaks_about_the_students_own_bracket(api):
    r = start(api, "quad-two-squares")
    sid = r["session_id"]
    assert r["state"]["diagnosis"]["misconception"] == "Q-SQUARE-SUM"
    assert r["state"]["diagnosis"]["first_wrong_step"] == 2
    r = send(api, sid, type="tap_step", index=1)
    assert r["ui"]["mode"] == "explain" and "(x + 2)^2" in r["messages"][0]["text"] and "x+3" not in r["messages"][0]["text"]
    r = send(api, sid, type="visual")
    v = r["messages"][0]["visual"]
    assert v["kind"] == "area" and v["b"] == "2"
    r = send(api, sid, type="message", text="which line am i supposed to fix?")   # talk, not maths: stays put
    assert r["ui"]["mode"] == "explain"
    r = send(api, sid, type="message", text="(x+2)^2 = x^2 + 4x + 4, the middle term 2ab = 4x got dropped")
    assert r["ui"]["mode"] == "fix"
    r = send(api, sid, type="submit_fix", text="x^2 + x^2 + 4x + 4 = 100")
    assert r["ui"]["mode"] == "final"
    r = send(api, sid, type="submit_final", text="x = 6 or x = -8")
    assert r["ui"]["mode"] == "teach_back"


def test_hidden_examples_stay_off_the_home_screen(api):
    ids = [e["id"] for e in api.get("/api/examples").json()]
    assert ids[0] == "demo-speed" and not {"demo-concept", "quad-square-sum", "quad-two-squares"} & set(ids)


def test_demo_quick_student_slips_on_the_signs(api):
    r = api.post("/api/session", json={**_payload("demo-speed"), "name": "Tejmul"}).json()
    sid = r["session_id"]
    assert r["state"]["diagnosis"]["misconception"] == "Q-ROOT-SIGN" and r["state"]["diagnosis"]["first_wrong_step"] == 5
    r = send(api, sid, type="tap_step", index=4)
    if r["ui"]["mode"] == "explain":
        r = send(api, sid, type="message", text="I forgot to flip the signs: x + 5 = 0 gives x = -5 and x - 1 = 0 gives x = 1")
    assert r["ui"]["mode"] == "fix"
    r = send(api, sid, type="submit_fix", text="x = -5 or x = 1")
    assert r["ui"]["mode"] == "teach_back"


def test_demo_concept_student_tests_their_own_answer_on_their_own_line(api):
    r = api.post("/api/session", json={**_payload("demo-concept"), "name": "Pukal"}).json()
    sid = r["session_id"]
    assert r["state"]["diagnosis"]["misconception"] == "Q-ZERO-PRODUCT-NONZERO"
    assert r["state"]["diagnosis"]["first_wrong_step"] == 4
    r = send(api, sid, type="tap_step", index=3)
    assert r["ui"]["mode"] == "explain"
    r = send(api, sid, type="message", text="pata nahi")
    assert r["ui"]["mode"] == "plug"
    w = r["ui"]["widget"]
    assert w["source"] == "own_line" and w["vars"] == {"x": 5} and w["right"] == "5"
    r = send(api, sid, type="plug", values=w["vars"])
    assert r["plug_result"]["left"] == "45" and not r["plug_result"]["same"] and r["ui"]["mode"] == "fix"
    r = send(api, sid, type="submit_fix", text="x = 5 or x + 4 = 5")     # same belief again -> which rule is true?
    assert r["ui"]["mode"] == "choice"
    texts = {o["text"] for o in r["ui"]["options"]}
    assert texts == {"If A × B = 5, then A = 5 or B = 5", "Only when A × B = 0 can we say A = 0 or B = 0"}
    true = next(o for o in r["ui"]["options"] if "Only when" in o["text"])
    r = send(api, sid, type="choose", option=true["id"])
    assert r["ui"]["mode"] == "fix"
    r = send(api, sid, type="submit_fix", text="(x + 5)(x - 1) = 0")
    assert r["ui"]["mode"] == "final"
    r = send(api, sid, type="submit_final", text="x = 1 or x = -5")
    assert r["ui"]["mode"] == "teach_back"


def test_same_working_two_streams_by_behaviour(api):
    """Tejmul and Pukal hand in the SAME working (x = 5, -1). What they do decides the stream."""
    r = api.post("/api/session", json={**_payload("demo-speed"), "name": "Pukal"}).json()
    sid = r["session_id"]
    r = send(api, sid, type="tap_step", index=0)          # wrong line
    for _ in range(10):
        if r["ui"]["mode"] in ("final", "teach_back"):
            break
        if r["ui"]["mode"] == "plug":
            r = send(api, sid, type="plug", values=r["ui"]["widget"]["vars"])
        elif r["ui"]["mode"] == "choice":
            r = send(api, sid, type="choose", option=r["ui"]["options"][0]["id"])
        else:
            r = send(api, sid, type="message", text="pata nahi")
    assert r["state"]["track"] == "concept"
    if r["ui"]["mode"] == "final":
        r = send(api, sid, type="submit_final", text="x = -5 or x = 1")
    r = send(api, sid, type="message", text="pata nahi")
    rep = r["ui"]["summary"]["report"]
    assert rep["coach"]["type"] == "concept" and rep["coach"]["headline"].startswith("Pukal, your arithmetic is fine")
