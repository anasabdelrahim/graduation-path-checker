# Graduation Path Checker

A small Flask app that shows a Metropolia student who has fallen behind **when the courses they still need are offered, and when they can graduate**.

**Live demo:** https://graduation-path-checker.onrender.com (login details are in my application; the free server can take about a minute to wake up).

## The problem

Some Metropolia courses run only in certain periods, and not every year. The curriculum page shows the timing for one cohort, so a student who falls behind can't easily see when a course comes back, and often finds out too late.

I lived this. After a study break, two courses I need, Sensor Technology and Embedded Programming, are not offered in autumn 2027. Their next offering is autumn 2028, and my graduation moved with them.

## What the app does

1. **Your curriculum, course by course.** Pick your curriculum (cohort) and see every course grouped by module (modules open one at a time, with a done counter), with its credits, a dot for each of the next six semesters in which it runs, and a link to its page in the study guide. A short 3-step guide sits on top, and a **search box** finds a course by name or code so you can tick it with one tap. Tick the courses you have finished.
2. **Or paste your transcript.** As a shortcut, paste your completed courses in any format or language. The AI ticks the matching courses; uncertain matches are not counted until you confirm them.
3. **Choose.** For every module you see what it still needs and when each open course runs. Courses in "take all" modules are ticked for you; everything else is **your choice**.
4. **Plan.** An animated **road to graduation** (one circle per semester, filled up to your credit limit, red where a rarely-run course sits), a semester-by-semester plan within your credit limit, the earliest graduation period, whether your target is reachable, and what decides the date: workload, courses with a long wait, and semesters that were already full. A **what-if** row shows the graduation date at 20, 25, 30, 35 and 40 cr per semester. The page opens with **"Ask about your plan"**: four fixed questions (When can I graduate? What decides my date? Can I finish earlier? What should I ask my tutor?) that plain code answers from the computed numbers. In Finnish the AI translates the answers, and code checks that every translation keeps exactly the same numbers and course names; otherwise the English answer is shown. The details (workload, long waits, full semesters, prerequisites) are folded below.

Every page works on a phone: the steps shrink to numbers and a bar at the bottom keeps the running total and the next button in reach.

**The app informs, the student decides.** It never chooses electives for you.

![Your curriculum](docs/screenshots/1-courses.png)
![Check the transcript matches](docs/screenshots/2-check.png)
![Choose](docs/screenshots/3-choose.png)
![Plan](docs/screenshots/4-plan.png)

<img src="docs/screenshots/5-phone.png" alt="On a phone" width="300">

## AI vs plain code

| Task | Done by |
|---|---|
| Match pasted course names (English, Finnish, any format) to course codes | **AI** (Claude, small model), with an offline fallback (fuzzy matching with rapidfuzz) |
| Turn the finished plan's facts into a 3-sentence summary in English or Finnish | **AI**, with a fixed template as fallback. It gets only facts already computed by code and is told not to calculate; code rejects a summary that changes a course name |
| Answer the four fixed questions about the plan | **Plain Python** writes each answer. The **AI** only translates (into Finnish); code rejects any translation whose numbers or course names differ from the English answer. No free-text questions, so nothing the student types reaches the model here |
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

Every course also links to its own page in the study guide (`data/links.csv`, collected from the curriculum pages), `data/prerequisites.csv` holds the prerequisites read from those pages, and `data/flexible.csv` lists the courses that are open in any semester (work placements).

For each curriculum there are two CSV files: the courses with their timing and group, and the group rules (for example "Advanced studies: select 55 cr", "Radio technology: 10–25 cr"). See [data/README.md](data/README.md).

**The offering calendar** of a course is the union of its planned periods across all cohorts of the same programme. Example: Sensor Technologies is planned in 2/2026 (TXD24S1), 1/2028 (TXD25S1) and 1/2029 (TXD26S1), so there is no offering in autumn 2027.

Adding a programme = adding two CSV files. The code does not change.

**Updating the data (admin).** All course data lives in plain CSV files in `data/`. When the study guide publishes new timing, or a course is replaced, the admin edits or replaces the files and redeploys: a replaced course is a new row with the new code, an expected run becomes a published one as soon as its row is added. No code changes and no database.

## Assumptions

- Course timing comes from the cohorts in the data. The study guide only publishes timing for cohorts that already exist, so first-year courses had no run after autumn 2026. **Yearly repeat:** every course in a curriculum must stay available, or students could not graduate, so after its last published run each course is expected to run again once a year in the same periods. These runs are always shown as **expected** (a dashed mark, "· expected", "(expected run)"), never as published data. Published data always wins: where the study guide shows a gap (Embedded Programming moved from spring 2026 to autumn 2028 between cohorts), the app shows the gap, and the plan explains it under "What decides the date".
- **Prerequisites** come from the "Esitietovaatimukset" (prerequisites) text on each course page of the study guide. Where that text names another course of the programme, it becomes a link in `data/prerequisites.csv`, stored with the original sentence so anyone can check it (15 links, all Electronics plus the thesis parts). The text says "or equivalent knowledge", so the planner **orders** courses by them (a course may not start before the period in which its prerequisite ends) but never blocks a student who skips one: it shows a warning instead. Nursing pages describe prerequisites as skills ("knowledge of anatomy…"), not as course names, so they are not turned into links.
- **Work placements open in any semester.** The study guide runs Work Placement 2 as one long implementation per cohort (for example TX00BQ41-3126 for TXD25S1: 01.01.2026–31.07.2030), so a student can do it whenever Work Placement 1 is done. Courses like this are listed in `data/flexible.csv` with the study guide text; the planner may place them in any semester, after their prerequisite.
- **The thesis comes last.** Thesis courses (name contains "thesis" or "opinnäytetyö") are placed after all other courses and may not start before the last semester that has other courses. I added this after testing the app and seeing a thesis planned in the middle of the studies.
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
app.py              Flask routes (4 pages: courses, check, choose, plan)
gpc/periods.py      study periods (P/YYYY) and academic-year ordering
gpc/curriculum.py   loading the CSV data
gpc/calendar.py     offering calendar across cohorts, next offering
gpc/status.py       credits done and still needed per group (nested caps)
gpc/choices.py      checking the student's choices against the group rules
gpc/planner.py      semester-by-semester plan with a credit limit
gpc/matching.py     matching pasted names to codes (Claude API + offline fallback)
gpc/advice.py       start periods, bottlenecks, semester dots, reasons a target is missed
gpc/summary.py      AI summary of the plan from computed facts (template fallback)
templates/          HTML pages
tests/              pytest
data/               curriculum CSV files
```

## How it was built

I built this with an AI coding agent (Claude Code), one small function at a time: tests first, then the code, then I read and questioned every function before committing. The design decisions are mine: student-decides instead of auto-picking electives, AI only for language, every number with its source.

## Next steps

- **More prerequisites.** Nursing course pages describe prior knowledge as skills, not course names. Mapping those to courses (with the AI, checked by a person) would make the planner stricter for Nursing too.
- Update the course data automatically from the study guide (the site checks for a real browser, so this needs an official API or a scheduled export).
- More programmes (only two CSV files each).
