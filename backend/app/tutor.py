"""The tutor: a policy (state machine) that decides WHAT to do; the LLM only decides HOW to say it.

Why not a free-form chatbot? Because the three things that matter here are not things a
prompt can guarantee: (1) the answer is never leaked before the student earns it, (2) the
next move adapts to evidence about the student, and (3) every claim about the maths is
verified. A small explicit policy gives all three and is testable offline.

Stages
  locate     -> student taps the step they think broke (hint ladder: region -> reveal)
  explain    -> student says in their own words what went wrong (LLM judge vs rubric)
  plug       -> "try your rule with numbers" widget (counterexample / substitute-back)
  twin       -> same idea, easier numbers, checked by SymPy
  fix        -> student rewrites the broken step, checked by SymPy
  final      -> student finishes the question, checked by SymPy
  teach_back -> roles flip: the AI makes the student's mistake, student must correct it
  done       -> summary card

Signals: `confusion` (0..3) rises with "idk", wrong attempts, very short replies and
frustration, and falls with correct moves. It changes the *order and size* of scaffolds
and the tone of messages, so the fast student and the stuck student get different lessons.
"""
from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Literal

import sympy as sp
from pydantic import BaseModel

from . import checker, prompts
from .checker import MathParseError, Problem, Truth
from .llm import LLMUnavailable, get_llm
from .rag import bank_by_id, load_concepts
from . import config
import json
from functools import lru_cache

IDK = re.compile(r"\b(idk|i don'?t know|dont know|no idea|pata nahi|nahi pata|nhi pata|pta nhi|samajh nahi|samjh nahi|"
                 r"samajh nhi|samjha nahi|confused|kuch nahi|no clue|help)\b|^\s*\?+\s*$|"
                 r"पता\s*नहीं|नहीं\s*पता|समझ\s*नहीं|मदद", re.I)
ANSWER_BEG = re.compile(r"\b(answer|ans|solution|jawab|uttar)\b.{0,30}\b(bata|batao|de do|dedo|tell|give|show|chahiye)\b|"
                        r"\b(tell|give|show|bata|batao)\b.{0,15}\b(answer|ans|solution|jawab)\b|"
                        r"just tell|bas bata|seedha bata|direct answer|(उत्तर|जवाब).{0,20}(बता|दे)", re.I)

# ------------------------------------------------------------------ language ---
# The tutor speaks the language the student picks. "auto" mirrors whatever the student writes in,
# starting in English until they have written something.
LANGS = ("en", "hinglish", "hi")
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_HINGLISH_WORDS = re.compile(
    r"\b(hai|hain|nahi|nhi|kya|kyu|kyun|kyunki|toh|mujhe|mera|meri|maine|karo|kar|kiya|kiye|liya|diya|ka|ki|ke|ko|"
    r"tha|thi|aur|bhi|yeh|ye|woh|wo|lagta|lagti|samajh|samjha|bhaiya|haan|accha|acha|kaise|kahan|galat|sahi|"
    r"batao|bata|hoga|hota|matlab|dono|wala|wali|par|mein|abhi|phir)\b", re.I)
_ENGLISH_WORDS = re.compile(
    r"\b(the|is|are|was|i|you|it|because|so|should|not|why|what|how|wrong|right|think|know|this|that|and|of|"
    r"we|my|me|did|do|does|can|square|squared|minus|plus|times|both|sides|but|when|then|get|got|don't|dont)\b", re.I)


def detect_lang(text: str, fallback: str) -> str:
    """Which language a student message is in. Pure maths ("x = 7") keeps the previous guess."""
    if _DEVANAGARI.search(text):
        return "hi"
    h, e = len(_HINGLISH_WORDS.findall(text)), len(_ENGLISH_WORDS.findall(text))
    if h > e:
        return "hinglish"
    if e > h:
        return "en"
    return fallback
FRUSTRATED = re.compile(r"(bore|boring|too hard|mushkil|irritat|ugh|😭|😡|😤|!!!|hate|nahi ho raha|nhi ho rha|"
                        r"give up|giving up|i quit|chhod do|chod do|chhodo|nahi hoga|nhi hoga|can'?t do (it|this)|"
                        r"i'?m (so )?(dumb|stupid)|i am (so )?(dumb|stupid)|thak gaya|thak gayi|bekaar|"
                        r"haar maan|haar gaya|too difficult|so hard|छोड़|नहीं होगा|बोर|थक गया|हार|मुश्किल)", re.I)
# "My step is right." The student defends their work: don't argue, hand them a test.
DEFEND = re.compile(r"\b(my|mera|meri|mere|all|sab|saare|saari|every)\b.{0,25}\b(right|correct|sahi|theek|thik)\b|"
                    r"\bnothing (is )?wrong\b|\bno (mistake|galti|error)\b|\b(koi )?galti nahi\b|"
                    r"\bi'?m (right|correct)\b|\bi am (right|correct)\b|सब\s*सही|कोई\s*गलती\s*नहीं|गलती\s*नहीं", re.I)
NOT_DEFENCE = re.compile(r"\b(but|par|pr|lekin|should|chahiye|instead|except|siway|sivay|missing|wrong at|galat)\b", re.I)
# A real question ("why is there a 2ab?") deserves an answer before the task continues.
QUESTION = re.compile(r"^\s*(why|how|kyu|kyun|kyon|kaise|matlab|samjhao|explain|what is|what's|what does|what do|"
                      r"kya matlab|kya hota)\b|\b(why|kyun|kyu|kaise|how come)\b[^.]*\?\s*$|^\s*(क्यों|कैसे|मतलब|समझाओ)", re.I)
# "Which line do I fix?", "i mean the main problem": a question about the task itself, not about the maths.
CLARIFY = re.compile(r"^\s*(which|where|what should|what do i|what am i|kaun ?sa|kaun ?si|kidhar|kahan|kya likh|"
                     r"i mean|matlab main|main problem|original question)\b|कौन ?सा|कौन ?सी|कहाँ", re.I)
# Right, but unsure ("maybe the 2ab is missing?"): confirm it so they learn to trust their reasoning.
HEDGE = re.compile(r"\b(maybe|perhaps|i think|i guess|not sure|probably|shayad|lagta hai|sure nahi)\b|शायद|लगता", re.I)
SHOW_ME = re.compile(r"\b(show me|picture|diagram|draw it|visual|dikhao|dikha do|chitra)\b|दिखाओ|चित्र", re.I)
STEP_REF = re.compile(r"(?:step|line|stp)\s*#?\s*(\d+)|^\s*(\d+)\s*$", re.I)


# Words that can legitimately appear inside a maths answer ("x = 2 or x = 3").
_MATH_WORDS = {"or", "and", "aur", "ya", "sqrt", "root", "pm"}


def _is_chat(text: str) -> bool:
    """A sentence typed where a maths line is expected ("i mean the main problem"), not an attempt."""
    words = [w for w in re.findall(r"[A-Za-z\u0900-\u097F]{2,}", text) if w.lower() not in _MATH_WORDS]
    if len(words) < 2:
        return False
    try:
        checker.parse_step(text)
        return False
    except MathParseError:
        return True


class Explanation(BaseModel):
    what_happened: str
    why_wrong: str
    remember: str


class Judgement(BaseModel):
    verdict: Literal["correct", "partial", "incorrect"]
    missing: str = ""


@dataclass
class Session:
    id: str
    question: str
    chapter: str
    steps: list[str]
    problem: Problem
    truth: Truth
    diag: dict
    stage: str = "locate"
    hint_level: int = 0
    confusion: float = 0.0
    peak_confusion: float = 0.0
    attempts: dict = field(default_factory=lambda: {"locate": 0, "explain": 0, "fix": 0, "twin": 0, "final": 0, "teach": 0})
    used: list[str] = field(default_factory=list)  # scaffolds used, in order
    step_states: list[str] = field(default_factory=list)  # unknown | ok | wrong | carried
    path: list[str] = field(default_factory=list)
    transcript: list[dict] = field(default_factory=list)
    revealed_step: bool = False
    revealed_answer: bool = False
    twin_truth: Truth | None = None
    name: str = ""              # the student's first name, for a personal tone and report
    lang: str = "auto"          # what the student picked: auto | en | hinglish | hi
    auto_lang: str = "en"       # what "auto" currently resolves to
    last_ui: dict | None = None
    mood: str = ""              # "frustrated" for the next message only: opens with empathy, shrinks the task
    choice: list[dict] | None = None  # the "which one is true?" options, with the answer kept server-side
    responses: list[dict] = field(default_factory=list)  # every answer, marked: the student's report card
    corrected: str = ""  # the student's own corrected version of the broken line
    created: float = field(default_factory=time.time)

    # convenience
    @property
    def fw(self) -> int | None:
        return self.diag.get("first_wrong")

    @property
    def m(self) -> dict:
        m = self.diag.get("misconception") or bank_by_id()["GEN-ARITH-SLIP"]
        if m.get("id") in _OWN_BRACKET:  # say it with the student's own bracket, not the KB's (x+3)
            if "_own_m" not in self.diag:
                self.diag["_own_m"] = _own_bracket(self, m)
            return self.diag["_own_m"] or m
        if "{" in m.get("probe", ""):  # "A × B = {rhs}", "{wrong} ko daal ke dekho": in the student's own numbers
            if "_own_m" not in self.diag:
                r = _prev_relation(self)
                var = self.truth.univariate
                self.diag["_own_m"] = {**m, "probe": m["probe"].format(
                    rhs=sp.sstr(r.rhs) if r is not None and r.rhs != 0 else "6",
                    wrong=f"{var} = {_student_value(self, var)}" if var is not None else "Apna answer")}
            return self.diag["_own_m"]
        return m

    @property
    def kind(self) -> str:
        return self.diag.get("error_kind") or self.m["error_kind"]


SESSIONS: dict[str, Session] = {}


# ------------------------------------------------------------ utilities ---

def _bump(s: Session, delta: float) -> None:
    s.confusion = max(0.0, min(3.0, s.confusion + delta))
    s.peak_confusion = max(s.peak_confusion, s.confusion)


def _forbidden(s: Session) -> list[re.Pattern]:
    """Strings that would leak the answer or the fix before the student earns it."""
    pats: list[re.Pattern] = []
    for sol in s.truth.solutions:
        for t in s.truth.target:
            if t in sol:
                v = sp.sstr(sol[t])
                pats.append(re.compile(rf"{re.escape(str(t))}\s*=\s*{re.escape(v)}(?![\d.])"))
                if len(v.lstrip("-")) >= 2 or v.startswith("-"):
                    pats.append(re.compile(rf"(?<![\w.]){re.escape(v)}(?![\w.])"))
    cs = s.diag.get("correct_step")
    if cs:
        pats.append(re.compile(re.escape(cs.replace(" ", "")).replace(r"\ ", "")))
    return pats


def leaks(s: Session, text: str) -> bool:
    if s.revealed_answer:
        return False
    for own in sorted(s.steps + [s.question], key=len, reverse=True):  # quoting their own work / the question is fine
        text = text.replace(own, " ")
    compact = text.replace(" ", "")
    return any(p.search(text) or p.search(compact) for p in _forbidden(s))


def lang_of(s: Session) -> str:
    return s.auto_lang if s.lang == "auto" else s.lang


def in_language(text: str, lang: str) -> bool:
    """Cheap check that a message is really in `lang` (models drift back to Hinglish, or half-translate)."""
    hinglish_words = len(_HINGLISH_WORDS.findall(text))
    if lang == "hi":  # a few English maths words ("square", "step") are fine; whole English phrases are not
        return bool(_DEVANAGARI.search(text)) and hinglish_words <= 1 and len(_ENGLISH_WORDS.findall(text)) <= 2
    if lang == "en":
        return not _DEVANAGARI.search(text) and hinglish_words <= 1
    return not _DEVANAGARI.search(text)


