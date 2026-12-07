"""Check the student's choices against the group rules."""

from dataclasses import dataclass

from gpc.status import effective_needed, group_status


@dataclass(frozen=True)
class Problem:
    about: str  # a course code or a group id
    message: str


def check_choices(courses, groups, done_codes, chosen_codes, free_credits=None):
    """Return a list of Problems. An empty list means the degree is complete."""
    done = set(done_codes)
    chosen = set(chosen_codes)
    problems = []

    for code in sorted(chosen):
        if code not in courses:
            problems.append(Problem(code, f"{code}: not in this curriculum"))
        if code in done:
            problems.append(Problem(code, f"{code}: already done"))

    accepted, free_problems = _check_free_credits(courses, groups, free_credits or {})
    problems.extend(free_problems)

    # A set union, so a code in both done and chosen is counted only once.
    statuses, _ = group_status(courses, groups, done | chosen, accepted)

    for group_id, group in groups.items():
        short = effective_needed(group_id, groups, statuses)
        if short > 0:
            problems.append(Problem(group_id, f"{group.name}: {short} cr short"))

    for group_id, group in groups.items():
        extra = statuses[group_id].not_counted
        if extra > 0:
            message = f"{group.name}: {extra} cr over the max will not count"
            problems.append(Problem(group_id, message))

    return problems


def accepted_free_credits(courses, groups, free_credits):
    """Return only the free credits that may be counted (see _check_free_credits)."""
    accepted, _ = _check_free_credits(courses, groups, free_credits or {})
    return accepted


def _check_free_credits(courses, groups, free_credits):
    """Return (the free credits that may be counted, Problems for the rest)."""
    groups_with_courses = {course.group for course in courses.values()}
    accepted = {}
    problems = []
    for group_id, credits in free_credits.items():
        if group_id not in groups:
            message = f"{group_id}: no such group in this curriculum"
            problems.append(Problem(group_id, message))
        elif group_id in groups_with_courses:
            message = f"{groups[group_id].name}: free credits are not accepted here"
            problems.append(Problem(group_id, message))
        else:
            accepted[group_id] = credits
    return accepted, problems
