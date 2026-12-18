"""Step 1 and 2 of the pipeline: read the work, then find and explain the break.

  photo/text --Gemini--> transcription + formalised question
             --SymPy-->  ground truth + first wrong step (deterministic)
             --Qdrant--> candidate misconceptions (hybrid search)
             --Gemini--> pick misconception + hypothesis of the student's thinking
             --SymPy-->  verify the LLM's proposed correct step
"""
from __future__ import annotations

import logging
from typing import Literal

from pydantic import BaseModel, Field

from . import checker, prompts, rag
from .checker import MathParseError, Problem
from .llm import LLMUnavailable, get_llm

log = logging.getLogger("tutor.understand")

Chapter = Literal["quadratics", "ap", "linear", "other"]
ErrorKind = Literal["slip", "procedural", "conceptual", "misread"]


class TranscribedStep(BaseModel):
    raw: str = Field(description="the line as written, may include LaTeX")
    math: str = Field(description="plain-text maths for this line")


class Transcription(BaseModel):
    question_text: str
    chapter: Chapter
    student_steps: list[TranscribedStep]
    problem_equations: list[str]
    unknowns: list[str]
    target: list[str]
    independent_answer: str
    legibility: Literal["clear", "partly", "unreadable"] = "clear"


class Diagnosis(BaseModel):
    misconception_id: str = Field(description="id from the candidate list, or 'none'")
    error_kind: ErrorKind
    student_thinking: str = Field(description="one sentence: what the student probably believed or did")
    correct_step: str = Field(description="what the student should have written at the wrong line")
    confidence: float = Field(ge=0, le=1)


# ------------------------------------------------------------------ read ---

def transcribe_photo(image: bytes, mime_type: str, question_hint: str = "") -> Transcription:
    return get_llm().json(prompts.TRANSCRIBE_PROMPT.format(question_hint=question_hint or "(none)"),
                          Transcription, system=prompts.TRANSCRIBE_SYSTEM, image=image, mime_type=mime_type,
                          temperature=0.0, tier="smart")


def formalise_text(question: str, steps: list[str]) -> Transcription:
    return get_llm().json(prompts.FORMALISE_PROMPT.format(question=question, steps="\n".join(steps)),
                          Transcription, system=prompts.TRANSCRIBE_SYSTEM, temperature=0.0, tier="smart")


# --------------------------------------------------------------- analyse ---

def problem_from(t: Transcription | dict) -> Problem:
    d = t.model_dump() if isinstance(t, BaseModel) else t
    return Problem(d["problem_equations"], d["unknowns"], d["target"])


def cross_check(truth: checker.Truth, independent_answer: str) -> bool | None:
    """Self-consistency: SymPy's answer (from the LLM's formalisation) vs the LLM's own answer.
    Disagreement means the question was probably formalised wrongly -> ask the student to confirm."""
    try:
        return checker.check_answer(checker.parse_step(independent_answer), truth)
    except MathParseError:
        return None


def step_features(prev: str, broken: str) -> list[str]:
    """Describe *what changed* between two steps in words, using SymPy, to sharpen retrieval.
    E.g. (x+3)^2 = 49 -> x^2 + 9 = 49 gives "square of a bracket expanded; middle term 6*x missing"."""
    import sympy as sp

    feats: list[str] = []
    try:
        p, b = checker.parse_step(prev), checker.parse_step(broken)
    except MathParseError:
        return feats
    pe = [r.lhs - r.rhs for r in p.relations if r.lhs is not None]
    be = [r.lhs - r.rhs for r in b.relations if r.lhs is not None]
    if any(e.has(sp.Pow) and any(isinstance(q, sp.Pow) and isinstance(q.base, sp.Add) and q.exp == 2
                                 for q in sp.preorder_traversal(e)) for e in pe):
        feats.append("square of a bracket (x+k)^2 expanded")
    if any(any(isinstance(q, sp.Mul) and any(isinstance(a, sp.Add) for a in q.args) for q in sp.preorder_traversal(e))
           for e in pe):
        feats.append("bracket multiplied out (distribution)")
    if b.logic == "or" and len(p.relations) == 1 and p.relations[0].lhs is not None:
        r0 = p.relations[0]
        if r0.rhs != 0 and isinstance(sp.factor(r0.lhs), sp.Mul) and r0.lhs.free_symbols:
            # x(x + 4) = 5 -> x = 5 or x + 4 = 5: "each factor = 0" used when the product is not zero
            feats.append("factor equal to a non-zero number; product is not zero, zero-product rule misused")
        elif any(isinstance(sp.factor(e), sp.Mul) for e in pe):
            feats.append("roots read from factors, sign of roots")
    if any(e.has(sp.sqrt) for e in be) or "±" in broken or "sqrt" in broken:
        feats.append("square root taken, ± plus minus")
    if len(pe) == 1 and len(be) == 1:
        diff = sp.expand(pe[0] - be[0])
        if diff != 0 and len(sp.Add.make_args(diff)) == 1 and diff.free_symbols:
            feats.append(f"term {sp.sstr(diff)} missing or dropped, middle term missing")
        elif diff != 0 and not diff.free_symbols:
            feats.append("constant changed, arithmetic or sign slip")
        ratio = sp.simplify(pe[0] / be[0]) if be[0] != 0 else None
        if ratio is not None and ratio.is_number and ratio not in (1, -1):
            feats.append("only some terms scaled/divided")
    for r in b.relations:
        if r.lhs is not None and isinstance(r.lhs, sp.Symbol) and "_" in r.lhs.name:
            n = r.lhs.name.split("_", 1)[1]
            dsym = sp.Symbol("d")
            if n.isdigit() and r.rhs.has(dsym) and sp.expand(r.rhs).coeff(dsym) == int(n):
                feats.append("nth term a + nd used instead of a + (n-1)d")
    return feats