def localise(s: Session, text: str, lang: str, reveal: bool) -> str:
    """Rewrite an already-checked message into `lang`. Keeps the original if that can't be done safely."""
    prompt = prompts.LOCALISE_PROMPT.format(language=prompts.LANGUAGE_STYLE[lang], language_name=prompts.LANGUAGE_NAME[lang],
                                            script_rule=prompts.SCRIPT_RULE[lang], text=text)
    for _ in range(2):
        try:
            out = get_llm().text(prompt, system=prompts.LOCALISE_SYSTEM, temperature=0.2)
        except LLMUnavailable:
            return text
        out = (out or "").replace("$", "")
        if out and len(out) <= 700 and in_language(out, lang) and (reveal or leaks(s, text) or not leaks(s, out)):
            return out
        # One retry, pointing at what was left untranslated.
        prompt = (prompt + f"\n\nYour previous attempt was not fully in {prompts.LANGUAGE_NAME[lang]}:\n{out}\n"
                  "Translate every word this time (maths expressions stay as they are).")
    return text


def _tr(s: Session, text: str) -> str:
    """A fixed (Hinglish) line in the student's language; no model call when it already fits."""
    lang = lang_of(s)
    return text if in_language(text, lang) else localise(s, text, lang, False)


def say(s: Session, instruction: str, template: str, facts: dict | None = None,
        student: str = "", reveal: bool = False) -> str:
    """LLM writes the message in persona; template (Hinglish) is the verified fallback."""
    lang = lang_of(s)
    facts = dict(facts or {})
    facts.setdefault("question", s.question)
    if s.name:
        facts.setdefault("student_name", f"{s.name} (use the name now and then, not in every message)")
    if s.mood == "frustrated":
        done = progress(s)
        facts["progress_so_far"] = "; ".join(done) or "they started and stayed with it"
        instruction = ("The student sounds frustrated or wants to give up. Open with ONE short, warm line that names "
                       "the feeling and the progress they have already made, and promise the next step is small. "
                       "Then: " + instruction)
        template = ("Koi baat nahi, yeh mushkil lagna normal hai 🙂 " +
                    (f"Tum already {done[0]}. " if done else "") + "Ab bas ek chhota sa step. " + template)
    text = ""
    try:
        text = get_llm().text(
            prompts.RENDER_PROMPT.format(
                instruction=instruction,
                facts="\n".join(f"- {k}: {v}" for k, v in facts.items()),
                student=student or "(none)", confusion=round(s.confusion, 1), reveal=str(reveal).lower(),
                language=prompts.LANGUAGE_STYLE[lang], language_name=prompts.LANGUAGE_NAME[lang]),
            system=prompts.persona(lang), temperature=0.7)
    except LLMUnavailable:
        text = ""
    text = (text or "").replace("$", "")  # no LaTeX in a chat bubble
    if not text or len(text) > 600 or (not reveal and leaks(s, text)):
        text = template
    if not reveal and leaks(s, text):
        # Even our own templates can leak: a knowledge-base example may coincide with this
        # student's exact question. Fall back to the rule alone.
        text = f"Ek hint: {s.m['rule'].rstrip('.')}. Is rule ko apne step par lagao aur dobara try karo 🙂"
    # Templates are written in Hinglish, and the model sometimes drifts back to it: fix either case.
    if not in_language(text, lang):
        text = localise(s, text, lang, reveal)
    return text


def judge(s: Session, context: str, key: str, answer: str) -> Judgement:
    try:
        return get_llm().json(prompts.JUDGE_PROMPT.format(context=context, key=key, answer=answer),
                              Judgement, system=prompts.JUDGE_SYSTEM, temperature=0.0)
    except LLMUnavailable:
        return _heuristic_judge(key, answer)


def _heuristic_judge(key: str, answer: str) -> Judgement:
    """Offline fallback: overlap of maths-y tokens and key words."""
    def toks(x: str) -> set[str]:
        return {t for t in re.findall(r"[a-z0-9^+\-*/]+", x.lower()) if len(t) > 1 or t.isdigit()}
    stop = {"the", "is", "a", "to", "of", "and", "it", "so", "should", "be", "not", "too", "by", "with"}
    k, a = toks(key) - stop, toks(answer) - stop
    if not a or (IDK.search(answer) and len(answer.split()) <= 6):
        return Judgement(verdict="incorrect", missing="asli galti kya hai?")
    overlap = len(k & a) / max(1, len(k))
    if overlap >= 0.35:
        return Judgement(verdict="correct")
    return Judgement(verdict="partial" if overlap > 0.1 else "incorrect", missing="asli galti kya hai?")


# ---------------------------------------------------------------- widgets ---

def _prev_relation(s: Session):
    """The (single) equation on the line before the mistake, e.g. x(x + 4) = 5."""
    try:
        st = checker.parse_step(s.diag.get("prev") or "")
    except MathParseError:
        return None
    r = st.relations[0] if len(st.relations) == 1 else None
    return r if r is not None and r.lhs is not None else None


def _own_line_widget(s: Session, ce: dict) -> dict | None:
    """Test the student's own answer on their own line: x = 5 in x(x + 4) = 5 gives 45, not 5."""
    r, var = _prev_relation(s), s.truth.univariate
    if r is None or var is None or r.rhs == 0:
        return None
    v = _student_value(s, var)
    rhs = sp.sstr(r.rhs)
    line = s.diag.get("prev")
    return {"left": sp.sstr(r.lhs), "right": rhs, "vars": {str(var): v},
            "prompt": f"Tumne {var} = {v} nikala. Apni hi line {line} mein {var} = {v} daal ke dekho: left side {rhs} aata hai?",
            "expect": "differ", "source": "own_line", "after": ce.get("after", "").format(rhs=rhs)}


def _plug_widget(s: Session) -> dict | None:
    ce = s.m.get("counterexample")
    if ce and ce.get("own_line") and (w := _own_line_widget(s, ce)):
        return w
    if ce:
        return {"left": ce["left"], "right": ce["right"], "vars": ce["vars"], "prompt": ce["prompt"],
                "expect": ce.get("expect", "differ"), "source": "misconception"}
    return _substitute_back(s)


def _substitute_back(s: Session) -> dict | None:
    """Generic test: plug the student's (wrong) answer into the original equation."""
    if s.truth.univariate is not None and s.problem.equations:
        try:
            st = checker.parse_step(s.problem.equations[0])
            r = st.relations[0]
            var = s.truth.univariate
            guess = _student_value(s, var)
            if isinstance(guess, float):
                guess = round(guess, 3)
            return {"left": sp.sstr(r.lhs), "right": sp.sstr(r.rhs), "vars": {str(var): guess},
                    "prompt": f"Apna answer {var} = {guess} original equation mein daal ke dekho. Dono side barabar aate hain?",
                    "expect": "differ", "source": "substitute_back"}
        except (MathParseError, IndexError):
            return None
    return None


def _student_value(s: Session, var: sp.Symbol) -> float | int:
    """The student's own WRONG value for var (plugging a value that happens to be a true root proves nothing)."""
    true_vals = {sp.nsimplify(sol[var]) for sol in s.truth.solutions if var in sol}
    for text in reversed(s.steps):
        try:
            st = checker.parse_step(text)
        except MathParseError:
            continue
        for r in st.relations:
            if r.lhs == var and not r.rhs.free_symbols:
                v = sp.nsimplify(r.rhs)
                if v in true_vals or not v.is_real:
                    continue
                return int(v) if v.is_integer else float(sp.N(v, 6))
    return 1 if 1 not in true_vals else 0


def _twin(s: Session) -> dict | None:
    t = s.m.get("twin")
    if not t:
        return None
    if s.twin_truth is None:
        s.twin_truth = checker.solve_problem(Problem(t["equations"], t["unknowns"], t["target"]))
    return {"question": t["question"]}


def _choice_options(s: Session) -> list[dict] | None:
    """'Which one is true?': the rule in the student's head vs the real one. Recognising is easier than
    recalling, so this is the step for a student who can't produce an answer yet (or is giving up)."""
    wrong = (s.m.get("pattern") or "").strip()
    right = re.split(r"\.\s|;\s*|,\s*not\b", s.m.get("rule") or "")[0].strip().rstrip(".")
    if (c := s.m.get("choice")) and (r := _prev_relation(s)) is not None:  # plain-words options, in their numbers
        wrong, right = (c["wrong"].format(rhs=sp.sstr(r.rhs)), c["right"].format(rhs=sp.sstr(r.rhs)))
    if s.kind == "misread" or "=" not in wrong or "=" not in right or s.m.get("id", "").startswith("GEN-"):
        return None
    opts = [(wrong, False), (right, True)]
    if int(s.id, 16) % 2:  # don't always put the true rule second
        opts.reverse()
    return [{"id": "ab"[i], "text": t, "correct": ok} for i, (t, ok) in enumerate(opts)]


def _scaffold_order(s: Session) -> list[str]:
    k = s.kind
    if k == "conceptual":
        order = ["plug", "twin", "choice", "concept"]
    elif k == "procedural":
        order = ["concept", "choice", "twin", "plug"]
    elif k == "misread":
        order = ["misread"]
    else:  # slip
        order = ["plug", "choice", "concept"]
    if s.confusion >= 2:  # very stuck: concrete before abstract, recognising before recalling
        order = sorted(order, key=lambda x: {"plug": 0, "choice": 1, "twin": 2}.get(x, 3))
    if s.mood == "frustrated":  # wants to quit: the smallest possible next move first
        order = sorted(order, key=lambda x: 0 if x == "choice" else 1)
    return [o for o in order if o not in s.used]


def _ui(s: Session, mode: str, **extra) -> dict:
    return {"mode": mode, "step_states": s.step_states,
            "highlight": s.fw if s.revealed_step else None, **extra}


def _kind_seen(s: Session) -> str:
    """The kind of mistake as the evidence shows it: a 'conceptual' diagnosis that the student found and
    explained at once was really a slip."""
    if s.kind == "misread":
        return s.kind
    if track(s) == "speed":
        return "slip"
    return "conceptual" if s.kind == "slip" else s.kind  # a "slip" they couldn't see or explain is a concept gap


def track(s: Session) -> str:
    """Which of the two streams this student is on, decided by evidence as the session goes.
    speed:   knows the idea, slipped while rushing -> find, fix, finish, teach back (no lessons).
    concept: the rule in their head is wrong      -> find, explain, understand (picture, experiment,
             easier twin), fix, finish, teach back."""
    if s.kind == "misread":
        return "speed"
    if s.kind == "slip":
        # Same mistake, different students: one who needed real help (couldn't find or explain it) has a
        # concept gap, whatever the mistake looks like on paper.
        struggled = s.peak_confusion >= 1.5 or bool([u for u in s.used if u != "visual"])
        return "concept" if struggled else "speed"
    if "located_self" in s.path and "explained_self" in s.path and s.peak_confusion < 1 \
            and not [u for u in s.used if u != "visual"]:
        return "speed"  # diagnosed as a concept mistake, but they found and explained it at once
    return "concept"


def public_state(s: Session) -> dict:
    """Shown in the 'behind the scenes' panel of the demo UI."""
    return {
        "stage": s.stage, "track": track(s), "confusion": round(s.confusion, 2), "peak_confusion": round(s.peak_confusion, 2),
        "hint_level": s.hint_level, "scaffolds_used": s.used, "path": s.path, "attempts": s.attempts,
        "language": {"chosen": s.lang, "speaking": lang_of(s)},
        "diagnosis": {
            "first_wrong_step": None if s.fw is None else s.fw + 1,
            "status": s.diag.get("status"),
            "reason": s.diag.get("reason"),
            "error_kind": s.kind,
            "misconception": s.m.get("id"), "misconception_title": s.m.get("title"),
            "student_thinking": s.diag.get("student_thinking"),
            "retrieved": s.diag.get("retrieved"),
            "verdicts": [{"step": v["index"] + 1, "status": v["status"], "reason": v["reason"],
                          "follows_from_previous": v["follows_from_previous"]}
                         for v in s.diag["analysis"]["verdicts"]],
            "correct_answer": s.diag["analysis"]["correct_answer"],
        },
    }


