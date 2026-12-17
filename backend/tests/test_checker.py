import pytest

from app.checker import (
    MathParseError,
    Problem,
    analyse,
    check_text_step,
    evaluate,
    parse_expression,
    parse_step,
    solve_problem,
)

QUAD = Problem(["x^2 - 5x + 6 = 0"], ["x"], ["x"])
SQUARE = Problem(["(x+3)^2 = 49"], ["x"], ["x"])
AP = Problem(["a = 2", "d = 5", "a_10 = a + (10-1)*d"], ["a", "d", "a_10"], ["a_10"], "evaluate")
PAIR = Problem(["x + y = 5", "2x + 3y = 12"], ["x", "y"], ["x", "y"])


def test_sign_slip_fast_student():
    a = analyse(["x^2 - 5x + 6 = 0", "x^2 - 3x - 2x + 6 = 0", "x(x-3) - 2(x-3) = 0",
                 "(x-2)(x-3) = 0", "x = -2, -3"], solve_problem(QUAD))
    assert a.first_wrong == 4
    assert a.answer_correct is False
    assert a.truth.answer_text() == "x = 2 or x = 3"


def test_square_misconception_confused_student():
    a = analyse(["(x+3)^2 = 49", "x^2 + 9 = 49", "x^2 = 40", "x = ±√40"], solve_problem(SQUARE))
    assert a.first_wrong == 1
    # later steps were correctly derived from the wrong step: error carried forward
    assert a.verdicts[2].follows_from_previous is True
    assert a.verdicts[3].follows_from_previous is True


def test_correct_solution():
    a = analyse(["(x+3)^2 = 49", "x + 3 = ±7", "x = 4 or x = -10"], solve_problem(SQUARE))
    assert a.first_wrong is None and a.answer_correct is True


def test_lost_root():
    a = analyse(["(x+3)^2 = 49", "x + 3 = 7", "x = 4"], solve_problem(SQUARE))
    assert a.first_wrong == 1
    assert a.verdicts[1].reason == "loses a correct solution"


def test_ap_wrong_formula():
    a = analyse(["a = 2, d = 7 - 2 = 5", "a_10 = a + 10d", "a_10 = 2 + 50", "a_10 = 52"], solve_problem(AP))
    assert a.first_wrong == 1
    assert a.truth.answer_text() == "a_10 = 47"


def test_linear_pair():
    a = analyse(["x = 5 - y", "2(5 - y) + 3y = 12", "10 - y = 12", "y = -2", "x = 7"],
                solve_problem(PAIR))
    assert a.first_wrong == 2  # 10 - 2y + 3y = 10 + y, not 10 - y


def test_extraneous_root_detected():
    r = check_text_step("x = 2 or x = 3 or x = 0", solve_problem(QUAD))
    assert r["status"] == "wrong"


def test_identity_rewrite_is_ok():
    r = check_text_step("x^2 - 5x + 6 = (x-2)(x-3)", solve_problem(QUAD))
    assert r["status"] == "ok"


def test_final_answer_detection():
    truth = solve_problem(QUAD)
    assert check_text_step("x = 3, 2", truth)["is_final_answer"] is True
    assert check_text_step("x = 2", truth)["is_final_answer"] is False
    assert check_text_step("47", solve_problem(AP))["is_final_answer"] is True


def test_parse_variants():
    assert parse_step("x = 2, 3").logic == "or"
    assert parse_step("a = 2, d = 5").logic == "and"
    assert parse_step("x = (5 ± 1)/2").logic == "or"
    assert len(parse_step("D = 25 - 24 = 1").relations) == 2
    assert str(parse_expression("2x² − 3x")) == "2*x**2 - 3*x"


@pytest.mark.parametrize("evil", ["__import__('os').system('ls')", "x.__class__", "open('f')", "lambda: 1"])
def test_rejects_code(evil):
    with pytest.raises(MathParseError):
        parse_expression(evil)


def test_evaluate_counterexample():
    assert evaluate(["(a+b)^2", "a^2 + b^2"], {"a": 1, "b": 1}) == ["4", "2"]


@pytest.mark.parametrize("question,first,miscopy", [
    ("2x + 5 = 11", "2x = 11 + 5", False),        # transposing error, not a misread
    ("5 - (x - 2) = 4", "5 - x - 2 = 4", False),  # distribution error
    ("3x + 6 = 15", "x + 6 = 5", False),
    ("x^2 - 5x + 6 = 0", "x^2 + 5x + 6 = 0", True),  # copied a sign wrong
    ("2x^2 + 7x + 3 = 0", "x^2 + 7x + 3 = 0", True),  # dropped a coefficient
    ("(x + 3)^2 = 49", "(x + 3)^2 = 47", True),
])
def test_misread_detection(question, first, miscopy):
    from app.understand import looks_like_miscopy
    assert looks_like_miscopy(question, first) is miscopy
