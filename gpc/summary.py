"""A short plain-language summary of a finished plan.

Every number in the summary is computed by plain Python first. The model only
turns those facts into sentences, in English or Finnish. Without a key, or if the
call fails, a fixed English template is used, and the page says which one it was.
"""

import logging
import os

AI_MODE = "AI (Claude)"
OFFLINE_MODE = "offline (template)"
LANGUAGES = {"en": "English", "fi": "Finnish"}


def summarize(facts, language="en", ask_model=None, keep_names=()):
    """Return (summary text, mode). facts is a dict of already computed strings.

    The AI text must keep, unchanged, every course name (from keep_names) that the
    English template mentions. If it does not, the template is used.
    """
    template = _template(facts)
    if ask_model is None and os.environ.get("ANTHROPIC_API_KEY"):
        ask_model = _ask_claude
    if ask_model:
        try:
            text = ask_model(facts, LANGUAGES.get(language, "English")).strip()
            if text and all(name in text for name in keep_names if name in template):
                return text, AI_MODE
            logging.warning("AI summary was empty or changed a course name, using the template")
        except Exception as error:  # the page must keep working
            logging.warning("AI summary failed, using the template: %s", error)
    return template, OFFLINE_MODE


def _template(facts):
    parts = []
    if facts.get("missing"):
        parts.append(f"Your choices still leave {facts['missing']} missing for the degree.")
    if facts.get("graduation"):
        parts.append(f"With your choices, the plan ends in {facts['graduation']}.")
    if facts.get("target"):
        verdict = "is reachable" if facts.get("reachable") else "is not reachable"
        parts.append(f"Your target, {facts['target']}, {verdict}.")
    if facts.get("bottlenecks"):
        parts.append(f"Watch these courses, their next run is far away: {facts['bottlenecks']}.")
    return " ".join(parts)


def _ask_claude(facts, language):
    import anthropic

    lines = "\n".join(f"- {key}: {value}" for key, value in facts.items() if value)
    prompt = (
        f"Write a summary of a student's study plan in {language}, in at most 3 short, "
        "friendly sentences. Use ONLY the facts below. Do not calculate anything, do not "
        "add numbers, dates or advice that are not in the facts. Keep course names as given.\n\n"
        + lines
    )
    client = anthropic.Anthropic(timeout=30.0, max_retries=0)
    response = client.messages.create(
        model=os.environ.get("ANTHROPIC_MODEL") or "claude-haiku-5-5",
        max_tokens=2000,  # the model may think first, which also uses these
        messages=[{"role": "user", "content": prompt}],
    )
    return next((block.text for block in response.content if block.type == "text"), "")
