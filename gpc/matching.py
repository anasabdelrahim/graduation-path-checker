"""Match pasted course names to course codes of one curriculum.

The language model only matches names. It never sees grades, dates or credits.
"""

import json
import logging
import os
import re
from dataclasses import dataclass

from rapidfuzz import fuzz, process, utils

AI_MODE = "AI (Claude)"
OFFLINE_MODE = "offline (fuzzy matching)"
DEFAULT_MODEL = "claude-haiku-5-5"

# Words from a transcript that are units or grades, not part of a course name.
NOT_NAME_WORDS = {"op", "cr", "ects", "hyv", "hyväksytty", "pass", "passed"}

# The shape of the answer we ask the model for.
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "matches": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "line": {"type": "integer"},
                    "code": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                    "confident": {"type": "boolean"},
                },
                "required": ["line", "code", "confident"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["matches"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Match:
    line: str  # the line as the student pasted it
    code: str | None
    status: str  # "matched", "uncertain" or "no match"


def match_courses(pasted_text, courses, ask_model=None):
    """Return (one Match per non-empty line, the mode that was used).

    ask_model(cleaned_lines, course_list) returns the model's JSON text.
    Without it, the real API is used if ANTHROPIC_API_KEY is set.
    """
    lines = [line.strip() for line in pasted_text.splitlines() if line.strip()]
    names = {course.name.lower() for course in courses.values()}

    results = [None] * len(lines)
    waiting = {}  # position in results -> cleaned line
    for position, line in enumerate(lines):
        code = _find_code(line, courses)
        if code:
            results[position] = Match(line, code, "matched")
            continue
        cleaned = _clean(line, names)
        if cleaned:
            waiting[position] = cleaned
        else:
            results[position] = Match(line, None, "no match")

    if ask_model is None and os.environ.get("ANTHROPIC_API_KEY"):
        ask_model = _ask_claude

    answers = None
    mode = OFFLINE_MODE
    if ask_model and waiting:
        try:
            answers = _match_with_model(list(waiting.values()), courses, ask_model)
            mode = AI_MODE
        except Exception as error:  # any failure: the app must keep working
            logging.warning("AI matching failed, using offline mode: %s", error)
    if answers is None:
        answers = [_match_offline(cleaned, courses) for cleaned in waiting.values()]

    for (position, cleaned), (code, status) in zip(waiting.items(), answers):
        # "Electronics" could be Electronics 1 or 2: never decide that ourselves.
        if status == "matched" and _number_missing(cleaned, courses[code].name):
            status = "uncertain"
        results[position] = Match(lines[position], code, status)

    return results, mode


def _find_code(line, courses):
    """Return the first course code of this curriculum in the line, or None."""
    for word in re.findall(r"\w+", line):
        if word.upper() in courses:
            return word.upper()
    return None


def _clean(line, names):
    """Keep only the words of a line.

    A number is kept only if it completes a course name, as in "Electronics 2".
    """
    kept = []
    for word in re.split(r"[\s;,|()]+", line):
        word = word.strip(".:-*")
        if any(char.isdigit() for char in word):
            if " ".join(kept + [word]).lower() in names:
                kept.append(word)
        elif len(word) > 1 and word.lower() not in NOT_NAME_WORDS:
            kept.append(word)
    return " ".join(kept)


def _number_missing(cleaned, name):
    """True if the course name ends in a number that the line does not have."""
    last = name.split()[-1]
    return last.isdigit() and last not in cleaned.split()


def _match_offline(cleaned, courses):
    """Return (code or None, status) for the most similar course name."""
    names = {code: course.name for code, course in courses.items()}
    _, score, code = process.extractOne(
        cleaned, names, scorer=fuzz.ratio, processor=utils.default_process
    )
    if score >= 90:
        return code, "matched"
    if score >= 70:
        return code, "uncertain"
    return None, "no match"


def _match_with_model(lines, courses, ask_model):
    """Return a list of (code or None, status), in the order of lines."""
    course_list = [f"{code}: {course.name}" for code, course in courses.items()]
    matches = json.loads(ask_model(lines, course_list))["matches"]
    by_line = {match["line"]: match for match in matches}

    answers = []
    for number in range(len(lines)):
        match = by_line[number]  # a missing line raises KeyError
        if match["code"] not in courses:
            answers.append((None, "no match"))
        elif match["confident"] is True:
            answers.append((match["code"], "matched"))
        else:
            answers.append((match["code"], "uncertain"))
    return answers


def _ask_claude(lines, course_list):
    """Send the cleaned lines and the course list to Claude. Return JSON text."""
    import anthropic  # imported here so offline mode works without the package

    numbered = "\n".join(f"{number}. {line}" for number, line in enumerate(lines))
    prompt = (
        "Match each numbered line to a course in the list. The lines may be in "
        "Finnish or another language. For each line give its number, the course "
        "code (or null if no course fits), and confident = true only if you are "
        "sure.\n\n"
        "Courses:\n" + "\n".join(course_list) + "\n\nLines:\n" + numbered
    )
    client = anthropic.Anthropic(timeout=30.0, max_retries=1)
    response = client.messages.create(
        model=os.environ.get("ANTHROPIC_MODEL") or DEFAULT_MODEL,
        max_tokens=16000,
        output_config={"format": {"type": "json_schema", "schema": ANSWER_SCHEMA}},
        messages=[{"role": "user", "content": prompt}],
    )
    return next(block.text for block in response.content if block.type == "text")
