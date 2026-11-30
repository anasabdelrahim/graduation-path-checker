import pytest

from gpc.curriculum import load_curriculum
from gpc.status import (
    GroupStatus,
    effective_needed,
    group_status,
    remaining_credits,
)

RADIO = "TXD25S1-1003"
EMBEDDED = "TXD25S1-1004"
MICROELECTRONICS = "TXD25S1-1005"
ADVANCED = "TXD25S1-1017"


def codes_in(courses, group_id):
    """Codes of the courses directly in a group, in file order."""
    return [course.code for course in courses.values() if course.group == group_id]


def test_all_basic_studies_done():
    courses, groups = load_curriculum("TXD25S1")
    done = codes_in(courses, "TXD25S1-1001")
    assert len(done) == 12

    statuses, _ = group_status(courses, groups, set(done))

    assert statuses["TXD25S1-1001"] == GroupStatus(counted=60, needed=0, over_max=False)


def test_child_credits_count_in_the_parent():
    courses, groups = load_curriculum("TXD25S1")
    done = codes_in(courses, RADIO)[:3]

    statuses, _ = group_status(courses, groups, set(done))

    assert statuses[RADIO] == GroupStatus(counted=15, needed=0, over_max=False)
    assert statuses[ADVANCED] == GroupStatus(counted=15, needed=40, over_max=False)


def test_parent_is_capped_at_its_max():
    courses, groups = load_curriculum("TXD25S1")
    done = (
        codes_in(courses, RADIO)
        + codes_in(courses, EMBEDDED)
        + codes_in(courses, MICROELECTRONICS)
    )

    statuses, _ = group_status(courses, groups, set(done))

    assert statuses[ADVANCED] == GroupStatus(
        counted=55, needed=0, over_max=True, not_counted=5
    )


def test_parent_gets_the_capped_credits_of_a_child():
    # Language studies has 26 cr of courses, but its max is 20.
    courses, groups = load_curriculum("TXD25S1")
    done = codes_in(courses, "TXD25S1-1008")

    statuses, _ = group_status(courses, groups, set(done))

    assert statuses["TXD25S1-1008"] == GroupStatus(
        counted=20, needed=0, over_max=True, not_counted=6
    )
    assert statuses["TXD25S1-1007"] == GroupStatus(counted=20, needed=0, over_max=False)


def test_group_without_max_is_not_capped():
    courses, groups = load_curriculum("TXD24S1")
    done = codes_in(courses, "TXD24S1-1003")

    statuses, _ = group_status(courses, groups, set(done))

    assert statuses["TXD24S1-1003"] == GroupStatus(counted=30, needed=0, over_max=False)


def test_nursing_group_over_max():
    courses, groups = load_curriculum("SXO24S1")
    done = codes_in(courses, "SXO24S1-1004")
    assert len(done) == 5

    statuses, _ = group_status(courses, groups, set(done))

    assert statuses["SXO24S1-1004"] == GroupStatus(
        counted=20, needed=0, over_max=True, not_counted=5
    )


def test_nothing_done_gives_a_status_for_every_group():
    courses, groups = load_curriculum("TXD25S1")

    statuses, unknown = group_status(courses, groups, set())

    assert statuses.keys() == groups.keys()
    assert statuses[ADVANCED] == GroupStatus(counted=0, needed=55, over_max=False)
    assert unknown == []


def test_unknown_codes_are_returned_and_not_counted():
    courses, groups = load_curriculum("TXD25S1")
    done = {"TX00FL23", "ZZ99ZZ99", "AA00AA00"}  # only the first one exists

    statuses, unknown = group_status(courses, groups, done)

    assert unknown == ["AA00AA00", "ZZ99ZZ99"]
    assert statuses["TXD25S1-1001"].counted == 5


def test_free_credits_count_in_the_group_and_its_parent():
    courses, groups = load_curriculum("TXD25S1")

    statuses, _ = group_status(courses, groups, set(), {"TXD25S1-1016": 10})

    assert statuses["TXD25S1-1016"].counted == 10
    assert statuses[ADVANCED] == GroupStatus(counted=10, needed=45, over_max=False)


@pytest.mark.parametrize("curriculum_id, total", [("TXD25S1", 240), ("SXO25S1", 210)])
def test_remaining_credits_with_nothing_done(curriculum_id, total):
    courses, groups = load_curriculum(curriculum_id)
    statuses, _ = group_status(courses, groups, set())

    assert remaining_credits(groups, statuses) == total


def test_effective_needed_includes_a_short_child():
    courses, groups = load_curriculum("TXD25S1")
    done = (
        codes_in(courses, RADIO)
        + codes_in(courses, EMBEDDED)
        + codes_in(courses, "TXD25S1-1006")  # Elective studies
    )

    statuses, _ = group_status(courses, groups, set(done))

    assert statuses[ADVANCED].needed == 0
    assert effective_needed(ADVANCED, groups, statuses) == 5