def progress(s: Session) -> list[str]:
    """What the student has already achieved, in their words, for encouragement that is true."""
    done = []
    if "located_self" in s.path:
        done.append("khud galat step dhoondh liya")
    elif s.revealed_step:
        done.append("jaan gaye ho ki gadbad kis step mein hai")
    if "plugged" in s.path:
        done.append("numbers se rule test kar liya")
    if "twin_solved" in s.path:
        done.append("warm-up solve kar liya")
    if "fixed_step" in s.path or "picked_true_rule" in s.path:
        done.append("sahi rule pehchaan liya")
    return done


def _log(s: Session, what: str, verdict: str) -> None:
    """Record one student move for the report: correct | partial | wrong | help | question | tried."""
    s.responses.append({"stage": s.stage, "what": what, "verdict": verdict})


def _reply(s: Session, text: str, ui: dict, extra: dict | None = None, visual: dict | None = None) -> dict:
    s.transcript.append({"role": "tutor", "text": text, "stage": s.stage})
    ui = {**ui, "visual_available": _visual(s) is not None and "visual" not in s.used and s.stage not in ("done", "teach_back")}
    s.last_ui = ui
    s.mood = ""
    msg = {"role": "tutor", "text": text, **({"visual": visual} if visual else {})}
    return {"session_id": s.id, "messages": [msg], "ui": ui,
            "state": public_state(s), "lang": lang_of(s), **(extra or {})}


# ---------------------------------------------------------------- visuals ---
# Pictures, not paragraphs. Each one is built from verified facts (the student's own lines, SymPy, or the
# knowledge base), never drawn by the LLM.

def _square_parts(s: Session) -> tuple[str, str] | None:
    """(x + 3)^2 in the line before the mistake -> ("x", "3")."""
    try:
        st = checker.parse_step(s.diag.get("prev") or s.question)
    except MathParseError:
        return None
    for r in st.relations:
        for e in (r.lhs, r.rhs):
            if e is None:
                continue
            for q in sp.preorder_traversal(e):
                if isinstance(q, sp.Pow) and isinstance(q.base, sp.Add) and q.exp == 2 and len(q.base.args) == 2:
                    var = [a for a in q.base.args if a.free_symbols]
                    num = [a for a in q.base.args if not a.free_symbols]
                    if len(var) == 1 and len(num) == 1:
                        return sp.sstr(var[0]), sp.sstr(abs(num[0]))
    return None


_OWN_BRACKET = {"Q-SQUARE-SUM": "+", "Q-SQUARE-DIFF": "-"}


def _poly(e) -> str:
    """x**2 + 4*x + 4 -> x^2 + 4x + 4"""
    return re.sub(r"(\d)\*([a-z])", r"\1\2", sp.sstr(e).replace("**", "^"))


def _own_bracket(s: "Session", m: dict) -> dict | None:
    """The probe and explanation of a bracket-squaring mistake, rewritten for the student's own bracket."""
    parts = _square_parts(s)
    if not parts:
        return None
    a, b = parts
    sign = _OWN_BRACKET[m["id"]]
    try:
        A, B = sp.sympify(a), sp.sympify(b)
    except (sp.SympifyError, TypeError):
        return None
    br = f"({a} {sign} {b})"
    cross = A * B if sign == "+" else -A * B
    full = _poly(sp.expand((A + B) ** 2 if sign == "+" else (A - B) ** 2))
    n = (s.fw or 0) + 1
    probe = f"Step {n} mein tumne {br}^2 ko kaise khola? Kya {br}^2 aur {br}{br} same hain?"
    if sign == "+":
        expl = (f"{br}^2 ka matlab hai {br}{br}. Isko kholo toh {_poly(A**2)} + {_poly(cross)} + {_poly(cross)} + "
                f"{_poly(B**2)} = {full} aata hai. Beech wala {_poly(2 * cross)} hi chhoot gaya tha.")
    else:
        expl = (f"{br}^2 ka matlab hai {br}{br} = {full}. Beech wala {_poly(2 * cross)} zaroori hai; "
                f"{_poly(A**2)} - {_poly(B**2)} toh ({a} - {b})({a} + {b}) hota hai, alag cheez.")
    return {**m, "probe": probe, "explanation": expl}


_OP_LABEL = [("square of a bracket", "opened the bracket"), ("roots read from factors", "read the roots from the factors"),
             ("distribution", "multiplied out the bracket"), ("square root", "took the square root"),
             ("nth term", "used the nth-term formula"), ("constant changed", "moved / worked out the numbers")]


def _op_label(s: Session) -> str:
    feats = " ".join(s.diag.get("features") or [])
    return next((lab for key, lab in _OP_LABEL if key in feats), "made a change here")


def _chain(s: Session, mode: str, region: list[int] | None = None) -> dict | None:
    """The student's working as a chain of lines joined by arrows, so they SEE where it broke.
    mode "region": arrows inside the suspect region get a "?"; mode "reveal": arrows before the break get
    a tick, the broken arrow a cross with "here is the mistake", and later arrows "carried forward"."""
    fw = s.fw
    if fw is None:
        return None
    lines, off = list(s.steps), 0
    if fw == 0:  # the very first line already disagrees with the question: show the question above it
        lines, off = [s.diag.get("prev") or s.question] + lines, 1
    marks = []
    for i in range(1, len(lines)):  # arrow i joins line i-1 to line i
        step = i - off  # index into s.steps of the line the arrow points to
        if mode == "region":
            lo, hi = region or (0, len(s.steps) - 1)
            marks.append("?" if lo <= step <= hi else "")
        else:
            marks.append("ok" if step < fw else "bad" if step == fw else "carried")
    return {"kind": "chain", "lines": lines, "marks": marks, "first_line_no": 1 - off,
            "label": _op_label(s) if mode == "reveal" else "", "mode": mode}


def _visual(s: Session) -> dict | None:
    """The picture that explains this misconception. Uses the student's own numbers only where that
    can't give the answer away; otherwise a simpler example."""
    mid = s.m.get("id", "")
    if mid in ("Q-SQUARE-SUM", "Q-SQUARE-DIFF"):
        a, b = _square_parts(s) or ("a", "b")
        return {"kind": "area", "a": a, "b": b, "sign": "-" if mid == "Q-SQUARE-DIFF" else "+",
                "caption": f"({a} {'-' if mid == 'Q-SQUARE-DIFF' else '+'} {b})² is a whole square: four pieces, not two."}
    if mid == "Q-SQRT-PLUSMINUS":
        return {"kind": "pm", "k": 9, "root": 3, "caption": "Two numbers square to 9: 3 and -3. Both are answers."}
    if mid == "Q-ROOT-SIGN":
        return {"kind": "zero", "factor": "x - 4", "good": 4, "bad": -4,
                "caption": "A factor is zero when you put in the number that cancels it: x - 4 needs x = 4."}
    if mid.startswith("AP-") and mid not in ("AP-SUM-FORMULA", "AP-SUM-VS-TERM", "AP-SUM-LAST-TERM"):
        nums = [int(n) for n in re.findall(r"-?\d+", s.question)[:3]]
        if len(nums) == 3 and nums[1] - nums[0] == nums[2] - nums[1] and nums[1] != nums[0]:
            a, d = nums[0], nums[1] - nums[0]
            return {"kind": "jumps", "a": a, "d": d, "terms": [a + i * d for i in range(4)],
                    "caption": f"To reach term 4 from term 1 you make 3 jumps of {d}. Term n needs (n - 1) jumps."}
    return None


def _auto_visual(s: Session) -> dict | None:
    v = _visual(s)
    if v and "visual" not in s.used:
        s.used.append("visual")
        return v
    return None


def _show_visual(s: Session, text: str = "") -> dict:
    """The student asked to see it: explain with a picture, then hand back the same task."""
    v = _visual(s)
    s.used.append("visual")
    s.path.append("visual")
    _log(s, "Asked to see it as a picture", "help")
    ui = s.last_ui or _ui(s, s.stage, **_stage_extras(s))
    msg = say(s, "Explain the idea using the picture shown under your message (describe what it shows in 2 short "
                 f"sentences: {v['caption']}). Do not write their corrected step or the final answer. Then hand them "
                 f"back to the task: {_TASK.get(s.stage, 'continue')}.",
              f"Yeh picture dekho 👇 {v['caption']} Ab wapas — {_TASK_HI.get(s.stage, 'aage badho')}.",
              {"picture": v["caption"], "rule": s.m["rule"]}, student=text, reveal=v["kind"] == "area")
    return _reply(s, msg, ui, visual=v)


def set_lang(s: Session, lang: str) -> dict:
    """The student flipped the language toggle: say the current message again in the new language."""
    before = lang_of(s)
    if lang in LANGS or lang == "auto":
        s.lang = lang
    after = lang_of(s)
    last = next((t for t in reversed(s.transcript) if t["role"] == "tutor"), None)
    base = {"session_id": s.id, "ui": s.last_ui, "state": public_state(s), "lang": after}
    if after == before or last is None or s.last_ui is None:
        return {**base, "messages": []}
    text = localise(s, last["text"], after, reveal=False)
    last["text"] = text
    return {**base, "messages": [{"role": "tutor", "text": text}], "replace_last": True}


# ------------------------------------------------------------------ start ---

def create_session(question: str, chapter: str, steps: list[str], problem: Problem, diag: dict,
                   lang: str = "auto", name: str = "") -> Session:
    truth = checker.solve_problem(problem)
    s = Session(id=uuid.uuid4().hex[:12], question=question, chapter=chapter, steps=steps,
                problem=problem, truth=truth, diag=diag, step_states=["unknown"] * len(steps),
                lang=lang if lang in LANGS else "auto", name=re.sub(r"[^\w .'-]", "", name or "").strip()[:30])
    SESSIONS[s.id] = s
    _gc()
    return s


def _gc(max_age: float = 6 * 3600) -> None:
    now = time.time()
    for k in [k for k, v in SESSIONS.items() if now - v.created > max_age]:
        SESSIONS.pop(k, None)


def start(s: Session) -> dict:
    status = s.diag.get("status")
    n = len(s.steps)
    if status == "correct":
        s.stage = "teach_back"
        s.path.append("all_correct")
        s.step_states = ["ok"] * n
        text = say(s, "Praise the student: every step is correct. Then flip roles: you will now make a common "
                      "mistake from this chapter and the student must catch it.",
                   f"Wah! Saare {n} steps ekdum sahi hain. Ab ek challenge: main tumhara student banta hoon. "
                   f"Main kehta hoon: \"{s.m['teach_back']}\" Kya main sahi hoon? Mujhe samjhao.",
                   {"claim": s.m["teach_back"]})
        return _reply(s, text, _ui(s, "teach_back", claim=s.m["teach_back"]))
    if status == "incomplete":
        s.stage = "final"
        s.path.append("incomplete")
        s.step_states = ["ok" if v["status"] == "ok" else "unknown" for v in s.diag["analysis"]["verdicts"]]
        text = say(s, "Tell the student their steps look right so far but the final answer is incomplete or "
                      "unclear. Ask them to write the complete final answer.",
                   "Tumhare steps ab tak theek lag rahe hain, par final answer adhoora hai. "
                   "Poora final answer likho — saari values ke saath.")
        return _reply(s, text, _ui(s, "final"))
    s.stage = "locate"
    s.path.append("locate")
    text = say(s, f"Greet briefly, by name if student_name is given. Tell the student that one of their {n} steps has a problem, without saying "
                  "which. Ask them to tap the step where they think it went wrong. Make it feel like a "
                  "detective game, not a test.",
               f"Chalo detective bante hain! 🔍 Tumhare {n} steps mein se kisi ek step par gadbad hui hai. "
               f"Tumhe kaunsa step lagta hai? Us par tap karo.",
               {"number_of_steps": n})
    return _reply(s, text, _ui(s, "locate"))


