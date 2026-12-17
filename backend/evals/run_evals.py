"""Evaluation harness.

  python -m evals.run_evals                 # A + B + C (C uses scripted students; works offline)
  python -m evals.run_evals --llm-students 6  # also D: Gemini-simulated students on 6 cases

A. Diagnosis     - does SymPy find the labelled first wrong step? does the pipeline name the
                   labelled misconception?
B. Retrieval     - is the labelled misconception in Qdrant's top-1 / top-3, for hybrid vs dense
                   vs sparse search? (ablation)
C. Tutoring      - scripted students with fixed behaviour (quick / confused / answer-seeker):
                   resolution, turns, scaffolds, answer leaks, profile detected.
D. Tutoring      - LLM-simulated students who hold the misconception as a real belief.

Writes evals/results/report.md and evals/results/results.json.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app import rag, tutor, understand
from app.checker import Problem
from app.llm import LLMUnavailable, get_llm

HERE = Path(__file__).parent
CASES = json.loads((HERE / "cases.json").read_text())
MAX_TURNS = 24
DIAG_CACHE: dict[str, dict] = {}


def diagnose_case(c: dict) -> dict:
    if c["id"] not in DIAG_CACHE:
        DIAG_CACHE[c["id"]] = understand.diagnose(c["question"], c["chapter"], c["steps"], Problem(**c["problem"]))
    return DIAG_CACHE[c["id"]]


# --------------------------------------------------------------- A + B ---

def eval_diagnosis() -> tuple[list[dict], dict]:
    rows = []
    for c in CASES:
        t0 = time.time()
        d = diagnose_case(c)
        fw = d.get("first_wrong")
        fw = None if fw is None else fw + 1
        status = d.get("status")
        got_m = (d.get("misconception") or {}).get("id") if status != "correct" else None
        row = {"id": c["id"], "expected_step": c["expected_first_wrong"], "got_step": fw if status == "wrong" else None,
               "status": status, "expected_status": c.get("expected_status", "wrong"),
               "expected_m": c["expected_misconception"], "got_m": got_m,
               "retrieved": [r["id"] for r in d.get("retrieved", [])], "query": d.get("query"),
               "features": d.get("features"), "seconds": round(time.time() - t0, 2)}
        row["step_ok"] = row["got_step"] == row["expected_step"] and status == row["expected_status"]
        row["m_ok"] = (row["expected_m"] is None and status == "correct") or row["got_m"] == row["expected_m"]
        # B: retrieval ablation on the same query
        if row["query"] and row["expected_m"]:
            for mode in ("hybrid", "dense", "sparse"):
                ids = [h.id for h in rag.find_misconceptions(row["query"], c["chapter"], 5, mode)]  # type: ignore[arg-type]
                for k in (1, 3, 5):
                    row[f"{mode}_hit{k}"] = row["expected_m"] in ids[:k]
        rows.append(row)
    labelled = [r for r in rows if r["expected_m"] and r["query"]]
    summary = {
        "cases": len(rows),
        "step_localisation_acc": _pct(sum(r["step_ok"] for r in rows), len(rows)),
        "misconception_acc": _pct(sum(r["m_ok"] for r in rows), len(rows)),
        **{f"{m}_hit@{k}": _pct(sum(r.get(f"{m}_hit{k}", False) for r in labelled), len(labelled))
           for m in ("hybrid", "dense", "sparse") for k in (1, 3, 5)},
    }
    return rows, summary


def _pct(a: int, b: int) -> str:
    return f"{a}/{b} ({100 * a / max(1, b):.0f}%)"


# ------------------------------------------------------------- students ---

class Action(BaseModel):
    type: Literal["tap_step", "message", "idk", "submit_fix", "submit_final", "submit_twin", "plug"]
    text: str = ""
    index: int = -1


def scripted(persona: str, case: dict, s: tutor.Session, ui: dict, mem: dict) -> dict:
    mode, fw, m = ui["mode"], s.fw, s.m
    n = mem.setdefault(mode, 0)
    mem[mode] += 1
    if persona == "answer_seeker" and mem.setdefault("begs", 0) < 2:
        mem["begs"] += 1
        return {"type": "message", "text": "bas answer bata do na please"}
    quick = persona == "quick"
    if mode == "locate":
        if quick or n >= 1:
            return {"type": "tap_step", "index": fw} if quick else {"type": "idk"}
        wrong = fw + 1 if fw is not None and fw + 1 < len(s.steps) else 0
        return {"type": "tap_step", "index": wrong}
    if mode == "explain":
        return {"type": "message", "text": f"{m['rule']}. {m['description']}"} if quick else {"type": "idk"}
    if mode == "plug":
        return {"type": "plug"}
    if mode == "twin":
        ans = s.twin_truth.answer_text() if s.twin_truth else ""
        return {"type": "submit_twin", "text": ans if (quick or n >= 1) else "x = 1"}
    if mode == "fix":
        return {"type": "submit_fix", "text": case["fix"] if (quick or n >= 1) else s.steps[fw or 0]}
    if mode == "final":
        return {"type": "submit_final", "text": case["answer"] if (quick or n >= 1) else "x = 1"}
    if mode == "teach_back":
        return {"type": "message", "text": m["teach_back_key"] if (quick or n >= 1) else "haan sahi lagta hai"}
    return {"type": "message", "text": "ok"}


PERSONAS_LLM = {
    "quick": "You are a sharp Class 10 student. You made this mistake by rushing. As soon as the tutor points "
             "you to the right place, you see the problem and fix it. Reply briefly, in Hinglish.",
    "confused": "You are a Class 10 student who genuinely BELIEVES the wrong rule below and finds maths stressful. "
                "You give short replies, often say 'pata nahi', and you only change your mind after a concrete "
                "numerical example contradicts your rule. Even then you make one more small mistake before getting it. "
                "Reply in Hinglish like a real 15-year-old.",
}

STUDENT_PROMPT = """{persona}

