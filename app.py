"""Graduation Path Checker: a small Flask app.

Four pages, no database and no login. Nothing the student pastes is stored:
each page sends what the next page needs in hidden form fields.

1. /          pick a curriculum, paste completed courses, set limits
2. /match     check how the pasted lines were matched to course codes
3. /choose    see what each curriculum group still needs and choose courses
4. /plan      the semester-by-semester plan and the earliest graduation
"""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from functools import wraps
from pathlib import Path

from flask import Flask, Response, abort, render_template, request

from gpc.advice import (
    capacity_floor,
    final_courses,
    late_reasons,
    semester_slots,
    unscheduled_text,
    next_period_after,
    offering_text,
    upcoming_periods,
    wait_for,
)
from gpc.calendar import offering_calendar, open_every_semester, project_yearly
from gpc.choices import accepted_free_credits, check_choices
from gpc.curriculum import (
    list_curricula, load_curriculum, load_flexible, load_links, load_prerequisites,
    programme_of,
)
from gpc.matching import match_courses
from gpc.periods import Period
from gpc.planner import build_plan
from gpc.status import effective_needed, group_status, remaining_credits
from gpc.answers import build_answers, course_names, translate
from gpc.summary import summarize

BASE = Path(__file__).parent
DATA = BASE / "data"
DATA_DATE = "study guide data collected 27-30 Nov 2026"