# ---------------------------------------------------------------- dispatch ---

def handle(s: Session, event: dict) -> dict:
    etype = event.get("type")
    if etype == "set_lang":
        return set_lang(s, event.get("lang") or "auto")
    if event.get("lang") in (*LANGS, "auto"):
        s.lang = event["lang"]
    text = (event.get("text") or "").strip()
    if text:
        s.auto_lang = detect_lang(text, s.auto_lang)
        s.transcript.append({"role": "student", "text": text, "stage": s.stage})
    elif etype == "tap_step":
        s.transcript.append({"role": "student", "text": f"[tapped step {event.get('index', -1) + 1}]", "stage": s.stage})
    active = s.stage not in ("done", "teach_back")
    if etype in ("submit_fix", "submit_final", "submit_twin") and text and _is_chat(text):
        etype = "message"  # a sentence typed in a maths box is talk, not an attempt: route it like any message
    if text and FRUSTRATED.search(text):
        _bump(s, 0.75)
        if active:  # wants to quit: empathy first, then the smallest possible next step
            s.mood = "frustrated"
            s.path.append("frustrated")
            _log(s, "Felt stuck and wanted to give up", "help")
            etype = "idk"

    if active and (etype == "visual" or (etype == "message" and text and SHOW_ME.search(text))) and _visual(s) \
            and "visual" not in s.used and s.stage != "locate":
        return _show_visual(s, text)
    if etype == "message" and text:
        if ANSWER_BEG.search(text) and s.stage not in ("done",):
            return _answer_beg(s, text)
        if active and CLARIFY.search(text) and _is_chat(text):
            # while locating, "which line?" gets a way to check lines, never the answer
            return _answer_question(s, text) if s.stage == "locate" else _side_chat(s, text)
        if active and QUESTION.search(text) and not IDK.search(text):
            _log(s, "Asked a question", "question")
            return _answer_question(s, text)
        if (s.stage in ("locate", "explain", "fix") and DEFEND.search(text) and not NOT_DEFENCE.search(text)
                and not text.rstrip().endswith("?")
                and "prove_it" not in s.used):
            return _prove_it(s, text)
        # "pata nahi" on its own is a request for help; a longer message that starts with it is an attempt.
        if IDK.search(text) and not (s.stage in ("explain", "teach_back") and len(text.split()) > 6):
            etype = "idk"
        elif s.stage == "locate":
            mref = STEP_REF.search(text)
            if mref:
                etype, event = "tap_step", {"index": int(mref.group(1) or mref.group(2)) - 1}
        elif s.stage in ("fix", "final", "twin"):
            if _is_chat(text):  # talking to Bhaiya, not answering: reply in context, don't count an attempt
                return _side_chat(s, text)
            etype = {"fix": "submit_fix", "final": "submit_final", "twin": "submit_twin"}[s.stage]
        elif s.stage == "plug":
            etype = "message"

    handler = {
        "locate": _locate, "explain": _explain, "plug": _plug, "twin": _twin_stage,
        "fix": _fix, "final": _final, "teach_back": _teach_back, "done": _done, "choice": _choice,
    }[s.stage]
    return handler(s, etype, event, text)


# What the student is in the middle of, so a side question can hand them back to it.
_TASK = {
    "locate": "tap the step they think went wrong",
    "explain": "say in their own words what went wrong in that step",
    "plug": "try the number experiment below",
    "twin": "solve the warm-up question",
    "fix": "rewrite the broken step correctly",
    "final": "carry on to the final answer",
    "choice": "pick which of the two rules is true",
}


def _answer_question(s: Session, text: str) -> dict:
    """A curious student asked why/how. Answer it, then hand them back to the same task (no stage change)."""
    s.path.append("asked_why")
    ui = s.last_ui or _ui(s, s.stage, **_stage_extras(s))
    if s.stage == "locate":  # answering the maths here would give away which step broke
        msg = say(s, "The student asked a question while searching for the broken step. Answer with a METHOD for "
                     "checking a line (compare it with the line before it; put a small number for the variable in "
                     "both lines and see if both stay true). Do NOT say which step is wrong or what the mistake is. "
                     "Then ask them to tap the step they suspect.",
                  "Accha sawaal! Trick yeh hai: har line ko pichli line se milao. Dono mein x ki jagah koi chhota "
                  "number daalo. Agar pichli line sach ho aur yeh line jhooth, toh gadbad isi line mein hai. Ab tap karo 🙂",
                  student=text)
        return _reply(s, msg, ui)
    concept = (s.diag.get("concepts") or [{}])[0].get("text", "")
    msg = say(s, "The student asked a question. Answer it directly in 2-3 short sentences using the facts. Do not "
                 "write their corrected step or the final answer. Then hand them back to the task: "
                 f"{_TASK.get(s.stage, 'continue')}.",
              f"Accha sawaal! {s.m['why']} Ab wapas — {_TASK_HI.get(s.stage, 'aage badho')}.",
              {"why_the_mistake_happens": s.m["why"], "explanation": s.m["explanation"], "rule": s.m["rule"],
               "concept_note": concept}, student=text)
    return _reply(s, msg, ui)



def _side_chat(s: Session, text: str) -> dict:
    """The student wrote a sentence instead of maths (a doubt, "which problem?", "i mean the main one").
    Answer it using the conversation so far, then restate the task concretely. Never counts as an attempt."""
    s.path.append("side_chat")
    _log(s, "Asked about the task", "question")
    ui = s.last_ui or _ui(s, s.stage, **_stage_extras(s))
    n = (s.fw or 0) + 1
    broken = s.steps[s.fw] if s.fw is not None else ""
    before = s.steps[s.fw - 1] if s.fw else s.question
    recent = [f"{t['role']}: {t['text']}" for t in s.transcript[-7:-1]]
    facts = {"task_now": _TASK.get(s.stage, "continue"), "original_question": s.question,
             "recent_conversation": " | ".join(recent) or "(start)"}
    if s.stage == "twin" and (tw := _twin(s)):
        facts["warm_up_question"] = tw["question"]
        template = (f"Saaf kar deta hoon 🙂 Abhi hum ek chhota warm-up kar rahe hain: {tw['question']} "
                    f"Ise solve karke answer neeche likho. Phir isi idea se tumhare main question ({s.question}) "
                    f"ka step {n} theek karenge.")
    elif s.stage == "fix":
        facts.update(step_number=n, broken_line=broken, line_before=before)
        template = (f"Haan, tumhare main question ki baat hai: {s.question} 🙂 Uska step {n} yeh tha: \"{broken}\". "
                    f"Usse pehle wali line: \"{before}\". Bas step {n} ko sahi karke maths mein likho (powers ke "
                    "liye ^ use karo).")
    elif s.stage == "explain":
        facts.update(step_number=n, broken_line=broken, line_before=before)
        template = (f"Saaf kar deta hoon 🙂 Tumhare main question ({s.question}) ka step {n} yeh hai: \"{broken}\". "
                    f"Pichli line thi: \"{before}\". Batao, in dono ke beech kya galat hua?")
    elif s.stage != "final":  # plug / choice: the widget is on screen
        template = f"Saaf kar deta hoon 🙂 Abhi ka kaam: {_TASK_HI.get(s.stage, 'aage badho')}."
    else:
        facts.update(step_number=n)
        template = (f"Haan, main question hi: {s.question} 🙂 Step {n} tum sahi kar chuke ho. Wahan se aage solve "
                    "karo aur final answer likho, jaise: x = ... or x = ...")
    msg = say(s, "The student typed a sentence instead of maths. Use the recent conversation to understand what "
                 "they mean (often: which problem or which line to work on, or what to type). Answer that in one "
                 "or two short lines, then restate the task concretely using the facts (quote the exact line when "
                 "relevant). Do not write the corrected step or the final answer.",
              template, facts, student=text)
    return _reply(s, msg, ui)

_TASK_HI = {
    "explain": "ab apne shabdon mein batao us step mein kya galat hua",
    "plug": "neeche numbers daal ke try karo",
    "twin": "warm-up solve karo",
    "fix": "galat step ko sahi karke likho",
    "final": "final answer tak pahuncho",
    "choice": "batao dono mein se sach kaunsa hai",
}


def _prove_it(s: Session, text: str) -> dict:
    """'My step is right.' Arguing doesn't change minds; the student's own test does."""
    s.used.append("prove_it")
    s.path.append("defended_work")
    _log(s, "Said the working was right", "wrong")
    if s.stage == "locate":
        w = _substitute_back(s)
        if w:
            s.stage = "plug"
            msg = say(s, "The student insists all their steps are right. Don't argue and don't say which step is wrong. "
                         "Respectfully suggest a test: put their final answer back into the original question.",
                      "Ho sakta hai! Bahas nahi karte, test karte hain 🧪 " + w["prompt"],
                      {"widget_prompt": w["prompt"]}, student=text)
            return _reply(s, msg, _ui(s, "plug", widget=w))
        return _locate_hint(s, "The student insists their steps are right.", "Chalo check karte hain.")
    if (w := _plug_widget(s)) and "plug" not in s.used:
        s.used.append("plug")
        s.stage = "plug"
        msg = say(s, "The student insists their step is right. Don't argue. Say: if the rule they used is true it "
                     "will pass any test, so let's test it with numbers. Use the widget prompt.",
                  "Agar tumhara rule sahi hai toh har test pass karega. Chalo test karte hain 🧪 " + w["prompt"],
                  {"widget_prompt": w["prompt"], "left": w["left"], "right": w["right"]}, student=text,
                  reveal=w.get("expect") == "equal")
        return _reply(s, msg, _ui(s, "plug", widget=w))
    return _next_scaffold(s, partial=False, student=text, prefer="choice",
                          lead="Theek hai, test karte hain — bahas nahi 🙂 ",
                          situation="The student insists their step is right. Don't argue; let the next activity "
                                    "show them.")


def _answer_beg(s: Session, text: str) -> dict:
    _log(s, "Asked for the answer", "help")
    _bump(s, 0.5)
    s.path.append("asked_for_answer")
    if s.path.count("asked_for_answer") >= 3:
        # Still no answer, but persistent begging is a signal of being stuck: give a bigger hint.
        if s.stage == "locate":
            s.hint_level += 1
            return _locate_hint(s, "The student keeps asking for the answer; they are stuck.",
                                "Answer nahi dunga, par ek bada hint deta hoon 😉")
        if s.stage in ("explain", "fix"):
            return _next_scaffold(s, partial=False, student=text)
    msg = say(s, "The student asked you to just give the answer. Kindly refuse, explain in one line that "
                 "finding it themselves is how it sticks, and give them a smaller next step for the current stage.",
              "Answer de dunga toh kal phir yahi atkega 🙂 Chalo ek chhota step saath mein lete hain — "
              "jo abhi screen par hai, bas woh try karo. Main saath hoon.", student=text)
    return _reply(s, msg, _ui(s, s.stage, **_stage_extras(s)))


def _stage_extras(s: Session) -> dict:
    if s.stage == "plug":
        return {"widget": _plug_widget(s)}
    if s.stage == "twin":
        return {"twin": _twin(s)}
    if s.stage == "fix":
        return {"fix_step": s.fw}
    if s.stage == "teach_back":
        return {"claim": s.m["teach_back"]}
    if s.stage == "choice" and s.choice:
        return {"options": _public_options(s)}
    return {}


def _public_options(s: Session) -> list[dict]:
    return [{"id": o["id"], "text": o["text"]} for o in (s.choice or [])]


# ----------------------------------------------------------------- locate ---

