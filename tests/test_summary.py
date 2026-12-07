from types import SimpleNamespace

import anthropic

from gpc.summary import AI_MODE, OFFLINE_MODE, _ask_claude, summarize

FACTS = {"graduation": "spring 2030", "target": "spring 2028", "reachable": "",
         "missing": "", "bottlenecks": "Sensor Technologies (autumn 2028)"}


def test_template_without_a_model(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    text, mode = summarize(FACTS)

    assert mode == OFFLINE_MODE
    assert "spring 2030" in text and "is not reachable" in text


def test_model_text_is_used_and_gets_the_language():
    seen = {}

    def fake(facts, language):
        seen["language"] = language
        return "Valmistut keväällä 2030."

    text, mode = summarize(FACTS, "fi", ask_model=fake)

    assert (text, mode) == ("Valmistut keväällä 2030.", AI_MODE)
    assert seen["language"] == "Finnish"


def test_model_failure_falls_back_to_the_template():
    def broken(facts, language):
        raise RuntimeError("network down")

    _, mode = summarize(FACTS, ask_model=broken)

    assert mode == OFFLINE_MODE


def test_reply_with_only_thinking_gives_empty_text(monkeypatch):
    sent = {}

    class FakeClient:
        def __init__(self, **kwargs):
            sent.update(kwargs)
            self.messages = self

        def create(self, **kwargs):
            sent.update(kwargs)
            return SimpleNamespace(content=[SimpleNamespace(type="thinking")])

    monkeypatch.setattr(anthropic, "Anthropic", FakeClient)

    assert _ask_claude(FACTS, "Finnish") == ""
    assert sent["max_tokens"] == 2000  # room for thinking and for the text
    assert (sent["timeout"], sent["max_retries"]) == (30.0, 0)


def test_summary_that_translates_a_course_name_is_not_used():
    def fake(facts, language):
        return "Seuraa kurssia Anturiteknologiat."

    text, mode = summarize(FACTS, "fi", ask_model=fake, keep_names=["Sensor Technologies"])

    assert mode == OFFLINE_MODE
    assert "Sensor Technologies" in text


def test_summary_that_keeps_the_course_names_is_used():
    def fake(facts, language):
        return "Seuraa kurssia Sensor Technologies."

    # "Thesis" is not in the English template, so the summary need not mention it.
    _, mode = summarize(FACTS, "fi", ask_model=fake, keep_names=["Sensor Technologies", "Thesis"])

    assert mode == AI_MODE
