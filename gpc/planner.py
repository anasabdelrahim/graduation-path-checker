"""Build a semester-by-semester plan for the courses the student chose."""

from dataclasses import dataclass

from gpc.calendar import next_offering
from gpc.periods import Period

NO_OFFERING = "no offering in the published data"
OVER_LIMIT = "does not fit the credit limit"
AFTER_OTHERS = "no offering after your other courses"
AFTER_PREREQ = "no offering after its prerequisite"


@dataclass(frozen=True)
class Semester:
    label: str  # for example "autumn 2027"
    courses: tuple[str, ...]  # course codes
    free_credits: int
    total_credits: int


@dataclass(frozen=True)
class Unscheduled:
    code: str
    reason: str


@dataclass(frozen=True)
class Plan:
    semesters: list[Semester]  # only semesters with something in them, in order
    graduation: Period | None  # None if nothing could be planned
    unscheduled: list[Unscheduled]


def _semester_of(period):
    """(academic year start, 0 for autumn or 1 for spring). Sorts by time."""
    start_year, number = period.sort_key()
    return (start_year, 0 if number <= 2 else 1)


def _next_semester(semester):
    start_year, half = semester
    if half == 0:
        return (start_year, 1)
    return (start_year + 1, 0)


def _last_period_of(semester):
    """Period 2 of an autumn, period 4 of a spring."""
    start_year, half = semester
    if half == 0:
        return Period(2, start_year)
    return Period(4, start_year + 1)


def build_plan(courses, calendar, planned_codes, free_credits_total, start,
               max_credits_per_semester, final_codes=(), prerequisites=None):
    """Place the planned courses and free credits into semesters, from start.

    The credit limit is per semester. A course is charged to the semester
    in which its offering begins. Prerequisites are not checked, with one
    exception: final_codes (the thesis) are placed after everything else and
    may not start before the last semester that has other courses.

    prerequisites: optional dict code -> required codes. A planned course may
    not start before the period in which its planned prerequisite ends.
    """
    if max_credits_per_semester <= 0:
        raise ValueError("the credit limit must be more than 0")

    used = {}  # semester -> credits placed in it
    placed = {}  # semester -> course codes
    free = {}  # semester -> free-choice credits
    end_periods = []  # where each placed thing ends
    unscheduled = []

    # Scarce courses first: fewest offerings left from start, then the
    # earliest next offering, then the code. A course with only one offering
    # left must get its place before a course that has other chances.
    finals = set(planned_codes) & set(final_codes)
    queue = []
    for code in set(planned_codes) - finals:
        first = next_offering(calendar[code], start)
        if first is None:
            unscheduled.append(Unscheduled(code, NO_OFFERING))
        else:
            chances = sum(
                1 for offering in calendar[code]
                if offering[0].sort_key() >= start.sort_key()
            )
            queue.append((chances, first[0].sort_key(), code))

    needs = {code: set(reqs) for code, reqs in (prerequisites or {}).items()}
    ends = {}  # placed course -> last period of its offering
    waiting = [code for _, _, code in sorted(queue)]
    queued = set(waiting)
    while waiting:
        # Take the first course whose planned prerequisites are already placed.
        ready = [c for c in waiting
                 if not (needs.get(c, set()) & queued - set(ends) - {c})]
        code = ready[0] if ready else waiting[0]
        waiting.remove(code)
        queued.discard(code)

        not_before = max((ends[r].sort_key() for r in needs.get(code, ()) if r in ends),
                         default=start.sort_key())
        credits = courses[code].credits
        options = [o for o in calendar[code]
                   if o[0].sort_key() >= start.sort_key() and o[0].sort_key() >= not_before]
        if not options:
            unscheduled.append(Unscheduled(code, AFTER_PREREQ))
            continue
        for offering in options:
            semester = _semester_of(offering[0])
            if used.get(semester, 0) + credits <= max_credits_per_semester:
                used[semester] = used.get(semester, 0) + credits
                placed.setdefault(semester, []).append(code)
                end_periods.append(offering[-1])
                ends[code] = offering[-1]
                break
        else:  # the loop ended without finding room
            unscheduled.append(Unscheduled(code, OVER_LIMIT))

    # The thesis comes last: not before the last semester with other courses.
    earliest = max(placed, default=_semester_of(start))
    for code in sorted(finals):
        credits = courses[code].credits
        not_before = max((ends[r].sort_key() for r in needs.get(code, ()) if r in ends),
                         default=start.sort_key())
        later = [o for o in calendar[code]
                 if o[0].sort_key() >= start.sort_key() and _semester_of(o[0]) >= earliest
                 and o[0].sort_key() >= not_before]
        if not later:
            unscheduled.append(Unscheduled(code, AFTER_OTHERS))
            continue
        for offering in later:
            semester = _semester_of(offering[0])
            if used.get(semester, 0) + credits <= max_credits_per_semester:
                used[semester] = used.get(semester, 0) + credits
                placed.setdefault(semester, []).append(code)
                end_periods.append(offering[-1])
                ends[code] = offering[-1]
                break
        else:
            unscheduled.append(Unscheduled(code, OVER_LIMIT))

    # Free-choice credits have no fixed timing: fill the earliest room first.
    left = free_credits_total
    semester = _semester_of(start)
    while left > 0:
        amount = min(left, max_credits_per_semester - used.get(semester, 0))
        if amount > 0:
            used[semester] = used.get(semester, 0) + amount
            free[semester] = amount
            end_periods.append(_last_period_of(semester))
            left -= amount
        semester = _next_semester(semester)

    semesters = [
        Semester(
            label=_last_period_of(semester).semester_label(),
            courses=tuple(placed.get(semester, [])),
            free_credits=free.get(semester, 0),
            total_credits=used[semester],
        )
        for semester in sorted(used)
    ]
    graduation = max(end_periods, key=Period.sort_key, default=None)
    unscheduled.sort(key=lambda item: item.code)

    return Plan(semesters, graduation, unscheduled)