def _locate(s: Session, etype: str, event: dict, text: str) -> dict:
    fw = s.fw
    assert fw is not None
    verdicts = s.diag["analysis"]["verdicts"]
    if etype == "tap_step":
        k = int(event.get("index", -1))
        s.attempts["locate"] += 1
        if k == fw:
            _log(s, f"Found the broken line (line {k + 1})", "correct")
            _bump(s, -0.5)
            s.step_states[k] = "wrong"
            s.revealed_step = True
            s.path.append("located_self" if s.hint_level == 0 else "located_after_hint")
            if s.kind == "slip":
                s.stage = "fix"
                msg = say(s, f"Celebrate: the student found the broken step (step {k + 1}) themselves. It's a small "
                             "slip, so don't lecture: ask them to look carefully and rewrite that step correctly.",
                          f"Ekdum sahi pakda! 🎯 Step {k + 1} mein hi gadbad hai — bas ek chhoti si chook. "
                          f"Dhyan se dekho aur step {k + 1} ko sahi karke likho.",
                          {"broken_step": s.steps[k], "probe": s.m["probe"]})
                return _reply(s, msg, _ui(s, "fix", fix_step=k), visual=_chain(s, "reveal"))
            s.stage = "explain"
            msg = say(s, f"Celebrate: the student found the broken step (step {k + 1}) themselves. Now ask them to "
                         "explain in their own words what went wrong there. Use the probe question.",
                      f"Ekdum sahi pakda! 🎯 Step {k + 1} mein hi gadbad hai. Ab batao — {s.m['probe']}",
                      {"broken_step": s.steps[k], "probe": s.m["probe"]})
            return _reply(s, msg, _ui(s, "explain"), visual=_chain(s, "reveal"))
        if 0 <= k < len(s.steps):
            _log(s, f"Picked line {k + 1}", "wrong")
            _bump(s, 0.5)
            s.hint_level += 1
            if k < fw:
                s.step_states[k] = "ok"
                fact = f"Step {k + 1} is correct (verified)."
                tmpl = f"Step {k + 1} bilkul sahi hai ✅ Acha socha ki check kiya! Galti iske baad hai."
            else:
                s.step_states[k] = "carried"
                follows = verdicts[k].get("follows_from_previous")
                fact = (f"Step {k + 1} is NOT correct, but it is not where the mistake started: it was worked out "
                        f"correctly from the line above it, so the error was carried forward from an earlier step. "
                        f"Do not call step {k + 1} correct." if follows else
                        f"Step {k + 1} is wrong too, but the break started at an earlier step.")
                tmpl = (f"Step {k + 1} toh pichle step se sahi nikla hai 👍 — par galat isliye hai kyunki usse "
                        f"pehle hi kuch toot chuka tha. Thoda peeche jao.")
            return _locate_hint(s, fact, tmpl)
    if etype == "idk":
        _log(s, "Asked for a hint", "help")
        _bump(s, 1.0)
        s.hint_level += 1
        return _locate_hint(s, "The student does not know.", "Koi baat nahi! Main thoda help karta hoon.")
    msg = say(s, "The student wrote a message instead of tapping a step. Reply to what they actually said in one "
                 "short line (never say which step is wrong), then ask them to tap the step they suspect, or press "
                 "'Pata nahi' for a hint.", "Kisi ek step par tap karo jo tumhe galat lagta hai — "
                                            "ya 'Pata nahi' dabao, main hint dunga.", student=text)
    return _reply(s, msg, _ui(s, "locate"))


def _locate_hint(s: Session, fact: str, opener: str) -> dict:
    fw = s.fw
    assert fw is not None
    if s.hint_level == 1 and len(s.steps) > 2:
        lo, hi = max(0, fw - 1), min(len(s.steps) - 1, fw + 1)
        if lo == 0 and hi - lo < 2:
            hi = min(len(s.steps) - 1, 2)
        s.used.append("region_hint")
        msg = say(s, f"{fact} Give a region hint: the problem is somewhere between step {lo + 1} and step {hi + 1}. "
                     "Ask them to check each of those steps and tap again.",
                  f"{opener} Gadbad step {lo + 1} se step {hi + 1} ke beech kahin hai. "
                  "In steps ko ek-ek karke dhyan se dekho, phir tap karo.",
                  {"region": f"steps {lo + 1}-{hi + 1}"})
        return _reply(s, msg, _ui(s, "locate", region=[lo, hi]), visual=_chain(s, "region", [lo, hi]))
    # reveal and move to explanation
    s.revealed_step = True
    s.step_states[fw] = "wrong"
    s.used.append("reveal_step")
    s.path.append("step_revealed")
    s.stage = "explain"
    msg = say(s, f"{fact} Now point to step {fw + 1} as the one where it broke (do not say how to fix it). "
                 "Ask the probe question so the student thinks about why.",
              f"{opener} Dekho step {fw + 1} ko: \"{s.steps[fw]}\". Yahan kuch gadbad hai. {s.m['probe']}",
              {"broken_step": s.steps[fw], "probe": s.m["probe"]})
    return _reply(s, msg, _ui(s, "explain"), visual=_chain(s, "reveal"))


# ---------------------------------------------------------------- explain ---

def _explain(s: Session, etype: str, event: dict, text: str) -> dict:
    s.attempts["explain"] += 1
    if etype != "idk" and text:
        j = judge(s, f"Student's step {s.fw + 1}: '{s.steps[s.fw]}' (previous: '{s.diag.get('prev')}'). "
                     f"Known mistake: {s.m['description']}", f"{s.m['rule']}. {s.m['description']}", text)
        if len(text) < 4:
            _bump(s, 0.25)
        _log(s, "Explained what went wrong", {"correct": "correct", "partial": "partial"}.get(j.verdict, "wrong"))
        if j.verdict == "correct":
            _bump(s, -0.5)
            s.path.append("explained_self")
            s.stage = "fix"
            unsure = bool(HEDGE.search(text))
            if unsure:
                s.path.append("unsure_but_right")
            msg = say(s, "The student correctly explained the mistake. " +
                      ("They sounded unsure, so tell them plainly that their reasoning is RIGHT and they should trust "
                       "it. " if unsure else "Praise the reasoning specifically. ") +
                      f"Then ask them to rewrite step {s.fw + 1} correctly.",
                      ("Shayad nahi — pakka! 💯 Tumhari soch bilkul sahi hai, us par bharosa rakho. " if unsure else
                       "Wah, bilkul yahi baat hai! 💡 ") + f"Ab step {s.fw + 1} ko sahi karke likho.", student=text)
            return _reply(s, msg, _ui(s, "fix", fix_step=s.fw))
        _bump(s, 0.25 if j.verdict == "partial" else 0.75)
        return _next_scaffold(s, partial=j.verdict == "partial", student=text, missing=j.missing)
    if not s.mood:
        _log(s, "Didn't know why it was wrong", "help")
    _bump(s, 1.0)
    return _next_scaffold(s, partial=False, student=text)


def _next_scaffold(s: Session, partial: bool, student: str = "", missing: str = "",
                   lead: str = "", situation: str = "", prefer: str = "") -> dict:
    order = _scaffold_order(s)
    if prefer in order:
        order.remove(prefer)
        order.insert(0, prefer)
    lead = lead or ("Acha, sahi direction mein ho! " if partial else "Koi baat nahi, chalo alag tareeke se dekhte hain. ")
    sit = situation + " " if situation else ""
    while order:
        nxt = order.pop(0)
        if nxt == "choice" and (opts := _choice_options(s)):
            s.used.append("choice")
            s.stage = "choice"
            s.choice = opts
            msg = say(s, sit + "Make it easier: instead of asking them to write anything, show two statements (they "
                             "appear as buttons below your message; do not repeat them) and ask which one is TRUE. "
                             "Tell them they can test either with small numbers.",
                      lead + "Chalo isse aasaan banate hain: neeche do rules hain. Inmein se sach kaunsa hai? "
                             "Chahe toh chhote numbers daal ke check karo.",
                      {"broken_line": s.steps[s.fw] if s.fw is not None else ""}, student=student)
            return _reply(s, msg, _ui(s, "choice", options=_public_options(s)))
        if nxt == "plug" and (w := _plug_widget(s)):
            s.used.append("plug")
            s.stage = "plug"
            # Some experiments ARE a partial reveal by design (e.g. "try x = 0" for a lost root of 0).
            # That is a deliberate escalation at this hint level, so the leak guard is told so.
            partial_reveal = w.get("expect") == "equal"
            if partial_reveal:
                s.used.append("partial_reveal")
            msg = say(s, sit + "Introduce a quick experiment instead of explaining: the student will plug numbers into "
                         "their own rule and see whether it holds. Use the widget prompt.",
                      lead + w["prompt"], {"widget_prompt": w["prompt"], "left": w["left"], "right": w["right"]},
                      student=student, reveal=partial_reveal)
            return _reply(s, msg, _ui(s, "plug", widget=w))
        if nxt == "twin" and (tw := _twin(s)):
            s.used.append("twin")
            s.stage = "twin"
            msg = say(s, sit + "Offer an easier 'twin' problem with the same idea and smaller numbers. Ask them to solve "
                         "it and type the final answer. Make it feel like a warm-up, not a punishment.",
                      lead + f"Ek chhota sa warm-up: {tw['question']} — iska answer likho.",
                      {"twin_question": tw["question"]}, student=student)
            return _reply(s, msg, _ui(s, "twin", twin=tw))
        if nxt == "concept":
            s.used.append("concept")
            s.stage = "fix"
            concept = (s.diag.get("concepts") or [{}])[0].get("text", "")
            msg = say(s, sit + "Explain the idea behind the mistake briefly using the KB explanation and the concept note "
                         f"(without giving the corrected step itself). Then ask them to rewrite step {s.fw + 1}.",
                      lead + s.m["explanation"] + f" Ab step {s.fw + 1} dobara likho.",
                      {"explanation": s.m["explanation"], "rule": s.m["rule"], "concept_note": concept,
                       "missing": missing}, student=student)
            return _reply(s, msg, _ui(s, "fix", fix_step=s.fw, rule=s.m["rule"]), visual=_auto_visual(s))
        if nxt == "misread":
            s.used.append("misread")
            s.stage = "fix"
            msg = say(s, sit + "The student's first line does not match the question. Ask them to compare the question "
                         "with their first line and rewrite it.",
                      f"Question ko dobara padho: \"{s.question}\". Kya tumhari pehli line bilkul wahi hai? "
                      "Pehli line sahi karke likho.", student=student)
            return _reply(s, msg, _ui(s, "fix", fix_step=s.fw))
    # Out of scaffolds: bottom-out hint (reveal the corrected step, never the final answer)
    return _bottom_out(s, student)


def _bottom_out(s: Session, student: str = "") -> dict:
    s.used.append("worked_step")
    s.path.append("bottom_out")
    cs = s.diag.get("correct_step")
    s.stage = "final"
    if cs:
        msg = say(s, f"The student is stuck after several hints. Show the corrected step {s.fw + 1} ('{cs}') "
                     "with the one-line rule, reassure them, and ask them to continue from there to the final answer.",
                  f"Chalo yeh step saath mein karte hain: step {s.fw + 1} aisa hona chahiye — {cs}. "
                  f"Rule yaad rakho: {s.m['rule']}. Ab yahan se aage solve karke final answer likho.",
                  {"corrected_step": cs, "rule": s.m["rule"]}, student=student, reveal=True)
    else:
        msg = say(s, "The student is stuck after several hints. Explain the rule clearly with the KB explanation "
                     "and ask them to redo the question from the broken step to the final answer.",
                  f"{s.m['explanation']} Rule: {s.m['rule']}. Ab step {s.fw + 1} se dobara solve karke final answer likho.",
                  {"explanation": s.m["explanation"], "rule": s.m["rule"]}, student=student)
    return _reply(s, msg, _ui(s, "final", rule=s.m["rule"]), visual=_auto_visual(s))


# ------------------------------------------------------------------- plug ---