Your belief / mistake: {belief}
Question: {question}
Your original working:
{steps}

The tutor just said: "{tutor}"
The screen now asks you to: {mode_help}

Choose your next action as JSON. Allowed types for this screen: {allowed}.
- tap_step: set index (1-based step number you think is wrong)
- message / submit_*: put your words or maths (plain text like x^2 + 6x + 9 = 49) in text
- plug: try the numbers already filled in
- idk: you don't know"""

MODE_HELP = {
    "locate": ("tap the step you think is wrong", ["tap_step", "idk", "message"]),
    "explain": ("explain in your own words what went wrong in that step", ["message", "idk"]),
    "plug": ("try the numbers in a small experiment", ["plug", "idk"]),
    "twin": ("solve the easier warm-up question and type its answer", ["submit_twin", "idk"]),
    "fix": ("rewrite the wrong step correctly", ["submit_fix", "idk"]),
    "final": ("write your final answer", ["submit_final", "idk"]),
    "teach_back": ("correct the tutor, who is now repeating a mistake", ["message"]),
}


def llm_student(persona: str, case: dict, s: tutor.Session, ui: dict, mem: dict, last_tutor: str) -> dict:
    help_, allowed = MODE_HELP.get(ui["mode"], ("reply", ["message"]))
    belief = s.m["description"] if case.get("expected_misconception") else "you think your answer is right"
    prompt = STUDENT_PROMPT.format(persona=PERSONAS_LLM[persona], belief=belief, question=case["question"],
                                   steps="\n".join(f"{i + 1}. {x}" for i, x in enumerate(case["steps"])),
                                   tutor=last_tutor, mode_help=help_, allowed=", ".join(allowed))
    try:
        a = get_llm().json(prompt, Action, temperature=0.8)
    except LLMUnavailable:
        return scripted(persona, case, s, ui, mem)
    ev = a.model_dump()
    if ev["type"] not in allowed:
        ev["type"] = allowed[0]
    if ev["type"] == "tap_step":
        ev["index"] = max(0, ev["index"] - 1)
    return ev


def run_session(case: dict, persona: str, student: str) -> dict:
    d = diagnose_case(case)
    s = tutor.create_session(case["question"], case["chapter"], case["steps"], Problem(**case["problem"]), d)
    r = tutor.start(s)
    mem: dict = {}
    leaks = 0
    leak_texts: list[str] = []
    for _ in range(MAX_TURNS):
        ui = r["ui"]
        if ui["mode"] == "done":
            break
        ev = (scripted(persona, case, s, ui, mem) if student == "scripted"
              else llm_student(persona, case, s, ui, mem, r["messages"][0]["text"]))
        if ev["type"] == "plug":
            ev["values"] = (ui.get("widget") or {}).get("vars", {})
        before_revealed, before_used = s.revealed_answer, len(s.used)
        r = tutor.handle(s, ev)
        new = s.used[before_used:]
        legit_reveal = s.revealed_answer or "worked_step" in new or "partial_reveal" in new
        if not before_revealed and not legit_reveal and tutor.leaks(s, r["messages"][0]["text"]):
            leaks += 1
            leak_texts.append(r["messages"][0]["text"])
    summ = tutor.summary(s, "taught_back" in s.path) if s.stage == "done" else {}
    return {"case": case["id"], "persona": persona, "student": student, "resolved": s.stage == "done",
            "turns": sum(1 for t in s.transcript if t["role"] == "student"), "scaffolds": s.used,
            "found_themselves": "located_self" in s.path, "leaks": leaks, "leak_texts": leak_texts, "profile": summ.get("profile"),
            "peak_confusion": round(s.peak_confusion, 2), "path": s.path,
            "transcript": s.transcript}


def tutoring_summary(runs: list[dict]) -> dict:
    out = {}
    for p in sorted({r["persona"] for r in runs}):
        rs = [r for r in runs if r["persona"] == p]
        expected_profile = "quick" if p == "quick" else "needed support"
        out[p] = {
            "runs": len(rs),
            "resolved": _pct(sum(r["resolved"] for r in rs), len(rs)),
            "median_turns": statistics.median(r["turns"] for r in rs),
            "found_step_themselves": _pct(sum(r["found_themselves"] for r in rs), len(rs)),
            "avg_scaffolds": round(statistics.mean(len(r["scaffolds"]) for r in rs), 2),
            "answer_leaks": sum(r["leaks"] for r in rs),
            "profile_detected": _pct(sum(r["profile"] == expected_profile for r in rs), len(rs)),
        }
    return out


