"""Deterministic maths verification with SymPy.

The LLM is allowed to *transcribe* maths (photo -> text) and to *talk*, but it is
never trusted to decide whether a step is right. That decision is made here.

Core idea: every problem is formalised as a set of equations whose solution(s)
we compute with SymPy (the ground truth). A student step is a relation (or a
group of relations joined by "and"/"or"). A step is *sound* if every true
solution satisfies it. The first unsound step is where the student's thinking
broke. For one-variable "solve" problems we additionally compare solution sets,
which catches lost roots and extra (extraneous) roots.

Security: text that reaches `parse_expr` (which uses eval internally) is first
normalised and checked against a strict allow-list of characters and
identifiers, so a prompt-injected photo cannot run code.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)
FUNCS = {"sqrt": sp.sqrt, "pi": sp.pi, "Abs": sp.Abs}
ALLOWED_CHARS = re.compile(r"^[A-Za-z0-9_+\-*/^().\s]*$")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
SYMBOL_NAME = re.compile(r"^[A-Za-z](_[A-Za-z0-9]+)?$")
TOL = 1e-9


class MathParseError(ValueError):
    pass


# ---------------------------------------------------------------- parsing ---

_UNICODE = {
    "−": "-", "–": "-", "—": "-", "×": "*", "·": "*", "÷": "/", "²": "^2", "³": "^3",
    "⁴": "^4", "½": "(1/2)", "π": "pi", "√": "sqrt", "≡": "=", "：": ":",
}


def normalise(text: str) -> str:
    t = text.strip()
    for k, v in _UNICODE.items():
        t = t.replace(k, v)
    t = t.replace("**", "^")
    # sqrt40 / sqrt 40 / sqrt x  ->  sqrt(40)
    t = re.sub(r"sqrt\s*([0-9.]+|[A-Za-z](?:_[A-Za-z0-9]+)?)", r"sqrt(\1)", t)
    # LaTeX-ish leftovers the transcriber might emit
    t = t.replace("\\cdot", "*").replace("\\times", "*").replace("\\left", "").replace("\\right", "")
    t = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"((\1)/(\2))", t)
    t = re.sub(r"\\sqrt\{([^{}]*)\}", r"sqrt(\1)", t)
    t = t.replace("{", "(").replace("}", ")").replace("[", "(").replace("]", ")")
    return t


def parse_expression(text: str) -> sp.Expr:
    t = normalise(text)
    if not t:
        raise MathParseError("empty expression")
    if not ALLOWED_CHARS.match(t):
        raise MathParseError(f"unsupported characters in {text!r}")
    local: dict[str, object] = dict(FUNCS)
    for name in IDENT.findall(t):
        if name in FUNCS:
            continue
        if not SYMBOL_NAME.match(name):
            # Allow plain multi-letter runs like "xy" (implicit product) but nothing
            # that looks like a python attribute / dunder / function call.
            if "_" in name or len(name) > 3:
                raise MathParseError(f"unsupported name {name!r} in {text!r}")
            continue
        local[name] = sp.Symbol(name)
    try:
        expr = parse_expr(t, local_dict=local, global_dict={"Integer": sp.Integer, "Float": sp.Float,
                                                              "Rational": sp.Rational, "Symbol": sp.Symbol},
                          transformations=TRANSFORMS, evaluate=True)
    except Exception as e:  # noqa: BLE001 - surface as a parse error
        raise MathParseError(f"could not parse {text!r}: {e}") from e
    if not isinstance(expr, sp.Expr):
        raise MathParseError(f"not an expression: {text!r}")
    return sp.nsimplify(expr, rational=True) if expr.has(sp.Float) else expr


@dataclass
class Relation:
    lhs: sp.Expr | None  # None => bare value ("52"), interpreted as target = value
    rhs: sp.Expr
    text: str

    def as_expr(self, target: sp.Symbol | None) -> sp.Expr | None:
        lhs = self.lhs if self.lhs is not None else target
        if lhs is None:
            return None
        return lhs - self.rhs


@dataclass
class Step:
    relations: list[Relation]
    logic: Literal["and", "or"] = "and"
    text: str = ""

    @property
    def symbols(self) -> set[sp.Symbol]:
        s: set[sp.Symbol] = set()
        for r in self.relations:
            s |= r.rhs.free_symbols
            if r.lhs is not None:
                s |= r.lhs.free_symbols
        return s


def _split_top_level(text: str, sep: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == sep and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p for p in (x.strip() for x in parts) if p]


def parse_step(text: str) -> Step:
    """Parse one written step, e.g. "x = 2, 3", "x = (5 ± 1)/2", "D = 25 - 24 = 1",
    "a = 2, d = 5", "x - 2 = 0 or x - 3 = 0", "52"."""
    raw = text.strip().rstrip(".")
    raw = re.sub(r"^(therefore|hence|so|thus|=>|⇒|∴)\s*", "", raw, flags=re.I)
    logic: Literal["and", "or"] | None = None
    if re.search(r"\bor\b", raw, flags=re.I):
        pieces, logic = re.split(r"\bor\b", raw, flags=re.I), "or"
    elif re.search(r"\band\b", raw, flags=re.I):
        pieces, logic = re.split(r"\band\b", raw, flags=re.I), "and"
    else:
        pieces = [p for chunk in _split_top_level(raw, ";") for p in _split_top_level(chunk, ",")]
    pieces = [p.strip() for p in pieces if p.strip()]

    # Expand ± into two pieces joined by "or".
    expanded: list[str] = []
    for p in pieces:
        if "±" in p or "+-" in p or "+/-" in p:
            q = p.replace("+/-", "±").replace("+-", "±")
            expanded += [q.replace("±", "+", 1), q.replace("±", "-", 1)]
            logic = "or"
        else:
            expanded.append(p)

    relations: list[Relation] = []

    prev_lhs: sp.Expr | None = None
    for p in expanded:
        sides = [s for s in p.split("=")]
        if any(not s.strip() for s in sides[1:]) or (len(sides) > 1 and not sides[0].strip()):
            # "= 2 + 50" continuation of an earlier line, or "x = " junk
            sides = [s for s in sides if s.strip()]
            if not sides:
                continue
            if prev_lhs is not None and len(sides) == 1:
                relations.append(Relation(prev_lhs, parse_expression(sides[0]), p))
                continue
        exprs = [parse_expression(s) for s in sides if s.strip()]
        if len(exprs) == 1:
            if prev_lhs is not None:  # "x = 2, 3" -> second piece inherits "x ="
                relations.append(Relation(prev_lhs, exprs[0], p))
            else:
                relations.append(Relation(None, exprs[0], p))
            continue
        for a, b in zip(exprs, exprs[1:]):  # chained a = b = c
            relations.append(Relation(a, b, p))
        prev_lhs = exprs[0]


    if not relations:
        raise MathParseError(f"no maths found in {text!r}")
    if logic is None:
        same_symbol_lhs = (
            len(relations) > 1
            and all(isinstance(r.lhs, sp.Symbol) for r in relations)
            and len({r.lhs for r in relations}) == 1
        )
        # "x = 2, 3" / "x = 2, x = 3" are alternatives; "a = 2, d = 5" and
        # chained "D = 25 - 24 = 1" are simultaneous facts.
        logic = "or" if same_symbol_lhs else "and"
    return Step(relations, logic, text)


# ----------------------------------------------------------- ground truth ---

@dataclass
class Problem:
    equations: list[str]
    unknowns: list[str]
    target: list[str]
    kind: Literal["solve", "evaluate"] = "solve"


@dataclass
class Truth:
    solutions: list[dict[sp.Symbol, sp.Expr]]
    target: list[sp.Symbol]
    univariate: sp.Symbol | None  # the single solve variable when there is one

    @property
    def answer_values(self) -> list[dict[str, str]]:
        return [{str(t): str(s[t]) for t in self.target if t in s} for s in self.solutions]

    def answer_text(self) -> str:
        if not self.solutions:
            return "no real solution"
        if len(self.target) == 1:
            t = self.target[0]
            vals = sorted({s[t] for s in self.solutions if t in s}, key=lambda v: float(sp.N(v)))
            return " or ".join(f"{t} = {sp.sstr(v)}" for v in vals)
        return "; ".join(", ".join(f"{t} = {sp.sstr(s[t])}" for t in self.target if t in s) for s in self.solutions)


def _is_real(v: sp.Expr) -> bool:
    try:
        return abs(complex(sp.N(v)).imag) < TOL
    except TypeError:
        return False


def solve_problem(problem: Problem) -> Truth:
    eqs = []
    for e in problem.equations:
        st = parse_step(e)
        for r in st.relations:
            if r.lhs is None:
                raise MathParseError(f"problem equation needs '=': {e!r}")
            eqs.append(sp.Eq(r.lhs, r.rhs))
    unknowns = [sp.Symbol(u) for u in problem.unknowns]
    sols = sp.solve(eqs, unknowns, dict=True)
    sols = [s for s in sols if all(_is_real(v) for v in s.values())]
    # keep only fully determined solutions
    sols = [s for s in sols if all(not v.free_symbols for v in s.values())]
    target = [sp.Symbol(t) for t in problem.target]
    solve_vars = [u for u in unknowns if any(u in eq.free_symbols for eq in eqs)]
    uni = None
    distinct = {tuple(sorted((str(k), sp.sstr(v)) for k, v in s.items())) for s in sols}
    if len(target) == 1 and len(distinct) >= 1:
        uni = target[0]
    if len(solve_vars) == 1:
        uni = solve_vars[0]
    return Truth(sols, target, uni)


# ------------------------------------------------------------- checking ---

@dataclass
class StepVerdict:
    index: int
    text: str
    status: Literal["ok", "wrong", "unverifiable", "unparseable"]
    reason: str = ""
    follows_from_previous: bool | None = None  # for steps after the break: "error carried forward"
    details: dict = field(default_factory=dict)


def _holds(expr: sp.Expr, sol: dict) -> bool | None:
    val = expr.subs(sol)
    if val.free_symbols:
        return None
    try:
        return abs(complex(sp.N(val, 30))) < TOL
    except TypeError:
        return None


def _step_holds(step: Step, sol: dict, target: sp.Symbol | None) -> bool | None:
    results = []
    for r in step.relations:
        e = r.as_expr(target)
        results.append(None if e is None else _holds(e, sol))
    if step.logic == "and":
        if any(x is False for x in results):
            return False
        return None if any(x is None for x in results) else True
    if any(x is True for x in results):
        return True
    return None if any(x is None for x in results) else False


def _solution_set(step: Step, var: sp.Symbol, target: sp.Symbol | None) -> sp.Set | None:
    sets = []
    for r in step.relations:
        e = r.as_expr(target)
        if e is None or e.free_symbols - {var}:
            return None
        if sp.simplify(e) == 0:
            sets.append(sp.S.Reals)
            continue
        try:
            sets.append(sp.solveset(e, var, domain=sp.S.Reals))
        except Exception:  # noqa: BLE001
            return None
    if not sets:
        return None
    if step.logic == "or":
        return sp.Union(*sets)
    return sp.Intersection(*sets)


def is_identity(step: Step) -> bool:
    return all(r.lhs is not None and sp.simplify(r.lhs - r.rhs) == 0 for r in step.relations)


def check_step(step: Step, truth: Truth) -> tuple[str, str, dict]:
    """Return (status, reason, details) for one step against ground truth."""
    target = truth.target[0] if len(truth.target) == 1 else None
    if is_identity(step):
        return "ok", "algebraic rewrite (identity)", {}
    if not truth.solutions:
        return "unverifiable", "problem has no real solution to test against", {}
    failing = []
    unknown = False
    for sol in truth.solutions:
        h = _step_holds(step, sol, target)
        if h is False:
            failing.append({str(k): sp.sstr(v) for k, v in sol.items() if k in step.symbols or k == target})
        elif h is None:
            unknown = True
    if failing:
        lost = len(failing) < len(truth.solutions)  # true for some solutions, not all
        return "wrong", ("loses a correct solution" if lost else "not true for the correct solution"), {"fails_at": failing}
    var = truth.univariate
    if var is not None and step.symbols <= {var} | ({target} if target else set()):
        s = _solution_set(step, var, target)
        true_set = sp.FiniteSet(*[sol[var] for sol in truth.solutions if var in sol])
        if s is not None and s != sp.S.Reals and true_set:
            extra = sp.Complement(s, true_set)
            if extra != sp.S.EmptySet and extra.is_empty is False:
                return "wrong", "introduces a value that is not a solution", {"extra": sp.sstr(extra)}
    if unknown:
        return "unverifiable", "uses a quantity I can't check", {}
    return "ok", "true for the correct solution", {}


def _follows(prev: Step | None, cur: Step, truth: Truth) -> bool | None:
    """For steps after the break: does `cur` follow from `prev` (error carried forward)?"""
    var = truth.univariate
    if prev is None or var is None:
        return None
    target = truth.target[0] if len(truth.target) == 1 else None
    a, b = _solution_set(prev, var, target), _solution_set(cur, var, target)
    if a is None or b is None:
        return None
    try:
        return bool(a == b) or (a != sp.S.Reals and b.is_subset(a) and a.is_subset(b))
    except Exception:  # noqa: BLE001
        return None


@dataclass
class Analysis:
    verdicts: list[StepVerdict]
    first_wrong: int | None  # 0-based index into steps
    answer_correct: bool | None
    truth: Truth

    def to_dict(self) -> dict:
        return {
            "verdicts": [v.__dict__ for v in self.verdicts],
            "first_wrong": self.first_wrong,
            "answer_correct": self.answer_correct,
            "correct_answer": self.truth.answer_text(),
        }


def analyse(step_texts: list[str], truth: Truth) -> Analysis:
    verdicts: list[StepVerdict] = []
    parsed: list[Step | None] = []
    first_wrong: int | None = None
    for i, t in enumerate(step_texts):
        try:
            st = parse_step(t)
        except MathParseError as e:
            parsed.append(None)
            verdicts.append(StepVerdict(i, t, "unparseable", str(e)))
            continue
        parsed.append(st)
        status, reason, details = check_step(st, truth)
        v = StepVerdict(i, t, status, reason, details=details)  # type: ignore[arg-type]
        if status == "wrong" and first_wrong is None:
            first_wrong = i
        elif first_wrong is not None and i > first_wrong:
            prev = next((p for p in reversed(parsed[:-1]) if p is not None), None)
            v.follows_from_previous = _follows(prev, st, truth)
        verdicts.append(v)
    answer_correct = None
    last = next((p for p in reversed(parsed) if p is not None), None)
    if last is not None:
        answer_correct = check_answer(last, truth)
    return Analysis(verdicts, first_wrong, answer_correct, truth)


def check_answer(step: Step, truth: Truth) -> bool | None:
    """Is this step a complete, correct final answer (all solutions, nothing extra)?"""
    if len(truth.target) != 1:
        ok = all(_step_holds(step, s, None) for s in truth.solutions)
        names = {str(r.lhs) for r in step.relations if r.lhs is not None}
        return ok and names >= {str(t) for t in truth.target}
    t = truth.target[0]
    rels = step.relations
    if not all((r.lhs is None or r.lhs == t) and not r.rhs.free_symbols for r in rels):
        return False
    given = {sp.nsimplify(r.rhs) for r in rels}
    expected = {sp.nsimplify(s[t]) for s in truth.solutions if t in s}
    return {sp.simplify(g) for g in given} == {sp.simplify(e) for e in expected}


def check_text_step(text: str, truth: Truth) -> dict:
    """Check a single step typed by the student (used by the fix / twin widgets)."""
    try:
        st = parse_step(text)
    except MathParseError as e:
        return {"status": "unparseable", "reason": str(e), "is_final_answer": False}
    status, reason, details = check_step(st, truth)
    return {"status": status, "reason": reason, "details": details,
            "is_final_answer": bool(check_answer(st, truth))}


def evaluate(expressions: list[str], values: dict[str, float]) -> list[str]:
    """Plug numbers into expressions (powers the 'try it with numbers' widget)."""
    subs = {sp.Symbol(k): sp.nsimplify(v) for k, v in values.items()}
    out = []
    for e in expressions:
        val = parse_expression(e).subs(subs)
        out.append(sp.sstr(sp.nsimplify(val)) if not val.free_symbols else sp.sstr(val))
    return out