def _plug(s: Session, etype: str, event: dict, text: str) -> dict:
    w = (s.last_ui or {}).get("widget") or _plug_widget(s)  # the experiment on screen, whichever it is
    if etype == "plug" and w:
        values = {k: (int(float(v)) if float(v).is_integer() else float(v)) for k, v in (event.get("values") or w["vars"]).items()}
        try:
            left, right = checker.evaluate([w["left"], w["right"]], values)
        except (MathParseError, ValueError, TypeError):
            return _reply(s, "Sirf numbers daalo 🙂", _ui(s, "plug", widget=w))
        same = left == right
        result = {"left": left, "right": right, "values": values, "same": same}
        s.path.append("plugged")
        _log(s, "Tested the rule with numbers", "tried")
        if not s.revealed_step:  # the "prove it" test ran before they found the step: now go find it
            s.stage = "locate"
            msg = say(s, f"The student's answer, put back into the question, gives {left} on one side and {right} on "
                         "the other: they are " + ("equal." if same else "NOT equal, so some step must be wrong.") +
                         " Say this in one line, then ask them to tap the step where they think it broke.",
                      f"Dekha? Left side = {left}, right side = {right}. " +
                      ("Barabar hai." if same else "Barabar nahi hai, matlab kahin na kahin gadbad hai.") +
                      " Ab batao, kaunse step par? Tap karo 🔍", {"left_value": left, "right_value": right})
            return _reply(s, msg, _ui(s, "locate"), {"plug_result": result})
        s.stage = "fix"
        if w["source"] == "own_line" and not same:
            var, v = next(iter(values.items()))
            v = int(v) if float(v).is_integer() else v
            instr = (f"The student put their own answer {var} = {v} into their own line {s.diag.get('prev')}: the left "
                     f"side came to {left}, not {right}. Make the point: {w['after']} Then ask them to rewrite step "
                     f"{s.fw + 1} correctly.")
            tmpl = (f"Dekha? {var} = {v} daalne par left side {left} aata hai, {right} nahi! {w['after']} "
                    f"Ab step {s.fw + 1} sahi karke likho.")
        elif w["source"] == "substitute_back":
            instr = ("The student substituted their answer back. Left side and right side are "
                     f"{'equal' if same else 'NOT equal'} ({left} vs {right}). React, then ask them to find and fix "
                     f"the step where it broke (step {s.fw + 1}).")
            tmpl = (f"Dekha? Left side = {left}, right side = {right}. " +
                    ("Barabar hai!" if same else "Barabar nahi hai, matlab yeh answer equation ko satisfy nahi karta.") +
                    f" Ab step {s.fw + 1} ko sahi karke likho.")
        elif not same:
            instr = (f"The experiment broke the student's rule: {w['left']} = {left} but {w['right']} = {right}. "
                     f"Let that sink in with one line, then ask them to rewrite step {s.fw + 1} correctly.")
            tmpl = (f"Dekha? {w['left']} = {left}, par {w['right']} = {right}. Rule toot gaya! 💥 "
                    f"Toh step {s.fw + 1} mein kya hona chahiye tha? Sahi karke likho.")
        else:
            instr = (f"The experiment shows both sides are equal ({left} = {right}), revealing the case the student "
                     f"missed. Make the point in one line, then ask them to rewrite step {s.fw + 1}.")
            tmpl = (f"Dekha? Dono {left} hain! Matlab yeh case bhi kaam karta hai jo chhoot gaya tha. "
                    f"Ab step {s.fw + 1} sahi karke likho.")
        msg = say(s, instr, tmpl, {"left_value": left, "right_value": right, "values": values})
        return _reply(s, msg, _ui(s, "fix", fix_step=s.fw, widget=w, plug_result=result), {"plug_result": result},
                      visual=_auto_visual(s) if not same or w["source"] != "substitute_back" else None)
    if etype == "idk":
        _bump(s, 0.75)
        return _next_scaffold(s, partial=False, student=text)
    if text:
        return _typed_instead(s, event, text)
    msg = say(s, "Ask the student to use the number widget: type values and press Check.",
              "Upar numbers daal ke 'Check' dabao — dekhte hain kya hota hai!", student=text)
    return _reply(s, msg, _ui(s, "plug", widget=w))


def _typed_instead(s: Session, event: dict, text: str) -> dict:
    """The student typed instead of using the widget on screen (numbers / two rules). A correct new line is a fix;
    the right idea in words moves them on; anything else gets a reply in context, never the same canned line."""
    if not _is_chat(text):
        res = checker.check_text_step(text, s.truth)
        if res["status"] in ("ok", "unverifiable") and not _same_as_previous(s, text):
            s.stage = "fix"
            return _fix(s, "submit_fix", event, text)
        return _side_chat(s, text)
    j = judge(s, f"Student's step {s.fw + 1}: '{s.steps[s.fw]}' (previous: '{s.diag.get('prev')}'). "
                 f"Known mistake: {s.m['description']}", f"{s.m['rule']}. {s.m['description']}", text)
    if j.verdict == "correct":
        _log(s, "Explained what went wrong", "correct")
        _bump(s, -0.5)
        s.stage = "fix"
        msg = say(s, "The student explained the mistake correctly in their own words. Praise it in one line, then "
                     f"ask them to rewrite step {s.fw + 1} correctly.",
                  f"Wah, bilkul yahi baat hai! 💡 Ab step {s.fw + 1} ko sahi karke likho.", student=text)
        return _reply(s, msg, _ui(s, "fix", fix_step=s.fw))
    return _side_chat(s, text)


# ----------------------------------------------------------------- choice ---

def _choice(s: Session, etype: str, event: dict, text: str) -> dict:
    opts = s.choice or []
    picked = next((o for o in opts if o["id"] == event.get("option")), None) if etype == "choose" else None
    if picked is None and text:  # typed "a", "b", or the rule itself
        t = re.sub(r"\s+", "", text.lower()).strip("().")
        picked = next((o for o in opts if t == o["id"] or t == re.sub(r"\s+", "", o["text"].lower())), None)
    if picked is not None:
        if not text:  # a tap; typed picks are already in the transcript
            s.transcript.append({"role": "student", "text": f"[picked: {picked['text']}]", "stage": s.stage})
        true_rule = next(o["text"] for o in opts if o["correct"])
        _log(s, "Picked the true rule" if picked["correct"] else "Picked the wrong rule", "correct" if picked["correct"] else "wrong")
        if picked["correct"]:
            _bump(s, -0.5)
            s.path.append("picked_true_rule")
            s.stage = "fix"
            msg = say(s, f"The student picked the TRUE rule ('{true_rule}'). Praise it in one line, point out that step "
                         f"{s.fw + 1} used the other one, and ask them to rewrite step {s.fw + 1} using the true rule.",
                      f"Bilkul! ✅ Sach yahi hai: {true_rule}. Tumhare step {s.fw + 1} ne doosra rule use kiya tha. "
                      f"Ab isi rule se step {s.fw + 1} dobara likho.", {"true_rule": true_rule})
            return _reply(s, msg, _ui(s, "fix", fix_step=s.fw, rule=true_rule))
        _bump(s, 0.5)
        s.path.append("picked_wrong_rule")
        return _next_scaffold(s, partial=False, prefer="plug",
                              lead=f"Yahi toh woh rule hai jo step {s.fw + 1} ne use kiya! Chalo dekhte hain yeh sach hai ya nahi. ",
                              situation=f"The student picked the WRONG rule ('{picked['text']}'), which is exactly the "
                                        "belief behind their mistake. Say so kindly, without saying 'wrong' twice.")
    if etype == "idk":
        _bump(s, 0.75)
        return _next_scaffold(s, partial=False, student=text)
    if text:
        return _typed_instead(s, event, text)
    return _reply(s, _tr(s, "Neeche dono mein se ek par tap karo 🙂"), _ui(s, "choice", options=_public_options(s)))


# ------------------------------------------------------------------- twin ---

def _twin_stage(s: Session, etype: str, event: dict, text: str) -> dict:
    tw = _twin(s)
    assert tw is not None and s.twin_truth is not None
    if etype == "submit_twin" and text:
        res = checker.check_text_step(text, s.twin_truth)
        if res["status"] == "unparseable":
            return _reply(s, _tr(s, "Yeh answer padh nahi paaya 🤔 Aise likho: x = ... or x = ..."), _ui(s, "twin", twin=tw))
        s.attempts["twin"] += 1
        _log(s, "Solved the warm-up question", "correct" if res["is_final_answer"] else "wrong")
        if res["is_final_answer"]:
            _bump(s, -0.5)
            s.path.append("twin_solved")
            s.stage = "fix"
            msg = say(s, "The student solved the twin problem correctly. Celebrate, then connect it: the same idea "
                         f"applies to their step {s.fw + 1}. Ask them to rewrite that step.",
                      f"Shabash! 🙌 Bilkul sahi. Ab wahi idea apne original question mein lagao — "
                      f"step {s.fw + 1} sahi karke likho.", student=text)
            return _reply(s, msg, _ui(s, "fix", fix_step=s.fw))
        _bump(s, 0.75)
        if s.attempts["twin"] >= 2:
            return _twin_worked(s, text)
        hint = s.m["explanation"]
        msg = say(s, "The twin answer is not right yet. Give one hint from the KB explanation (about the twin, not "
                     "the original) and ask them to try again.",
                  f"Abhi thoda gadbad hai. Hint: {hint} Ek baar aur try karo!",
                  {"hint": hint, "twin_question": tw["question"]}, student=text)
        return _reply(s, msg, _ui(s, "twin", twin=tw))
    if etype == "idk":
        _bump(s, 1.0)
        return _twin_worked(s, text)
    return _reply(s, "Warm-up ka answer neeche box mein likho 🙂", _ui(s, "twin", twin=tw))


def _twin_worked(s: Session, student: str) -> dict:
    s.used.append("twin_worked")
    s.path.append("twin_worked_example")
    ans = s.twin_truth.answer_text() if s.twin_truth else ""
    s.stage = "fix"
    msg = say(s, f"Show the twin problem's worked solution briefly (its answer is {ans}; this is allowed) using "
                 f"the rule '{s.m['rule']}'. Then ask the student to apply the same idea to step {s.fw + 1}.",
              f"Chalo warm-up saath mein: {s.m['explanation']} Isliye answer hai {ans}. "
              f"Ab yahi idea step {s.fw + 1} mein lagao aur use sahi likho.",
              {"twin_answer": ans, "rule": s.m["rule"]}, student=student)
    return _reply(s, msg, _ui(s, "fix", fix_step=s.fw, rule=s.m["rule"]), visual=_auto_visual(s))


# -------------------------------------------------------------------- fix ---

def _same_as_previous(s: Session, text: str) -> bool:
    norm = lambda x: re.sub(r"\s+", "", checker.normalise(x))  # noqa: E731
    return any(norm(text) == norm(p) for p in s.steps[: (s.fw or 0)]) or norm(text) == norm(s.question)


def _repeats_mistake(s: Session, text: str) -> bool:
    """Did the student write the broken line again (same text, or the same equation rearranged)?"""
    if s.fw is None:
        return False
    norm = lambda x: re.sub(r"\s+", "", checker.normalise(x))  # noqa: E731
    if norm(text) == norm(s.steps[s.fw]):
        return True
    try:
        a, b = checker.parse_step(text), checker.parse_step(s.steps[s.fw])
    except MathParseError:
        return False
    if len(a.relations) != len(b.relations):
        return False
    for ra, rb in zip(a.relations, b.relations):
        if ra.lhs is None or rb.lhs is None:
            return False
        da, db = sp.expand(ra.lhs - ra.rhs), sp.expand(rb.lhs - rb.rhs)
        if da == 0 or not (sp.expand(da - db) == 0 or sp.expand(da + db) == 0):
            return False
    return True


