# Graduation Path Checker

A small Flask app that shows a Metropolia student who has fallen behind **when the courses they still need are offered, and when they can graduate**.

## The problem

Some Metropolia courses run only in certain periods, and not every year. The curriculum page shows the timing for one cohort, so a student who falls behind can't easily see when a course comes back, and often finds out too late.

I lived this. After a study break, two courses I need, Sensor Technology and Embedded Programming, are not offered in autumn 2027. Their next offering is autumn 2028, and my graduation moved with them.

## What the app does

1. **Your courses.** Pick your curriculum (cohort) and paste the courses you have completed, in any format or language, for example straight from your transcript.
2. **Check matches.** The app matches each pasted line to a course code. Uncertain matches are not counted until you confirm them.
3. **Choose.** For every curriculum group (study module) you see what it still needs, when each remaining course is next offered, and which ones are **bottlenecks** (next offering a year or more away, or not in the published data). Courses in "take all" groups are ticked for you; everything else is **your choice**.
4. **Plan.** A semester-by-semester plan within your credit limit, the earliest graduation period, whether your target is reachable, and, if not, the reason for every late course.

**The app informs, the student decides.** It never chooses electives for you.

![Start](docs/screenshots/1-start.png)
![Check matches](docs/screenshots/2-match.png)
![Choose](docs/screenshots/3-choose.png)
![Plan](docs/screenshots/4-plan.png)

## AI vs plain code

| Task | Done by |
|---|---|
| Match pasted course names (English, Finnish, any format) to course codes | **AI** (Claude, small model), with an offline fallback (fuzzy matching with rapidfuzz) |
| Everything with numbers: credits per group, what is still needed, offering calendar, bottlenecks, the plan, graduation period, target check | **Plain Python**, covered by tests |

- Before anything is sent to the model, numbers, dates and grades are removed from each line. The model sees only course names and this curriculum's course list. A line that already contains a course code is matched without the model.
- The model's answer is checked: a code that is not in the curriculum is rejected. If the model is unsure, the line becomes "please confirm".
- If there is no API key, no network or a bad answer, the app falls back to offline matching. **The page always says which mode was used.**
- Every number on the page says where it came from: study guide data, your confirmation, or your own input (such as the credit limit).
- Nothing you paste is stored. There is no database; each page passes what the next page needs in hidden form fields.

Why AI at all? The Finnish name *Anturiteknologia* and *Sensor Technologies* share almost no letters (fuzzy score about 57/100), but mean the same course. Letter matching can't see that; a language model can.

## Data

Six curricula from the Metropolia study guide (opinto-opas.metropolia.fi), collected 27–30 Nov 2026:

- Electronics (English): TXD24S1, TXD25S1, TXD26S1 (240 cr)
- Nursing (Finnish): SXO24S1, SXO25S1, SXO26S1 (210 cr)

Nursing is included on purpose: many course names are Finnish, which shows the matching works across languages.

For each curriculum there are two CSV files: the courses with their timing and group, and the group rules (for example "Advanced studies: select 55 cr", "Radio technology: 10–25 cr"). See [data/README.md](data/README.md).

**The offering calendar** of a course is the union of its planned periods across all cohorts of the same programme. Example: Sensor Technologies is planned in 2/2026 (TXD24S1), 1/2028 (TXD25S1) and 1/2029 (TXD26S1), so there is no offering in autumn 2027.

Adding a programme = adding two CSV files. The code does not change.

## Assumptions

- Course timing is known only from the cohorts in the data. A course with no later offering may still be offered to a later cohort, so the app says "no offering in the published data", never "not offered again".
- Prerequisites are not in the data, so the planner does not check them.
- Group nesting is inferred from the study guide page: in every curriculum the minimums of the top-level groups add up exactly to 240 or 210 cr.
- Groups with no listed courses (free-choice, profiling, elective module) accept free-choice credits that the student enters. They have no fixed timing and fill the earliest room in the plan.
- The credit limit is per semester (autumn = periods 1–2, spring = periods 3–4). A course is counted in the semester where its offering starts. If you start mid-semester, that semester still gets the full limit.
- Period starts used for the default start period: 1 = late August, 2 = late October, 3 = early January, 4 = mid March.
- The planner places the scarcest courses first (fewest offerings left), then by earliest offering. It is simple and explainable, not a guaranteed optimum: with a tight limit another order could sometimes finish earlier.
- This is a planning aid. A student should confirm the plan with their tutor.

## How to run

Python 3.13+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q          # all tests, no network needed
flask --app app run          # then open http://127.0.0.1:5000
```

Optional settings in a `.env` file (never committed):

```
ANTHROPIC_API_KEY=...        # enables AI matching; without it the app uses offline matching
ANTHROPIC_MODEL=claude-haiku-5-5
APP_PASSWORD=...             # if set, the app asks for user "metropolia" and this password
```

## Project layout

```
app.py              Flask routes (4 pages)
gpc/periods.py      study periods (P/YYYY) and academic-year ordering
gpc/curriculum.py   loading the CSV data
gpc/calendar.py     offering calendar across cohorts, next offering
gpc/status.py       credits done and still needed per group (nested caps)
gpc/choices.py      checking the student's choices against the group rules
gpc/planner.py      semester-by-semester plan with a credit limit
gpc/matching.py     matching pasted names to codes (Claude API + offline fallback)
gpc/advice.py       start periods, bottlenecks, reasons a target is missed
templates/          HTML pages
tests/              pytest
data/               curriculum CSV files
```

## How it was built

I built this with an AI coding agent (Claude Code), one small function at a time: tests first, then the code, then I read and questioned every function before committing. The design decisions are mine: student-decides instead of auto-picking electives, AI only for language, every number with its source.

## Next steps

- Update the course data automatically from the study guide (the site checks for a real browser, so this needs an official API or a scheduled export).
- More programmes (only two CSV files each).
- Prerequisites, once they are available as data.
- A hosted demo behind the shared password.
