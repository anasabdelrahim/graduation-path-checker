import json

import pytest

from gpc.curriculum import load_curriculum
from gpc.matching import AI_MODE, OFFLINE_MODE, Match, match_courses

COURSES, _ = load_curriculum("TXD25S1")


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch):
    """The tests must never call the real API."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def fake_model(code, confident=True):
    """A stand-in for the API that gives every line the same answer."""

    def ask(lines, course_list):
        matches = [
            {"line": number, "code": code, "confident": confident}
            for number in range(len(lines))
        ]
        return json.dumps({"matches": matches})

    return ask


def test_line_with_a_course_code_needs_no_model():
    def must_not_be_called(lines, course_list):
        raise AssertionError("the model was called")

    results, _ = match_courses("TX00FL93 5 op\n\n", COURSES, must_not_be_called)

    assert results == [Match("TX00FL93 5 op", "TX00FL93", "matched")]


def test_offline_ignores_credits_grade_and_date():
    line = "Sensor technology 5 op 4 12.05.2025"

    results, mode = match_courses(line, COURSES)

    # The score is 89, so the student has to confirm it.
    assert results == [Match(line, "TX00FL93", "uncertain")]
    assert mode == OFFLINE_MODE


def test_offline_does_not_match_a_finnish_name():
    results, _ = match_courses("Anturiteknologia", COURSES)

    assert results[0].status != "matched"


def test_course_number_in_the_name_is_kept():
    results, _ = match_courses("Engineering Mathematics 2 5 op 4", COURSES)

    assert results[0].code == "TX00FL70"
    assert results[0].status == "matched"


def test_missing_course_number_must_be_confirmed():
    results, _ = match_courses("Engineering Mathematics 5 op", COURSES)

    assert results[0].status == "uncertain"


def test_ai_match():
    results, mode = match_courses("Anturiteknologia", COURSES, fake_model("TX00FL93"))

    assert results == [Match("Anturiteknologia", "TX00FL93", "matched")]
    assert mode == AI_MODE


def test_ai_not_confident():
    ask = fake_model("TX00FL93", confident=False)

    results, _ = match_courses("Anturiteknologia", COURSES, ask)

    assert results[0].status == "uncertain"


def test_ai_code_outside_the_curriculum_is_not_accepted():
    results, _ = match_courses("Anturiteknologia", COURSES, fake_model("ZZ99ZZ99"))

    assert results == [Match("Anturiteknologia", None, "no match")]


def test_model_sees_no_grades_dates_or_credits():
    seen = []

    def ask(lines, course_list):
        seen.extend(lines)
        return fake_model(None)(lines, course_list)

    match_courses("Anturiteknologia 5 op 4 HYV 12.05.2025", COURSES, ask)

    assert seen == ["Anturiteknologia"]


def broken_model(lines, course_list):
    raise ConnectionError("no network")


def bad_json_model(lines, course_list):
    return "sorry, I cannot do that"


def short_answer_model(lines, course_list):
    return '{"matches": []}'


@pytest.mark.parametrize("ask", [broken_model, bad_json_model, short_answer_model])
def test_failing_model_falls_back_to_offline(ask):
    results, mode = match_courses("Sensor Technologies", COURSES, ask)

    assert results == [Match("Sensor Technologies", "TX00FL93", "matched")]
    assert mode == OFFLINE_MODE