def _fix(s: Session, etype: str, event: dict, text: str) -> dict:
    if etype in ("submit_fix", "submit_final") and text:
        s.attempts["fix"] += 1
        res = checker.check_text_step(text, s.truth)
        if res["status"] == "unparseable":
            s.attempts["fix"] -= 1  # a typo is not a wrong attempt
            return _reply(s, _tr(s, "Yeh line padh nahi paaya 🤔 Sirf maths likho, jaise: x^2 + 5x = 14 "
                                         "(power ke liye ^)."), _ui(s, "fix", fix_step=s.fw))
        if res["status"] not in ("ok", "unverifiable") and _repeats_mistake(s, text):
            # Same wrong line again: the old rule is still in their head. More of the same hint won't help;
            # show the two rules side by side (or test it, if that hasn't been tried).
            _bump(s, 0.5)
            s.path.append("repeated_mistake")
            _log(s, "Wrote the same wrong line again", "wrong")
            return _next_scaffold(s, partial=False, student=text, prefer="choice",
                                  lead="Yeh toh wahi line hai jo pehle likhi thi 🙂 Matlab purana rule abhi bhi dimaag mein baitha hai. ",
                                  situation="The student wrote the SAME wrong line again: the old rule is still in "
                                            "their head. Say so kindly in one line, with no blame.")
        if res["status"] in ("ok", "unverifiable") and not _same_as_previous(s, text):
            _log(s, "Fixed the broken line", "correct")
            s.corrected = text
            _bump(s, -0.5)
            s.path.append("fixed_step")
            if s.fw is not None:
                s.step_states[s.fw] = "fixed"
            if res["is_final_answer"]:
                return _to_teach_back(s, text, "The student fixed the step and reached the correct final answer.")
            s.stage = "final"
            msg = say(s, "The corrected step is right (verified). Praise briefly, then ask them to continue to the "
                         "final answer.",
                      "Perfect, yeh step ab bilkul sahi hai ✅ Ab yahan se aage solve karke final answer likho.",
                      student=text)
            return _reply(s, msg, _ui(s, "final"))
        if res["status"] in ("ok", "unverifiable"):
            return _reply(s, "Yeh toh pichli line jaisa hi hai 🙂 Ek step aage badho — galat wali line ko sahi karke likho.",
                          _ui(s, "fix", fix_step=s.fw))
        _log(s, "Tried to fix the line", "wrong")
        _bump(s, 0.75)
        if s.attempts["fix"] >= 3:
            return _bottom_out(s, text)
        if s.attempts["fix"] >= 2 and _scaffold_order(s):
            return _next_scaffold(s, partial=False, student=text)
        fails = res.get("details", {}).get("fails_at") or []
        where = ", ".join(f"{k} = {v}" for k, v in (fails[0].items() if fails else []))
        msg = say(s, "The new version of the step is still not right (verified). Encourage, and give a small nudge "
                     "based on the probe question; do not give the corrected step.",
                  f"Close, par abhi bhi kuch gadbad hai. {s.m['probe']}",
                  {"probe": s.m["probe"], "why_wrong": res["reason"], "rule": s.m["rule"],
                   "checked_at": where or "n/a"}, student=text)
        return _reply(s, msg, _ui(s, "fix", fix_step=s.fw))
    if etype == "idk":
        _bump(s, 1.0)
        return _next_scaffold(s, partial=False, student=text)
    return _reply(s, f"Step {(s.fw or 0) + 1} ka sahi version neeche likho ✍️", _ui(s, "fix", fix_step=s.fw))


# ------------------------------------------------------------------ final ---

def _final(s: Session, etype: str, event: dict, text: str) -> dict:
    if etype in ("submit_final", "submit_fix") and text:
        s.attempts["final"] += 1
        try:
            st = checker.parse_step(text)
            ok = checker.check_answer(st, s.truth)
            status, reason, _ = checker.check_step(st, s.truth)
        except MathParseError:
            s.attempts["final"] -= 1
            return _reply(s, _tr(s, "Answer aise likho: x = ... or x = ..."), _ui(s, "final"))
        if ok:
            _log(s, "Reached the final answer", "correct")
            return _to_teach_back(s, text, "The student reached the correct final answer.")
        answer_shaped = all((r.lhs is None or r.lhs in s.truth.target) and not r.rhs.free_symbols
                            for r in st.relations)
        if status == "ok" and not answer_shaped:  # a correct intermediate step: that's progress
            s.path.append("progress_step")
            _log(s, "Wrote a correct next step", "correct")
            return _reply(s, "Yeh step sahi hai ✅ Aise hi aage badho — final answer tak pahuncho.", _ui(s, "final"))
        _log(s, "Final answer", "partial" if reason == "loses a correct solution" or status == "ok" else "wrong")
        _bump(s, 0.75)
        if s.attempts["final"] >= 3:
            s.revealed_answer = True
            s.path.append("answer_revealed")
            ans = s.truth.answer_text()
            msg = say(s, f"After several tries, show the final answer ({ans}) kindly with the rule, then move on.",
                      f"Koi baat nahi, mehnat dikh rahi hai 💪 Final answer hai: {ans}. Rule: {s.m['rule']}.",
                      {"answer": ans, "rule": s.m["rule"]}, student=text, reveal=True)
            s.stage = "teach_back"
            claim = s.m["teach_back"]
            msg += f"\n\nAb last round — role ulta! Main kehta hoon: \"{claim}\" Kya main sahi hoon? Mujhe samjhao."
            return _reply(s, msg, _ui(s, "teach_back", claim=claim))
        if reason == "loses a correct solution" or (status == "ok"):
            nudge = "Tumhara answer sahi hai par adhoora — ek aur value bhi hai! Quadratic ke kitne roots ho sakte hain?"
        elif reason == "introduces a value that is not a solution":
            nudge = "Ek value extra aa gayi jo equation satisfy nahi karti. Har value ko wapas daal ke check karo."
        else:
            nudge = "Abhi bhi gadbad hai. Apna answer original equation mein daal ke check karo — dono side barabar aate hain?"
        msg = say(s, "The final answer is not right yet (verified). Give the nudge without revealing the answer.",
                  nudge, {"nudge": nudge, "why": reason}, student=text)
        return _reply(s, msg, _ui(s, "final"))
    if etype == "idk":
        _bump(s, 1.0)
        return _bottom_out(s, text) if "worked_step" not in s.used else _reply(
            s, "Jo step abhi sahi kiya, usse ek-ek karke aage badho. Pehla kaam kya hoga?", _ui(s, "final"))
    return _reply(s, "Final answer neeche likho ✍️", _ui(s, "final"))


# ------------------------------------------------------------- teach back ---

def _to_teach_back(s: Session, text: str, fact: str) -> dict:
    _bump(s, -0.5)
    s.path.append("solved")
    s.revealed_answer = True
    s.stage = "teach_back"
    claim = s.m["teach_back"]
    msg = say(s, f"{fact} Celebrate in one line. Then flip roles: you are now the student who makes the same kind "
                 f"of mistake. State this claim as if you believe it: \"{claim}\" and ask them to correct you.",
              f"🎉 Bilkul sahi answer! Ab role ulta — main tumhara student hoon. Main kehta hoon: \"{claim}\" "
              "Kya main sahi hoon? Mujhe samjhao.", {"claim": claim}, student=text, reveal=True)
    return _reply(s, msg, _ui(s, "teach_back", claim=claim))


def _teach_back(s: Session, etype: str, event: dict, text: str) -> dict:
    claim = s.m["teach_back"]
    s.attempts["teach"] += 1
    if text and etype != "idk":
        j = judge(s, f"The tutor (playing a student) claimed: '{claim}'", s.m["teach_back_key"], text)
        _log(s, "Corrected Bhaiya (teach-back)", {"correct": "correct", "partial": "partial"}.get(j.verdict, "wrong"))
        if j.verdict == "correct":
            s.path.append("taught_back")
            if HEDGE.search(text):
                s.path.append("unsure_but_right")
            return _finish(s, text, mastered=True)
        if s.attempts["teach"] < 2:
            msg = say(s, "The student's correction is incomplete. Stay in role as a curious student and ask one "
                         "follow-up question that pushes them toward the missing idea.",
                      f"Hmm, par kyun? 🤔 Thoda aur samjhao — {j.missing or 'exactly galti kahan hai?'}",
                      {"missing": j.missing, "key": s.m["teach_back_key"]}, student=text)
            return _reply(s, msg, _ui(s, "teach_back", claim=claim))
    return _finish(s, text, mastered=False)


def _finish(s: Session, text: str, mastered: bool) -> dict:
    s.stage = "done"
    s.revealed_answer = True
    s.step_states = [st if st in ("wrong", "fixed") else "ok" for st in s.step_states]
    end = " This is the LAST message of the session: do not ask any question or set a new task."
    if mastered:
        template = f"Arre wah, tumne mujhe sikha diya! 🙏 Yaad rakhna: {s.m['rule'].rstrip('.')}."
        msg = say(s, "The student correctly taught you. Thank them as their 'student', then summarise the one rule "
                     "to remember in a single line." +
                  (" They sounded unsure, so say clearly that they were right." if HEDGE.search(text or "") else "") + end, template, {"rule": s.m["rule"]}, student=text, reveal=True)
    else:
        template = f"Asli baat yeh hai: {s.m['teach_back_key']}. Yaad rakhna: {s.m['rule'].rstrip('.')}."
        msg = say(s, "Wrap up kindly: explain the correct idea behind the claim in one or two lines, and the rule "
                     "to remember." + end, template, {"key": s.m["teach_back_key"], "rule": s.m["rule"]}, student=text, reveal=True)
    if "?" in msg:  # the session is over; a dangling question has nowhere to be answered
        msg = template
    msg += "\n\n" + _CLOSING[lang_of(s)].format(name=f", {s.name}" if s.name else "")
    return _reply(s, msg, _ui(s, "done", summary=summary(s, mastered)))


_CLOSING = {
    "en": "✅ Problem solved{name}! Your report is ready below: where it broke, what to revise, and problems to practise. Any doubt? Ask me here, anytime.",
    "hinglish": "✅ Problem solve ho gaya{name}! Tumhari report neeche ready hai: galti kahan hui, kya revise karna hai, aur practice ke sawaal. Koi doubt ho toh yahin poochho.",
    "hi": "✅ सवाल हल हो गया{name}! तुम्हारी report नीचे तैयार है: गलती कहाँ हुई, क्या दोहराना है, और practice के सवाल। कोई doubt हो तो यहीं पूछो।",
}


def summary(s: Session, mastered: bool) -> dict:
    return {
        "broken_step": None if s.fw is None else s.fw + 1,
        "broken_text": None if s.fw is None else s.steps[s.fw],
        "error_kind": _kind_seen(s),
        "misconception": s.m.get("title"),
        "rule": s.m.get("rule"),
        "correct_answer": s.truth.answer_text(),
        "found_it_themselves": "located_self" in s.path,
        "scaffolds_used": [u for u in s.used],
        "teach_back_mastered": mastered,
        "peak_confusion": round(s.peak_confusion, 2),
        "student_turns": sum(1 for t in s.transcript if t["role"] == "student"),
        "profile": profile(s),
        "chapter": s.chapter,
        "misconception_id": s.m.get("id"),
        "report": report(s, mastered),
        "believed": s.m.get("pattern") if "=" in (s.m.get("pattern") or "") and s.kind != "misread" else None,
        "practice": practice(s),
    }


@lru_cache
def _revision_data() -> dict:
    return json.loads((config.DATA_DIR / "revision.json").read_text())


_LEVEL = {"correct": "strong", "partial": "developing", "wrong": "weak"}


