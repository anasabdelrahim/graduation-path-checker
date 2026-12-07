"""Facts the app shows next to the plan: start periods, bottlenecks, why a target is missed."""

from gpc.calendar import next_offering
from gpc.periods import Period
from gpc.planner import AFTER_OTHERS, AFTER_PREREQ, NO_OFFERING

FINAL_WORDS = ("thesis", "opinnäytetyö")


def final_courses(courses):
    """Codes of thesis courses, which must come at the end of the studies."""
    return {code for code, course in courses.items()
            if any(word in course.name.lower() for word in FINAL_WORDS)}

# A course whose next offering is a year or more away is a bottleneck.
BOTTLENECK_WAIT = 4  # periods


def next_period_after(today):
    """The first study period that starts after this date.

    Assumption (approximate period starts): 1 = late August, 2 = late October,
    3 = early January, 4 = mid March.
    """
    month, year = today.month, today.year
    if month <= 2:
        return Period(4, year)
    if month <= 7:
        return Period(1, year)
    if month <= 9:
        return Period(2, year)
    return Period(3, year + 1)


def following_period(period):
    """The period that comes right after this one."""
    if period.number == 2:
        return Period(3, period.year + 1)
    if period.number == 4:
        return Period(1, period.year)
    return Period(period.number + 1, period.year)


def upcoming_periods(first, count):
    """count periods in time order, starting with first."""
    periods = [first]
    while len(periods) < count:
        periods.append(following_period(periods[-1]))
    return periods


def periods_between(start, later):
    """How many periods after start the later period begins."""
    start_year, start_number = start.sort_key()
    later_year, later_number = later.sort_key()
    return (later_year - start_year) * 4 + (later_number - start_number)


def wait_for(offerings, start):
    """Return (next offering or None, periods to wait or None, is it a bottleneck)."""
    offering = next_offering(offerings, start)
    if offering is None:
        return None, None, True
    wait = periods_between(start, offering[0])
    return offering, wait, wait >= BOTTLENECK_WAIT


def offering_text(offering):
    """For example "1/2028 (autumn 2028)"."""
    periods = " + ".join(f"{p.number}/{p.year}" for p in offering)
    return f"{periods} ({offering[0].semester_label()})"


def unscheduled_text(item, courses, limit):
    """Say in plain words why the planner could not place a course."""
    if item.reason == NO_OFFERING:
        return "no offering in the published data"
    if item.reason == AFTER_PREREQ:
        return ("the study guide asks for another course first, and the published data "
                "has no offering of this one after it")
    if item.reason == AFTER_OTHERS:
        return ("the thesis must come after your other courses, and the published data "
                "has no later offering of it")
    credits = courses[item.code].credits
    if credits > limit:
        return f"the course ({credits} cr) is bigger than your limit of {limit} cr per semester"
    return (f"every offering of it in the published data was already full "
            f"at your limit of {limit} cr per semester")


def late_reasons(plan, calendar, start, target, courses, limit):
    """Explain each planned course that ends after the target period.

    Returns a list of (course code, reason).
    """
    reasons = []
    for semester in plan.semesters:
        for code in semester.courses:
            placed = _placed_offering(calendar[code], start, semester.label)
            if placed[-1].sort_key() <= target.sort_key():
                continue
            first = next_offering(calendar[code], start)
            if first == placed:
                reasons.append(
                    (code, f"its next offering is {offering_text(first)}, after your target")
                )
            else:
                reasons.append(
                    (code, f"the earlier offering {offering_text(first)} was full "
                           f"(your credit limit), so it moved to {offering_text(placed)}")
                )
        if semester.free_credits and _semester_end(semester.label).sort_key() > target.sort_key():
            reasons.append(
                ("free-choice credits",
                 f"{semester.free_credits} cr did not fit in earlier semesters "
                 f"(your credit limit), so they are planned in {semester.label}")
            )
    for item in plan.unscheduled:
        reasons.append((item.code, f"cannot be planned: {unscheduled_text(item, courses, limit)}"))
    return reasons


def _placed_offering(offerings, start, semester_label):
    """The offering the planner used: the first one from start in that semester."""
    for offering in offerings:
        if offering[0].sort_key() >= start.sort_key() and \
                offering[0].semester_label() == semester_label:
            return offering
    raise ValueError(f"no offering in {semester_label}")


def _semester_end(semester_label):
    """The last period of a semester label like "spring 2028"."""
    season, year = semester_label.split()
    return Period(2, int(year)) if season == "autumn" else Period(4, int(year))


def capacity_floor(credits_left, limit, start):
    """Fewest semesters the credits need at the limit, and the last period of the last one.

    This ignores course timing: it is the best case if every course were
    offered every period.
    """
    if credits_left <= 0:
        return 0, None
    semesters = -(-credits_left // limit)  # rounded up
    period = start
    for _ in range(semesters - 1):
        period = _first_period_of_next_semester(period)
    end = Period(2, period.year) if period.number <= 2 else Period(4, period.year)
    return semesters, end


def _first_period_of_next_semester(period):
    if period.number <= 2:
        return Period(3, period.year + 1)
    return Period(1, period.year)


def semester_slots(offerings, start, count=6, expected=()):
    """For each of the next count semesters from start: (short label, state).

    state is True (published run), "expected" (a yearly repeat we expect but the
    study guide has not published yet) or False. Short labels look like "Sp 27".
    """
    first = start if start.number in (1, 3) else Period(start.number - 1, start.year)
    slots = []
    period = first
    for _ in range(count):
        season = "Au" if period.number <= 2 else "Sp"
        here = [o for o in offerings
                if o[0].semester_label() == period.semester_label()
                and o[0].sort_key() >= start.sort_key()]
        if any(o not in expected for o in here):
            offered = True
        elif here:
            offered = "expected"
        else:
            offered = False
        slots.append((f"{season} {str(period.year)[2:]}", offered))
        period = _first_period_of_next_semester(period)
    return slots
