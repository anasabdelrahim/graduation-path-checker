"""Answers to a few fixed questions about a finished plan.

Plain code writes every answer from numbers it has already computed. The model is
only allowed to translate the answers into the student's language, and a check
makes sure each translation keeps exactly the numbers and course names of the English
answer. If a translation fails the check, or there is no API key, the English answer is shown.
The questions are fixed on purpose: the student taps one, nobody types free text.
"""

import json
import logging
import os
import re

CODE_MODE = "English"
AI_MODE = "AI translation"
LANGUAGES = {"en": "English", "fi": "Finnish"}

QUESTIONS = [
    ("when", "When can I graduate?"),
    ("why", "What decides my date?"),
    ("faster", "Can I finish earlier?"),
    ("watch", "What should I ask my tutor?"),
]
# Written by hand, so the labels never depend on the model.
FINNISH_QUESTIONS = {
    "when": "Milloin voin valmistua?",
    "why": "Mikä ratkaisee valmistumispäiväni?",
    "faster": "Voinko valmistua aiemmin?",
    "watch": "Mitä minun kannattaa kysyä tuutoriltani?",
}


def build_answers(facts):
    """Return a list of (key, question, answer) written only from facts.

    facts holds values the plan page already computed: graduation (text or ""),
    missing (cr), target (text or ""), reachable (True/False/None), limit,
    planned_credits, floor_semesters, floor_end (text or ""), bottlenecks
    [(name, next run)], moved [names], faster [(limit, graduation text)],
    prereq_notes [(course, needs)] and unscheduled [names].
    """
    answers = {
        "when": _when(facts),
        "why": _why(facts),
        "faster": _faster(facts),
        "watch": _watch(facts),
    }
    return [(key, question, answers[key]) for key, question in QUESTIONS]


def _when(f):
    if not f["graduation"]:
        return "Nothing could be planned yet, so there is no date. Go back and choose your courses."
    if f["missing"]:
        text = (f"There is no graduation date yet: your choices still leave {f['missing']} cr "
                f"missing. Your last planned course ends in {f['graduation']}.")
    else:
        text = (f"With your choices and a limit of {f['limit']} cr per semester, "
                f"your plan ends in {f['graduation']}.")
    if f["target"]:
        verdict = "is reachable" if f["reachable"] else "is not reachable with this plan"
        text += f" Your target, {f['target']}, {verdict}."
    return text


def _why(f):
    parts = []
    if f["floor_end"]:
        semesters = "semester" if f["floor_semesters"] == 1 else "semesters"
        parts.append(f"Workload: {f['planned_credits']} cr at {f['limit']} cr per semester need at "
                     f"least {f['floor_semesters']} {semesters}, so {f['floor_end']} is the earliest "
                     "possible end.")
    if f["bottlenecks"]:
        waits = "; ".join(f"{name} (next run {when})" for name, when in f["bottlenecks"])
        count = len(f["bottlenecks"])
        runs = "runs" if count == 1 else "run"
        parts.append(f"Timing: {count} of your courses {runs} rarely: {waits}.")
    if f["moved"]:
        count = len(f["moved"])
        moved = "course moved later because its" if count == 1 else "courses moved later because their"
        parts.append(f"Full semesters: {count} {moved} earlier semester was already full "
                     "at your limit.")
    return " ".join(parts) or "Nothing special: every course you chose runs when you need it."


def _faster(f):
    if not f["faster"]:
        return ("Not by changing your credit limit: with 20 to 40 cr per semester the date stays the "
                "same or gets later. The date is decided by when your courses run.")
    options = "; ".join(f"with {limit} cr per semester, {when}" for limit, when in f["faster"])
    return (f"Yes, with more credits per semester: {options}. "
            "You decide whether that workload is realistic for you.")


def _watch(f):
    parts = []
    for name, when in f["bottlenecks"]:
        parts.append(f"Can {name} be taken earlier or replaced? Its next run is {when}.")
    for course, needs in f["prereq_notes"]:
        parts.append(f"Do I have the knowledge {course} expects from {needs}?")
    for name in f["unscheduled"]:
        parts.append(f"When can I take {name}? The plan could not place it.")
    return " ".join(parts) or "Nothing urgent: your plan has no rare courses or open questions."


def numbers_in(text):
    """The numbers (digits 0-9) in a text, sorted."""
    return sorted(re.findall(r"[0-9]+", text))


def course_names(facts):
    """Every course name the answers can mention. A translation must keep them."""
    names = [name for name, _ in facts["bottlenecks"]]
    names += facts["moved"]
    for course, needs in facts["prereq_notes"]:
        names += [course, needs]
    names += facts["unscheduled"]
    return names


def translate(answers, language="en", ask_model=None, keep_names=()):
    """Return (answers, mode), translated when the language is not English.

    Each translated answer must contain exactly the numbers of its English answer, and
    every course name (from keep_names) that the English answer has. If it does not,
    that answer stays in English.
    """
    if language not in LANGUAGES or language == "en":
        return answers, CODE_MODE
    # The only other language is Finnish.
    answers = [(key, FINNISH_QUESTIONS[key], text) for key, _, text in answers]
    if ask_model is None and os.environ.get("ANTHROPIC_API_KEY"):
        def ask_model(texts, language):
            return _ask_claude(texts, language, keep_names)
    if ask_model is None:
        return answers, CODE_MODE
    try:
        texts = ask_model([answer for _, _, answer in answers], LANGUAGES[language])
    except Exception as error:  # the page must keep working
        logging.warning("AI translation failed, showing English: %s", error)
        return answers, CODE_MODE
    if len(texts) != len(answers):
        return answers, CODE_MODE
    checked = []
    for (key, question, english), translated in zip(answers, texts):
        same_numbers = numbers_in(translated) == numbers_in(english)
        same_names = all(name in translated for name in keep_names if name in english)
        ok = same_numbers and same_names and translated.strip()
        checked.append((key, question, translated if ok else english))
    return checked, AI_MODE


TRANSLATION_SCHEMA = {
    "type": "object",
    "properties": {"answers": {"type": "array", "items": {"type": "string"}}},
    "required": ["answers"],
    "additionalProperties": False,
}


def _ask_claude(texts, language, keep_names=()):
    import anthropic

    prompt = (
        f"Translate each answer below into {language}, in plain, friendly words. Keep every "
        "number exactly as written, with Western digits (0-9): never write the number 1 as a word. "
        f"Course names, copy them exactly and never translate them: {'; '.join(keep_names)}. "
        "Do not add, remove or change any fact, number, date or advice. Return the answers "
        "in the same order.\n\n" + json.dumps(texts, ensure_ascii=False)
    )
    client = anthropic.Anthropic(timeout=20.0, max_retries=1)
    response = client.messages.create(
        model=os.environ.get("ANTHROPIC_MODEL") or "claude-haiku-5-5",
        max_tokens=3000,
        output_config={"format": {"type": "json_schema", "schema": TRANSLATION_SCHEMA}},
        messages=[{"role": "user", "content": prompt}],
    )
    text = next(block.text for block in response.content if block.type == "text")
    return json.loads(text)["answers"]