def _skills(s: Session, mastered: bool) -> list[dict]:
    out = []
    if s.fw is not None:
        lv = "correct" if "located_self" in s.path else "partial" if "located_after_hint" in s.path else "wrong"
        out.append({"skill": "Spotting your own mistake", "level": _LEVEL[lv], "evidence": {
            "correct": f"You found line {s.fw + 1} yourself.", "partial": "You found it after a hint.",
            "wrong": "Bhaiya had to point to the line."}[lv]})
    tries = [r["verdict"] for r in s.responses if r["what"] == "Explained what went wrong"]
    if tries or s.stage == "done" and "explained_self" not in s.path and s.fw is not None and s.kind != "slip":
        lv = "correct" if tries and tries[0] == "correct" else "partial" if "correct" in tries or "partial" in tries else "wrong"
        out.append({"skill": "Explaining why it was wrong", "level": _LEVEL[lv], "evidence": {
            "correct": "You explained it in your own words, first time.", "partial": "You got part of the reason.",
            "wrong": "You needed help to see why."}[lv]})
    lv = "correct" if mastered and s.peak_confusion < 1 else "partial" if mastered else "wrong"
    out.append({"skill": f"The rule: {s.m.get('title', 'this idea')}", "level": _LEVEL[lv], "evidence": {
        "correct": "You taught it back without any help.", "partial": "You taught it back, after some help.",
        "wrong": "You couldn't teach it back yet. Revise this rule first."}[lv]})
    finals = [r["verdict"] for r in s.responses if r["what"] in ("Final answer", "Reached the final answer")]
    if "answer_revealed" in s.path:
        lv = "wrong"
    elif not finals or finals[0] == "correct":
        lv = "correct"
    else:
        lv = "partial"
    out.append({"skill": "Finishing and checking the answer", "level": _LEVEL[lv], "evidence": {
        "correct": "Your final answer was complete first time.",
        "partial": "You reached it, but missed something on the first try (like a second root).",
        "wrong": "The answer had to be shown. Practise substituting your roots back."}[lv]})
    return out


def _grind(s: Session) -> list[dict]:
    """Targeted practice: the same idea first, then the closest related traps, then the original question."""
    bank, items, seen = bank_by_id(), [], {s.m.get("id")}
    if s.m.get("twin"):
        items.append({"question": s.m["twin"]["question"], "why": f"Same idea as your mistake ({s.m['title'].lower()})"
                      + (". Solve it again, without help." if "twin" in s.used else ".")})
    related = [r["id"] for r in (s.diag.get("retrieved") or [])] + [m["id"] for m in bank.values() if m["chapter"] == s.chapter]
    for rid in related:
        m2 = bank.get(rid)
        if len(items) >= 3:
            break
        if m2 and rid not in seen and m2.get("twin") and m2["chapter"] == s.chapter:
            seen.add(rid)
            items.append({"question": m2["twin"]["question"], "why": f"A related trap: {m2['title'].lower()}."})
    if profile(s) != "quick":
        items.append({"question": s.question, "why": "Your original question. Redo it tomorrow on a blank page, without looking."})
    return items


_NCERT = {  # NCERT Class 10 Mathematics (rationalised edition), book code jemh1
    "linear": ("Chapter 3: Pair of Linear Equations in Two Variables", "https://ncert.nic.in/textbook.php?jemh1=3-14"),
    "quadratics": ("Chapter 4: Quadratic Equations", "https://ncert.nic.in/textbook.php?jemh1=4-14"),
    "ap": ("Chapter 5: Arithmetic Progressions", "https://ncert.nic.in/textbook.php?jemh1=5-14"),
}


def _coach(s: Session, skills: list[dict]) -> dict:
    """The verdict on this student, in plain words: a speed problem, a concept gap, or a reading problem."""
    who = f"{s.name}, " if s.name else ""
    chapter = _revision_data().get(s.chapter, {}).get("title", s.chapter).lower()
    quick = profile(s) == "quick"
    lagging = [k["skill"] for k in skills if k["level"] != "strong"]
    if s.kind != "misread" and track(s) == "speed":
        return {"type": "speed", "lagging": lagging,
                "headline": f"{who}you know {chapter}. This was a speed slip, not a concept gap.",
                "advice": ["Think each step through before you write it. Say it in your head: \"x - 2 = 0, so x = +2\".",
                           "Slow down on the last two lines. That is where fast solvers slip.",
                           "Before you finish, put every answer back into the original question.",
                           "Do the practice set with no timer: accuracy first, speed later."]}
    if s.kind == "misread":
        return {"type": "reading", "lagging": lagging,
                "headline": f"{who}your method is fine. The question was read wrongly.",
                "advice": ["Read the question twice and underline what is asked.",
                           "Compare your first line with the question, term by term.",
                           "At the end, check that your answer is the thing the question asked for."]}
    if quick:
        return {"type": "concept", "lagging": lagging,
                "headline": f"{who}you corrected the rule quickly. One revision will lock it in.",
                "advice": [f"Read the rule once more: {s.m['rule']}.", "Do the first two practice questions today.",
                           "Redo the original question tomorrow, without looking."]}
    return {"type": "concept", "lagging": lagging,
            "headline": f"{who}your arithmetic is fine. The gap is a concept: {s.m['title'].lower()}.",
            "advice": [f"First learn the rule: {s.m['rule']}. The revision sheet below has it, with the formulas.",
                       "Test the rule yourself with small numbers, like in the experiment, until it feels obvious.",
                       "Then do the practice set in order: the first question is the same idea with easier numbers.",
                       "Come back tomorrow and redo the original question without looking."]}


def _resources(s: Session) -> list[dict]:
    out = []
    for c in (s.diag.get("concepts") or [])[:2]:
        if c.get("title") and c.get("text"):
            out.append({"title": c["title"], "text": c["text"], "kind": "note"})
    if s.chapter in _NCERT:
        title, url = _NCERT[s.chapter]
        out.append({"title": f"NCERT Class 10 Maths, {title}", "url": url, "kind": "book",
                    "text": "Read the worked examples, then try the exercises at the end of the chapter."})
    return out


EXPLAIN_PROMPT = """Explain one student's mistake for their session report. The reader is a Class 10 student.

Facts (all verified):
{facts}

Write three parts, in plain English, using the student's own lines and numbers:
- what_happened: one or two sentences. Quote the line before and the line they wrote, and say exactly what they did.
- why_wrong: two or three sentences. Why that move is not allowed. If a verified_number_check is given, use exactly
  those numbers; never calculate anything yourself and never write any other computed value.
- remember: one short sentence they can say in their head next time.
No LaTeX, no $ signs; write maths as plain text (x^2, sqrt(5)). No greeting, no praise, no emojis."""


def _mistake_note(s: Session) -> dict:
    """A plain, specific explanation of this student's mistake, written once per session (verified facts in,
    knowledge-base fallback out)."""
    if "_explain" in s.diag:
        return s.diag["_explain"]
    n = (s.fw or 0) + 1
    before = s.diag.get("prev") or s.question
    broken = s.steps[s.fw] if s.fw is not None else ""
    fallback = {"what_happened": f"In line {n} you went from \"{before}\" to \"{broken}\". {s.m.get('description', '')}",
                "why_wrong": s.m.get("why", ""), "remember": s.m.get("rule", "")}
    if s.fw is None:
        s.diag["_explain"] = fallback
        return fallback
    check = ""
    var = s.truth.univariate
    if var is not None and s.problem.equations:
        try:
            r0 = checker.parse_step(s.problem.equations[0]).relations[0]
            v = _student_value(s, var)
            lhs, rhs = sp.nsimplify((r0.lhs).subs(var, v)), sp.nsimplify(r0.rhs.subs(var, v))
            if lhs != rhs:
                check = (f"putting their wrong value {var} = {v} into {s.problem.equations[0]} gives "
                         f"{sp.sstr(lhs)} on the left and {sp.sstr(rhs)} on the right, so it is not a solution")
        except (MathParseError, IndexError, TypeError, AttributeError):
            check = ""
    facts = {"question": s.question, "line_before": before, "line_written": broken, "line_number": n,
             "verified_number_check": check or "(none: do not invent one)",
             "the_wrong_rule_they_used": s.m.get("pattern"), "the_true_rule": s.m.get("rule"),
             "why_students_do_this": s.m.get("why"), "their_corrected_line": s.corrected or "(not recorded)",
             "correct_final_answer": s.truth.answer_text()}
    try:
        e = get_llm().json(EXPLAIN_PROMPT.format(facts="\n".join(f"- {k}: {v}" for k, v in facts.items())),
                           Explanation, temperature=0.3)
        out = {k: v.replace("$", "").strip() for k, v in e.model_dump().items()}
        if not all(out.values()) or any(len(v) > 500 for v in out.values()):
            out = fallback
    except LLMUnavailable:
        out = fallback
    s.diag["_explain"] = out
    return out


def report(s: Session, mastered: bool) -> dict:
    """The end-of-session report: what went wrong, how each answer went, what to upskill, what to grind,
    and a revision sheet for the chapter."""
    tally = {k: sum(1 for r in s.responses if r["verdict"] == k) for k in ("correct", "partial", "wrong", "help", "question")}
    skills = _skills(s, mastered)
    upskill = [f"{sk['skill']}: {sk['evidence']}" for sk in skills if sk["level"] != "strong"]
    rev = _revision_data().get(s.chapter, {})
    bank = bank_by_id()
    believed, true_rule = s.m.get("pattern"), s.m.get("rule")
    if (c := s.m.get("choice")) and "{rhs}" in c["wrong"] and (r0 := _prev_relation(s)) is not None:  # their numbers
        believed, true_rule = c["wrong"].format(rhs=sp.sstr(r0.rhs)), c["right"].format(rhs=sp.sstr(r0.rhs))
    traps = sorted(({"title": m["title"], "wrong": m["pattern"], "right": m["rule"], "yours": m["id"] == s.m.get("id")}
                    for m in bank.values() if m["chapter"] == s.chapter and not m["id"].startswith("GEN-")),
                   key=lambda t: not t["yours"])
    return {
        "name": s.name, "question": s.question, "steps": list(s.steps), "track": track(s),
        "answer": s.truth.answer_text(), "corrected": s.corrected, "explain": _mistake_note(s),
        "coach": _coach(s, skills),
        "resources": _resources(s),
        "misconception": {"title": s.m.get("title"), "believed": believed, "rule": true_rule,
                          "why": s.m.get("why"), "kind": _kind_seen(s),
                          "where": None if s.fw is None else {"line": s.fw + 1, "text": s.steps[s.fw],
                                                               "before": s.diag.get("prev")}},
        "responses": s.responses,
        "tally": tally,
        "skills": skills,
        "upskill": upskill,
        "grind": _grind(s),
        "revision": {"chapter": rev.get("title", s.chapter), "formulas": rev.get("formulas", []),
                     "patterns": rev.get("patterns", []),
                     "notes": [{"title": c["title"], "text": c["text"]} for c in load_concepts() if c["chapter"] == s.chapter],
                     "traps": traps},
    }


def profile(s: Session) -> str:
    return "quick" if s.peak_confusion < 1 and len(s.used) <= 1 else "needed support"


def practice(s: Session) -> str | None:
    """One thing to do tomorrow, for anyone who needed help: retrieval beats re-reading."""
    if profile(s) == "quick":
        return None
    tw = s.m.get("twin")
    if tw and "twin" not in s.used:
        return tw["question"]
    return f"Redo this question tomorrow on a blank page, without looking: {s.question}"


def _done(s: Session, etype: str, event: dict, text: str) -> dict:
    """After the session the loop stays open: any doubt about this chapter gets a real answer."""
    ui = _ui(s, "done", summary=summary(s, "taught_back" in s.path))
    if not text:
        return _reply(s, "Koi doubt ho toh neeche likho 🙂", ui)
    rev = _revision_data().get(s.chapter, {})
    msg = say(s, "The session is over and the student has a doubt. Answer it fully and clearly in at most 5 short "
                 "sentences (the answer may now be shown). Use the facts; if the doubt is outside this chapter, answer "
                 "briefly and suggest what to revise. End by inviting another doubt.",
              f"Accha sawaal! Yaad rakho: {s.m['rule']}. {s.m['explanation']} Aur koi doubt?",
              {"rule": s.m["rule"], "explanation": s.m["explanation"], "why": s.m["why"],
               "chapter_formulas": "; ".join(f"{f['name']}: {f['formula']}" for f in rev.get("formulas", [])),
               "correct_answer": s.truth.answer_text()}, student=text, reveal=True)
    return _reply(s, msg, ui, visual=_visual(s))
