"""When each course is offered, collected from all cohorts of a programme."""

from gpc.curriculum import list_curricula, load_curriculum, programme_of
from gpc.periods import Period


def _first_period_key(offering):
    return offering[0].sort_key()


def offering_calendar(programme, data_dir="data"):
    """Return a dict: course code -> list of offerings, earliest first.

    An offering is the tuple of periods from one curriculum row.
    """
    found = {}  # course code -> set of offerings
    for curriculum_id in list_curricula(data_dir):
        if programme_of(curriculum_id) != programme:
            continue
        courses, _ = load_curriculum(curriculum_id, data_dir)
        for course in courses.values():
            offerings = found.setdefault(course.code, set())
            if course.periods:
                offerings.add(course.periods)

    return {
        code: sorted(offerings, key=_first_period_key)
        for code, offerings in found.items()
    }


def next_offering(offerings, start):
    """Return the first offering that begins at or after start, or None.

    offerings must be sorted, as offering_calendar returns them.
    """
    for offering in offerings:
        if _first_period_key(offering) >= start.sort_key():
            return offering
    return None


def project_yearly(calendar, until_year):
    """Add the runs we expect after the last published one.

    Many courses run every year in the same periods, but the study guide only
    publishes the timing for cohorts that already exist. Every course in a
    curriculum must stay available, or students could not graduate, so each
    course repeats its latest offering once a year until until_year.

    Returns (new calendar, expected) where expected is a set of
    (course code, offering) pairs that are guesses, not published data.
    """
    projected = {}
    expected = set()
    for code, offerings in calendar.items():
        projected[code] = list(offerings)
        if not offerings:
            continue
        latest = max(offerings, key=_first_period_key)
        shift = 1
        while latest[0].year + shift <= until_year:
            offering = tuple(Period(p.number, p.year + shift) for p in latest)
            projected[code].append(offering)
            expected.add((code, offering))
            shift += 1
        projected[code].sort(key=_first_period_key)
    return projected, expected


def open_every_semester(calendar, expected, codes, first_year, until_year):
    """Make the given courses available in every semester (autumn and spring).

    For courses the study guide runs as one long implementation, such as work
    placements. These runs are published, so they are removed from expected.
    """
    calendar = dict(calendar)
    for code in codes:
        if code not in calendar:
            continue
        calendar[code] = [
            (Period(first, year), Period(first + 1, year))
            for year in range(first_year, until_year + 1)
            for first in (3, 1)
        ]
    expected = {(code, offering) for code, offering in expected if code not in codes}
    return calendar, expected