def _tokens(text: str) -> list[str]:
    import re

    return re.findall(r"\d+\.?\d*|[A-Za-z_]\w*|\S", checker.normalise(text).replace(" ", ""))


def looks_like_miscopy(question_eq: str, first_line: str) -> bool:
    """A misread/miscopied question keeps the question's token sequence with exactly ONE token
    changed, added or dropped (x^2 - 5x + 6 -> x^2 + 5x + 6). Real algebra moves (transposing,
    expanding, dividing) change several tokens, so they are not misreads."""
    import difflib

    a, b = _tokens(question_eq), _tokens(first_line)
    ops = [o for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if o[0] != "equal"]
    return len(ops) == 1 and max(o[2] - o[1] for o in ops) <= 1 and max(o[4] - o[3] for o in ops) <= 1


def diagnose(question: str, chapter: str, steps: list[str], problem: Problem) -> dict:
    truth = checker.solve_problem(problem)
    analysis = checker.analyse(steps, truth)
    result: dict = {"analysis": analysis.to_dict(), "chapter": chapter}
    i = analysis.first_wrong

    if i is None:
        if analysis.answer_correct:
            result.update(status="correct")
            return result
        # every checkable step is fine, but the answer is incomplete or a step was unreadable
        bad = [v for v in analysis.verdicts if v.status in ("unparseable", "unverifiable")]
        i = bad[0].index if bad else len(steps) - 1
        result.update(status="incomplete")
    else:
        result.update(status="wrong")

    prev = steps[i - 1] if i > 0 else question
    broken = steps[i]
    reason = analysis.verdicts[i].reason
    if i > 0:
        feats = step_features(prev, broken)
    else:
        # A wrong first line is a *misread* only if it restates the question (same unknowns);
        # otherwise it's the student's first real move (e.g. "d = 10 - 7"), so compare with the question.
        feats = step_features(problem.equations[0], broken) if problem.equations else []
        if problem.equations and looks_like_miscopy(problem.equations[0], broken):
            feats.append("first line differs from question, misread")
    query = f"{chapter}: student went from '{prev}' to '{broken}'. {reason}. {'; '.join(feats)}"
    hits = rag.find_misconceptions(query, chapter if chapter != "other" else "general", limit=5)
    result.update(first_wrong=i, broken=broken, prev=prev, reason=reason, features=feats, query=query,
                  retrieved=[{"id": h.id, "score": round(h.score, 4)} for h in hits])

    diag: Diagnosis | None = None
    try:
        diag = get_llm().json(
            prompts.DIAGNOSE_PROMPT.format(
                question=question, chapter=chapter,
                steps="\n".join(f"{k + 1}. {s}" for k, s in enumerate(steps)),
                broken_no=i + 1, reason=reason, prev=prev, broken=broken, answer=truth.answer_text(),
                candidates="\n".join(f"{h.id}: {h.data['title']} — {h.data['pattern']}" for h in hits)),
            Diagnosis, system=prompts.DIAGNOSE_SYSTEM, temperature=0.1, tier="smart")
    except LLMUnavailable:
        pass

    if diag is None:  # offline / failure: trust retrieval's top hit, SymPy's position heuristics
        top = hits[0].data if hits else rag.bank_by_id()["GEN-ARITH-SLIP"]
        kind = top["error_kind"]
        diag = Diagnosis(misconception_id=top["id"], error_kind=kind,
                         student_thinking=top["description"], correct_step="", confidence=0.4)

    # Never trust the LLM's proposed fix blindly: verify it.
    correct_step_ok = False
    if diag.correct_step:
        correct_step_ok = checker.check_text_step(diag.correct_step, truth)["status"] == "ok"
    misconception = rag.bank_by_id().get(diag.misconception_id)
    if misconception is None and hits:
        misconception = hits[0].data
    concepts = rag.find_concepts(f"{misconception['title'] if misconception else ''} {broken}",
                                 chapter if chapter != "other" else "quadratics")
    result.update(
        misconception=misconception,
        error_kind=diag.error_kind,
        student_thinking=diag.student_thinking,
        correct_step=diag.correct_step if correct_step_ok else None,
        llm_confidence=diag.confidence,
        concepts=[c.data for c in concepts],
    )
    return result