def load_env_file(path):
    """Read KEY=VALUE lines from a .env file into the environment (if not set)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"'))


load_env_file(BASE / ".env")
MAX_PASTE_LINES = 150  # lines of a pasted transcript that are matched
app = Flask(__name__)


# --- optional shared password (for a public demo, protects the API credits) ---

def password_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        password = os.environ.get("APP_PASSWORD")
        if password:
            auth = request.authorization
            user = os.environ.get("APP_USER", "metropolia")
            if not auth or auth.username != user or auth.password != password:
                return Response(
                    "Login required", 401,
                    {"WWW-Authenticate": 'Basic realm="Graduation Path Checker"'},
                )
        return view(*args, **kwargs)
    return wrapper


# --- reading the form ---

def read_curriculum(form):
    curriculum_id = form.get("curriculum", "")
    if curriculum_id not in list_curricula(DATA):  # never open other files
        abort(400, "unknown curriculum")
    courses, groups = load_curriculum(curriculum_id, DATA)
    return curriculum_id, courses, groups


def read_settings(form):
    """Start period, credit limit and optional target, as the student gave them."""
    try:
        start = Period.parse(form["start"])
        limit = int(form["limit"])
        target = Period.parse(form["target"]) if form.get("target") else None
    except (KeyError, ValueError):
        abort(400, "bad start period, credit limit or target")
    if not 1 <= limit <= 60:
        abort(400, "credit limit must be between 1 and 60")
    return start, limit, target


def settings_fields(form):
    """The hidden fields every page passes on."""
    return {key: form.get(key, "") for key in ("curriculum", "start", "limit", "target", "lang")}


def period_text(period):
    return f"{period.number}/{period.year} ({period.semester_label()})"


# --- small text helpers for the templates ---

@app.template_filter("credits")
def credits_text(group):
    """How many credits a module asks for, in plain words: "10 cr", "5–20 cr",
    "up to 15 cr", "at least 10 cr" or "optional" (no minimum and no maximum)."""
    low, high = group.min_credits, group.max_credits
    if high == low:
        return f"{low} cr"
    if high is None:
        return f"at least {low} cr" if low else "optional"
    if low == 0:
        return f"up to {high} cr"
    return f"{low}–{high} cr"


# --- pages ---

@app.get("/health")
def health():
    """A tiny page for an uptime monitor to call every few minutes.

    Render's free plan sleeps after 15 minutes without visitors; a monitor that
    calls this page keeps it awake. No password, no data, no AI: it costs nothing.
    """
    return "ok"


@app.get("/")
@password_required
def start_page():
    first = next_period_after(date.today())
    periods = upcoming_periods(first, 12)
    curricula = sorted(
        ((cid, programme_of(cid)) for cid in list_curricula(DATA)),
        key=lambda item: (item[1] != "Electronics", item[0]),
    )
    curriculum_id = request.args.get("curriculum") or curricula[0][0]
    if curriculum_id not in dict(curricula):
        abort(400, "unknown curriculum")
    try:
        start = Period.parse(request.args.get("start") or f"{first.number}/{first.year}")
    except ValueError:
        abort(400, "bad start period")
    courses, groups = load_curriculum(curriculum_id, DATA)
    published, calendar, expected = course_calendar(curriculum_id, start)
    statuses, _ = group_status(courses, groups, [])
    rows = group_rows(courses, groups, statuses, calendar, start, (),
                      load_links(curriculum_id, DATA), expected)
    return render_template(
        "start.html",
        step=1,
        curricula=curricula,
        curriculum_id=curriculum_id,
        programme=dict(curricula)[curriculum_id],
        periods=[(f"{p.number}/{p.year}", period_text(p)) for p in periods],
        start_value=f"{start.number}/{start.year}",
        rows=rows,
        slot_labels=[label for label, _ in semester_slots([], start)],
        total=sum(g.min_credits for g in groups.values() if g.parent is None),
    )


@app.post("/match")
@password_required
def match_page():
    curriculum_id, courses, _ = read_curriculum(request.form)
    read_settings(request.form)  # check them early
    ticked = sorted({code for code in request.form.getlist("done") if code in courses})
    # A transcript has at most a few dozen courses; a cap keeps the page and the
    # API call small even if someone pastes a whole book.
    lines = [line for line in request.form.get("pasted", "").splitlines() if line.strip()]
    cut = len(lines) > MAX_PASTE_LINES
    matches, mode = match_courses("\n".join(lines[:MAX_PASTE_LINES]), courses)
    course_options = sorted(courses.values(), key=lambda c: c.name)
    return render_template(
        "match.html",
        step=2,
        matches=matches,
        mode=mode,
        cut=MAX_PASTE_LINES if cut else 0,
        ticked=[courses[code] for code in ticked],
        courses=course_options,
        hidden=settings_fields(request.form),
        curriculum_id=curriculum_id,
    )


@app.post("/choose")
@password_required
def choose_page():
    curriculum_id, courses, groups = read_curriculum(request.form)
    start, _, _ = read_settings(request.form)
    done = sorted({code for code in request.form.getlist("done") if code in courses})
    statuses, _ = group_status(courses, groups, done)
    published, calendar, expected = course_calendar(curriculum_id, start)

    rows = group_rows(courses, groups, statuses, calendar, start, done,
                      load_links(curriculum_id, DATA), expected)

    slot_labels = [label for label, _ in semester_slots([], start)]
    return render_template(
        "choose.html",
        step=3,
        rows=rows,
        slot_labels=slot_labels,
        done_credits=sum(courses[c].credits for c in done),
        done=done,
        remaining=remaining_credits(groups, statuses),
        hidden=settings_fields(request.form),
        curriculum_id=curriculum_id,
        start=period_text(start),
    )


@app.post("/plan")
@password_required
def plan_page():
    curriculum_id, courses, groups = read_curriculum(request.form)
    start, limit, target = read_settings(request.form)
    done = {code for code in request.form.getlist("done") if code in courses}
    chosen = {code for code in request.form.getlist("chosen")
              if code in courses and code not in done}
    free = {}
    for key, value in request.form.items():
        if key.startswith("free_") and value.strip():
            try:
                credits = int(value)
            except ValueError:
                abort(400, "free-choice credits must be a whole number")
            if credits > 0:
                free[key.removeprefix("free_")] = credits

    problems = check_choices(courses, groups, done, chosen, free)
    accepted = accepted_free_credits(courses, groups, free)
    statuses, _ = group_status(courses, groups, done | chosen, accepted)
    missing = remaining_credits(groups, statuses)

    published, calendar, expected = course_calendar(curriculum_id, start)
    finals = final_courses(courses)
    prereq_rows = load_prerequisites(DATA)
    prereqs = {code: [r for r, _ in rows] for code, rows in prereq_rows.items()}
    plan = build_plan(courses, calendar, chosen, sum(accepted.values()), start, limit, finals,
                      prereqs)
    # Prerequisites the student has neither done nor chosen: warn, never block.
    prereq_notes = [
        (courses[code].name, courses[req].name, text)
        for code in sorted(chosen)
        for req, text in prereq_rows.get(code, [])
        if req in courses and req not in done and req not in chosen
    ]

    planned_credits = sum(courses[c].credits for c in chosen) + sum(accepted.values())
    floor_semesters, floor_end = capacity_floor(planned_credits, limit, start)

    # Facts for the "why" cards and the tutor questions.
    bottlenecks = []
    for code in sorted(chosen):
        offering, wait, is_bottleneck = wait_for(calendar[code], start)
        if is_bottleneck and offering and code not in finals:  # the thesis is last anyway
            bottlenecks.append((courses[code].name, offering_text(offering) +
                                (" · expected" if (code, offering) in expected else "")))
    no_offering = [courses[u.code].name for u in plan.unscheduled
                   if unscheduled_text(u, courses, limit).startswith("no offering")]
    bottleneck_names = {name for name, _ in bottlenecks}

    reachable = None
    reasons = []
    if target and plan.graduation:
        reachable = plan.graduation.sort_key() <= target.sort_key() and missing == 0
        reasons = late_reasons(plan, calendar, start, target, courses, limit)
    moved = [courses[code].name for code, reason in reasons
             if code in courses and "was full" in reason]

    # What if the student could take more, or fewer, credits per semester?
    what_if = []
    for other in (20, 25, 30, 35, 40):
        other_plan = build_plan(courses, calendar, chosen, sum(accepted.values()), start, other,
                                finals, prereqs)
        what_if.append({
            "limit": other,
            "graduation": period_text(other_plan.graduation) if other_plan.graduation else "–",
            "unscheduled": len(other_plan.unscheduled),
            "current": other == limit,
            "earlier": bool(plan.graduation and other_plan.graduation and not other_plan.unscheduled
                            and len(other_plan.unscheduled) <= len(plan.unscheduled)
                            and other_plan.graduation.sort_key() < plan.graduation.sort_key()),
        })

    lang = request.form.get("lang", "en")
    facts = {
        "graduation": plan.graduation.semester_label() if plan.graduation else "",
        "target": target.semester_label() if target else "",
        "reachable": "yes" if reachable else "",
        "missing": f"{missing} cr" if missing else "",
        "bottlenecks": ", ".join(f"{n} ({w})" for n, w in bottlenecks),
        "moved because semesters were full": ", ".join(moved),
        "credit limit": f"{limit} cr per semester",
    }
    # Fixed questions, answered by plain code from the numbers above.
    answer_facts = {
        "graduation": period_text(plan.graduation) if plan.graduation else "",
        "missing": missing,
        "target": period_text(target) if target else "",
        "reachable": reachable,
        "limit": limit,
        "planned_credits": planned_credits,
        "floor_semesters": floor_semesters,
        "floor_end": period_text(floor_end) if floor_end else "",
        "bottlenecks": bottlenecks,
        "moved": moved,
        "faster": [(w["limit"], w["graduation"]) for w in what_if if w["earlier"]],
        "prereq_notes": [(name, req) for name, req, _ in prereq_notes],
        "unscheduled": [courses[u.code].name for u in plan.unscheduled],
    }

    # Both AI calls are slow, so start them together and then wait for both.
    with ThreadPoolExecutor(max_workers=2) as pool:
        summary_job = pool.submit(summarize, facts, lang,
                                  keep_names=[name for name, _ in bottlenecks])
        answers_job = pool.submit(translate, build_answers(answer_facts), lang,
                                  keep_names=course_names(answer_facts))
    summary, summary_mode = summary_job.result()
    answers, answers_mode = answers_job.result()

    timeline = []
    for s in plan.semesters:
        items = []
        for code in s.courses:
            course = courses[code]
            kind = "neck" if course.name in bottleneck_names else \
                   "big" if course.credits >= 15 else ""
            guess = not any(o[-1].semester_label() == s.label for o in published.get(code, []))
            items.append((course.name + (" (expected run)" if guess else ""), course.credits, kind))
        if s.free_credits:
            items.append(("Free-choice credits", s.free_credits, "free"))
        timeline.append({"label": s.label, "total": s.total_credits,
                         "neck": any(kind == "neck" for _, _, kind in items),
                         "pct": min(100, round(s.total_credits / limit * 100)),
                         "items": items})

    return render_template(
        "plan.html",
        step=4,
        curriculum_id=curriculum_id,
        courses=courses,
        plan=plan,
        problems=problems,
        missing=missing,
        done_credits=sum(courses[c].credits for c in done),
        start=period_text(start),
        limit=limit,
        target=period_text(target) if target else None,
        graduation=period_text(plan.graduation) if plan.graduation else None,
        reachable=reachable,
        reasons=reasons,
        planned_credits=planned_credits,
        bottlenecks=bottlenecks,
        no_offering=no_offering,
        moved=moved,
        timeline=timeline,
        grad_short=plan.graduation.semester_label().capitalize() if plan.graduation else None,
        what_if=what_if,
        prereq_notes=prereq_notes,
        summary=summary,
        summary_mode=summary_mode,
        answers=answers,
        answers_mode=answers_mode,
        lang=lang,
        floor_semesters=floor_semesters,
        floor_end=period_text(floor_end) if floor_end else None,
        unscheduled=[(item.code, unscheduled_text(item, courses, limit))
                     for item in plan.unscheduled],
        data_date=DATA_DATE,
    )


# --- small helpers for the group tree ---

def course_calendar(curriculum_id, start):
    """(published calendar, calendar with expected yearly repeats, expected set)."""
    published = offering_calendar(programme_of(curriculum_id), DATA)
    calendar, expected = project_yearly(published, start.year + 8)
    flexible = load_flexible(DATA)
    calendar, expected = open_every_semester(calendar, expected, flexible,
                                             start.year - 1, start.year + 8)
    published = {code: calendar[code] if code in flexible else runs
                 for code, runs in published.items()}
    return published, calendar, expected


def _last_run(offerings):
    """The latest semester the course ran in the published data, e.g. "autumn 2026"."""
    if not offerings:
        return None
    return max((o[0] for o in offerings), key=lambda p: p.sort_key()).semester_label()


def group_rows(courses, groups, statuses, calendar, start, done, links=None, expected=()):
    """One row per curriculum group, in study guide order, with its open courses."""
    prereqs = load_prerequisites(DATA)
    rows = []
    for group in _tree_order(groups):
        own = [c for c in courses.values() if c.group == group.group_id]
        open_courses = []
        for course in own:
            if course.code in done:
                continue
            offering, wait, bottleneck = wait_for(calendar[course.code], start)
            open_courses.append({
                "course": course,
                "next": (offering_text(offering) + (" · expected" if (course.code, offering) in expected else ""))
                        if offering else "no offering in the published data",
                "expected": bool(offering) and (course.code, offering) in expected,
                "wait": wait,
                "bottleneck": bottleneck,
                "required": _take_all(group, own, groups),
                "slots": semester_slots(calendar[course.code], start,
                                        expected={o for c, o in expected if c == course.code}),
                "last": _last_run(calendar[course.code]),
                "url": (links or {}).get(course.code),
                "after": [courses[r].name for r, _ in prereqs.get(course.code, [])
                          if r in courses],
            })
        # Show a group's courses while it, or any group it sits in, still needs credits.
        open_here = group.min_credits == 0
        ancestor = group
        while ancestor is not None:
            if effective_needed(ancestor.group_id, groups, statuses) > 0:
                open_here = True
            ancestor = groups[ancestor.parent] if ancestor.parent else None
        rows.append({
            "group": group,
            "show_courses": open_here,
            "depth": _depth(group, groups),
            "status": statuses[group.group_id],
            "needed": effective_needed(group.group_id, groups, statuses),
            "open_courses": open_courses,
            "free_allowed": not own,
        })
    return rows

def _tree_order(groups):
    """Groups in the order of the study guide, each parent before its children."""
    ordered = []

    def add(parent_id):
        for group in groups.values():
            if group.parent == parent_id:
                ordered.append(group)
                add(group.group_id)

    add(None)
    return ordered


def _depth(group, groups):
    depth = 0
    while group.parent is not None:
        group = groups[group.parent]
        depth += 1
    return depth


def _take_all(group, own_courses, groups):
    """True if the curriculum says: take every course in this group."""
    has_children = any(g.parent == group.group_id for g in groups.values())
    listed = sum(c.credits for c in own_courses)
    return not has_children and group.min_credits == listed and listed > 0


if __name__ == "__main__":
    app.run(debug=True)