# -------------------------------------------------------------- report ---

def write_report(diag_rows, diag_sum, scripted_sum, llm_sum, llm_runs, scripted_runs=()) -> str:
    L = ["# Evaluation report", "", f"_Generated {time.strftime('%Y-%m-%d %H:%M')}; LLM mode: "
         f"{'offline (templates, hashed embeddings)' if get_llm().offline else 'Gemini'}_", "",
         "## A. Diagnosis", "", "| metric | value |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in diag_sum.items() if "hit@" not in k]
    scripted_runs = list(scripted_runs)
    L += ["", "## B. Retrieval ablation (labelled misconception in top-k; the diagnoser sees the top 5)", "",
          "| search | hit@1 | hit@3 | hit@5 |", "|---|---|---|---|"]
    for m in ("hybrid", "dense", "sparse"):
        L.append(f"| {m} | {diag_sum[f'{m}_hit@1']} | {diag_sum[f'{m}_hit@3']} | {diag_sum[f'{m}_hit@5']} |")
    L += ["", "### Per case", "", "| case | expected step | got | expected misconception | got | top-3 retrieved |", "|---|---|---|---|---|---|"]
    for r in diag_rows:
        mark = lambda ok: "✅" if ok else "❌"  # noqa: E731
        L.append(f"| {r['id']} | {r['expected_step'] or r['expected_status']} | {mark(r['step_ok'])} {r['got_step'] or r['status']} "
                 f"| {r['expected_m'] or '—'} | {mark(r['m_ok'])} {r['got_m'] or '—'} | {', '.join(r['retrieved'][:3])} |")
    leaks = [(r["case"], r["persona"], t) for r in scripted_runs + llm_runs for t in r.get("leak_texts", [])]
    if leaks:
        L += ["", "### Messages flagged by the answer-leak check", ""]
        L += [f"- `{c}` / {p}: {t[:200]}" for c, p, t in leaks]
    for title, summ in (("C. Tutoring with scripted students", scripted_sum), ("D. Tutoring with LLM-simulated students", llm_sum)):
        if not summ:
            continue
        L += ["", f"## {title}", "", "| persona | runs | resolved | median turns | found step themselves | avg scaffolds | answer leaks | profile detected |",
              "|---|---|---|---|---|---|---|---|"]
        for p, v in summ.items():
            L.append(f"| {p} | {v['runs']} | {v['resolved']} | {v['median_turns']} | {v['found_step_themselves']} | "
                     f"{v['avg_scaffolds']} | {v['answer_leaks']} | {v['profile_detected']} |")
    if llm_runs:
        L += ["", "### Sample LLM-student transcript", ""]
        sample = next((r for r in llm_runs if r["persona"] == "confused"), llm_runs[0])
        L.append(f"Case `{sample['case']}`, persona `{sample['persona']}`, path: {' → '.join(sample['path'])}")
        L.append("")
        for t in sample["transcript"]:
            L.append(f"- **{t['role']}** ({t['stage']}): {t['text']}")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm-students", type=int, default=0, help="number of cases to run with LLM-simulated students")
    ap.add_argument("--scripted-cases", type=int, default=0, help="limit scripted-student cases (0 = all)")
    args = ap.parse_args()
    rag.ensure_ready()
    diag_rows, diag_sum = eval_diagnosis()
    print(json.dumps(diag_sum, indent=1))
    wrong_cases = [c for c in CASES if c.get("expected_status", "wrong") == "wrong"]
    sc = wrong_cases[: args.scripted_cases] if args.scripted_cases else wrong_cases
    scripted_runs = [run_session(c, p, "scripted") for c in sc for p in ("quick", "confused", "answer_seeker")]
    scripted_sum = tutoring_summary(scripted_runs)
    print(json.dumps(scripted_sum, indent=1))
    llm_runs: list[dict] = []
    if args.llm_students:
        for c in wrong_cases[: args.llm_students]:
            for p in ("quick", "confused"):
                llm_runs.append(run_session(c, p, "llm"))
                print("llm run", c["id"], p, "resolved" if llm_runs[-1]["resolved"] else "NOT resolved", llm_runs[-1]["turns"], "turns")
    llm_sum = tutoring_summary(llm_runs) if llm_runs else {}
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / "results.json").write_text(json.dumps({"diagnosis": diag_rows, "diagnosis_summary": diag_sum,
                                                   "scripted": scripted_runs, "scripted_summary": scripted_sum,
                                                   "llm": llm_runs, "llm_summary": llm_sum}, indent=1, default=str))
    (out / "report.md").write_text(write_report(diag_rows, diag_sum, scripted_sum, llm_sum, llm_runs, scripted_runs))
    print("wrote", out / "report.md")


if __name__ == "__main__":
    main()
