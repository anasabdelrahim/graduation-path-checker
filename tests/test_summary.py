from gpc.summary import AI_MODE, OFFLINE_MODE, summarize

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
