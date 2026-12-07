# Graduation Path Checker

Small Flask app for the Metropolia "Student Coders for AI projects" application (submitted 7.12.2026).
It helps a student who has fallen behind see when the courses they still need are offered, and when they can graduate.

## Working with Anas
- Anas is an Electronics student, not a professional programmer. He must understand every line, because the interview will ask about the code.
- Explain to him in Egyptian Arabic, in simple words. Code, comments, README and commit messages in English.
- One small piece at a time: write one function (plus its tests), explain it, run the tests, then wait for his OK before the next piece.
- Never guess about his machine or setup: ask him to check and report.
- Keep the code small and readable. No extra features, no clever abstractions.

## The student decides, the app informs
The app never chooses courses for the student. It shows the facts (what each group still needs, when each course is next offered, which choices push graduation later) and the student makes the choice. Code then checks the choice and builds the plan.

## AI vs code
- The language model only matches pasted course names (any language/format) to course codes. Uncertain match: ask the student to confirm. The model never does arithmetic and never sees more than the course names. No transcript is stored.
- On the plan page the model may also write a short summary and translate the code-written answers to the fixed questions. It gets only facts that code computed; a translation whose numbers differ from the English answer is rejected.
- Plain Python does all the numbers.
- Every number shown carries its source: study guide data, the student's confirmation, or an assumption (e.g. max credits per semester).

## Data (`data/`, see `data/README.md`)
- `<curriculum>.csv`: `code;name;credits;periods;group` (semicolon-separated).
- `<curriculum>_groups.csv`: `group_id;parent;name;min_credits;max_credits`. Empty parent = top-level group. Empty max = not stated.
- Curricula: Electronics TXD24S1, TXD25S1, TXD26S1 (240 cr); Nursing SXO24S1, SXO25S1, SXO26S1 (210 cr).
- Period notation `P/YYYY`: periods 1–2 are autumn of YYYY, periods 3–4 are spring of YYYY. Academic year order: 1/2026, 2/2026, 3/2027, 4/2027. Sort by (academic year start, period), where academic year start = YYYY for periods 1–2 and YYYY-1 for periods 3–4.
- A course listed with two periods (e.g. `1/2025 2/2025`) runs across both.
- Empty periods = "timing not published".
- Offering calendar of a course = union of its periods across all cohorts of the same programme (TXD* = Electronics, SXO* = Nursing), merged by course code. Nursing SXO24S1 uses different codes from SXO25S1/SXO26S1; handle each curriculum on its own, only merge calendars by code.
- Groups with no listed courses (free-choice, profiling, elective module) have no fixed timing.

## Known assumptions (must appear in README)
- Prerequisites are not in the data, so the planner ignores them.
- Groups with no listed courses can be done in any semester and use that semester's credit capacity.
- Group nesting is inferred from the study guide (top-level minimums add up to 240 / 210).
- Offerings are known only from the cohorts in the data, so a course with no later offering may still be offered. The app must say "no offering in the published data" and never "not offered again".

## Planner scope (step 3)
1. Load a curriculum (courses + groups); parse periods.
2. Offering calendar per course across cohorts.
3. Group status: credits done, credits still needed (min − done), over max.
4. Check the student's choices against group rules.
5. Build a period-by-period plan from a start period, respecting max credits per semester.
6. Earliest graduation period; bottleneck courses (long gaps between offerings); is the target feasible, and if not, why.

## Stack and layout
- Python 3.14, Flask, pytest, rapidfuzz (offline fallback). LLM: Claude API (Haiku by default, model name from ANTHROPIC_MODEL), key ANTHROPIC_API_KEY in `.env` (never committed). Without a key or network the app uses the offline fallback and says so on the page.
- Package `gpc/` for logic, `tests/` for pytest, `app.py` + `templates/` for Flask. `gpc/advice.py` holds the explanations shown next to the plan.
- Run tests: `python -m pytest -q`
