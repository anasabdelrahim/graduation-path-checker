from types import SimpleNamespace

import anthropic

from gpc.answers import AI_MODE, CODE_MODE, build_answers, course_names, numbers_in, translate

FACTS = {
    "graduation": "4/2030 (spring 2030)", "missing": 0, "target": "4/2028 (spring 2028)",
    "reachable": False, "limit": 30, "planned_credits": 170, "floor_semesters": 6,
    "floor_end": "2/2029 (autumn 2029)",
    "bottlenecks": [("Embedded Programming", "1/2028 (autumn 2028)")],
    "moved": ["Analog Electronics"], "faster": [(40, "4/2029 (spring 2029)")],
    "prereq_notes": [("Embedded Programming", "Microcontrollers and Programming")],
    "unscheduled": [],
}


def test_every_answer_comes_from_the_facts():
    answers = dict((key, text) for key, _, text in build_answers(FACTS))

    assert "4/2030 (spring 2030)" in answers["when"] and "is not reachable" in answers["when"]
    assert "170 cr at 30 cr per semester" in answers["why"] and "Embedded Programming" in answers["why"]
    assert "with 40 cr per semester, 4/2029 (spring 2029)" in answers["faster"]
    assert "You decide" in answers["faster"]
    assert "Microcontrollers and Programming" in answers["watch"]


def test_missing_credits_means_no_date():
    when = build_answers(dict(FACTS, missing=15, target=""))[0][2]

    assert "There is no graduation date yet" in when and "15 cr" in when


def test_english_needs_no_model():
    def boom(texts, language):
        raise AssertionError("must not be called")

    answers = build_answers(FACTS)
    assert translate(answers, "en", ask_model=boom) == (answers, CODE_MODE)


def test_translation_must_keep_the_numbers():
    answers = build_answers(FACTS)

    def fake(texts, language):
        good = [f"[{language}] {text}" for text in texts]
        good[0] = good[0].replace("2030", "2031")  # a changed number
        return good

    checked, mode = translate(answers, "fi", ask_model=fake)

    assert mode == AI_MODE
    assert checked[0][2] == answers[0][2]  # the changed one stays in English
    assert checked[1][2].startswith("[Finnish]")


def test_failed_call_shows_english():
    def broken(texts, language):
        raise RuntimeError("no network")

    answers = build_answers(FACTS)
    checked, mode = translate(answers, "fi", ask_model=broken)

    assert mode == CODE_MODE
    assert [text for _, _, text in checked] == [text for _, _, text in answers]


def test_numbers_in():
    assert numbers_in("4/2030 and 30 cr") == ["2030", "30", "4"]


def test_translation_must_keep_the_course_names():
    answers = build_answers(FACTS)

    def fake(texts, language):
        return ["[fi] " + text.replace("Embedded Programming", "Sulautettu ohjelmointi")
                for text in texts]

    checked, _ = translate(answers, "fi", ask_model=fake, keep_names=course_names(FACTS))
    by_key = {key: text for key, _, text in checked}
    english = {key: text for key, _, text in answers}

    assert by_key["why"] == english["why"]  # a course name was translated
    assert by_key["watch"] == english["watch"]
    assert by_key["when"].startswith("[fi]")  # no course name in this one


def test_course_names_come_from_the_facts():
    facts = dict(FACTS, unscheduled=["Thesis"])

    assert set(course_names(facts)) == {
        "Embedded Programming", "Analog Electronics", "Microcontrollers and Programming", "Thesis"}


def test_one_is_singular():
    why = build_answers(dict(FACTS, floor_semesters=1))[1][2]

    assert "at least 1 semester," in why
    assert "1 of your courses runs rarely" in why
    assert "1 course moved later because its earlier semester" in why


def test_two_is_plural():
    facts = dict(FACTS, floor_semesters=2, bottlenecks=FACTS["bottlenecks"] * 2,
                 moved=["Analog Electronics", "Physics"])
    why = build_answers(facts)[1][2]

    assert "at least 2 semesters," in why
    assert "2 of your courses run rarely" in why
    assert "2 courses moved later because their earlier semester" in why


def test_prompt_lists_the_names_and_asks_for_the_digit_1(monkeypatch):
    # Finnish tends to write "1 course" as "yksi kurssi", which fails the number check.
    sent = {}

    class FakeClient:
        def __init__(self, **kwargs):
            sent.update(kwargs)
            self.messages = self

        def create(self, **kwargs):
            sent.update(kwargs)
            block = SimpleNamespace(type="text", text='{"answers": []}')
            return SimpleNamespace(content=[block])

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(anthropic, "Anthropic", FakeClient)
    translate(build_answers(FACTS), "fi", keep_names=["Radio Technology"])
    prompt = sent["messages"][0]["content"]

    assert "never translate them: Radio Technology." in prompt
    assert "never write the number 1 as a word" in prompt
    assert (sent["timeout"], sent["max_retries"]) == (30.0, 0)


def test_finnish_questions_are_fixed_text():
    def broken(texts, language):
        raise RuntimeError("no network")

    checked, _ = translate(build_answers(FACTS), "fi", ask_model=broken)

    assert [question for _, question, _ in checked] == [
        "Milloin voin valmistua?",
        "Mikä ratkaisee valmistumispäiväni?",
        "Voinko valmistua aiemmin?",
        "Mitä minun kannattaa kysyä tuutoriltani?",
    ]
