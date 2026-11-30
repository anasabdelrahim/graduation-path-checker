"""How far the student is in each group of the curriculum."""

from dataclasses import dataclass


@dataclass(frozen=True)
class GroupStatus:
    counted: int  # completed credits that count, never above the group's max
    needed: int  # credits still missing to reach the group's min
    over_max: bool  # True if some completed credits were cut off by the max


def group_status(courses, groups, done_codes):
    """Return (statuses by group_id, sorted codes not in the curriculum)."""
    direct = {group_id: 0 for group_id in groups}  # credits of the group's own courses
    unknown = []
    for code in set(done_codes):
        if code in courses:
            course = courses[code]
            direct[course.group] += course.credits
        else:
            unknown.append(code)

    statuses = {}
    for group in groups.values():
        if group.parent is None:
            _add_status(group, groups, direct, statuses)

    return statuses, sorted(unknown)


def _add_status(group, groups, direct, statuses):
    """Add the status of this group and all groups inside it to statuses."""
    total = direct[group.group_id]
    for child in groups.values():
        if child.parent == group.group_id:
            _add_status(child, groups, direct, statuses)
            total += statuses[child.group_id].counted

    counted = total
    if group.max_credits is not None:
        counted = min(total, group.max_credits)

    statuses[group.group_id] = GroupStatus(
        counted=counted,
        needed=max(0, group.min_credits - counted),
        over_max=total > counted,
    )
