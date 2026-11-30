"""When each course is offered, collected from all cohorts of a programme."""

from gpc.curriculum import list_curricula, load_curriculum, programme_of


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
