"""Graduation Path Checker: a small Flask app.

Four pages, no database and no login. Nothing the student pastes is stored:
each page sends what the next page needs in hidden form fields.

1. /          pick a curriculum, paste completed courses, set limits
2. /match     check how the pasted lines were matched to course codes
3. /choose    see what each curriculum group still needs and choose courses
4. /plan      the semester-by-semester plan and the earliest graduation
"""

import os
from datetime import date
from functools import wraps
from pathlib import Path

from flask import Flask, Response, abort, render_template, request

from gpc.advice import (
    capacity_floor,
    late_reasons,
    unscheduled_text,
    next_period_after,
    offering_text,
    upcoming_periods,
    wait_for,
)
from gpc.calendar import offering_calendar
from gpc.choices import accepted_free_credits, check_choices
from gpc.curriculum import list_curricula, load_curriculum, programme_of
from gpc.matching import match_courses
from gpc.periods import Period
from gpc.planner import build_plan
from gpc.status import effective_needed, group_status, remaining_credits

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
    return {key: form.get(key, "") for key in ("curriculum", "start", "limit", "target")}


def period_text(period):
    return f"{period.number}/{period.year} ({period.semester_label()})"


# --- pages ---

@app.get("/")
@password_required
def start_page():
    first = next_period_after(date.today())
    periods = upcoming_periods(first, 12)
    curricula = [(cid, programme_of(cid)) for cid in list_curricula(DATA)]
    return render_template(
        "start.html",
        curricula=curricula,
        periods=[(f"{p.number}/{p.year}", period_text(p)) for p in periods],
        first=f"{first.number}/{first.year}",
    )


@app.post("/match")
@password_required
def match_page():
    curriculum_id, courses, _ = read_curriculum(request.form)
    read_settings(request.form)  # check them early
    matches, mode = match_courses(request.form.get("pasted", ""), courses)
    course_options = sorted(courses.values(), key=lambda c: c.name)
    return render_template(
        "match.html",
        matches=matches,
        mode=mode,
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
    calendar = offering_calendar(programme_of(curriculum_id), DATA)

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
                "next": offering_text(offering) if offering else
                        "no offering in the published data",
                "wait": wait,
                "bottleneck": bottleneck,
                "required": _take_all(group, own, groups),
            })
        rows.append({
            "group": group,
            "depth": _depth(group, groups),
            "status": statuses[group.group_id],
            "needed": effective_needed(group.group_id, groups, statuses),
            "open_courses": open_courses,
            "free_allowed": not own,
        })

    return render_template(
        "choose.html",
        rows=rows,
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

    calendar = offering_calendar(programme_of(curriculum_id), DATA)
    plan = build_plan(courses, calendar, chosen, sum(accepted.values()), start, limit)

    planned_credits = sum(courses[c].credits for c in chosen) + sum(accepted.values())
    floor_semesters, floor_end = capacity_floor(planned_credits, limit, start)

    reachable = None
    reasons = []
    if target and plan.graduation:
        reachable = plan.graduation.sort_key() <= target.sort_key() and missing == 0
        reasons = late_reasons(plan, calendar, start, target, courses, limit)

    return render_template(
        "plan.html",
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
        floor_semesters=floor_semesters,
        floor_end=period_text(floor_end) if floor_end else None,
        unscheduled=[(item.code, unscheduled_text(item, courses, limit))
                     for item in plan.unscheduled],
        data_date=DATA_DATE,
    )


# --- small helpers for the group tree ---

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
