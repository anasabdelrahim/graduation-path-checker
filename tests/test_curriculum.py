import pytest

from gpc.curriculum import Course, Group, list_curricula, load_curriculum, programme_of
from gpc.periods import Period

ALL_CURRICULA = ["SXO24S1", "SXO25S1", "SXO26S1", "TXD24S1", "TXD25S1", "TXD26S1"]
DEGREE_CREDITS = {"Electronics": 240, "Nursing": 210}


def test_txd25s1_counts():
    courses, groups = load_curriculum("TXD25S1")

    assert len(courses) == 50
    assert len(groups) == 15


def test_course_fields():
    courses, _ = load_curriculum("TXD25S1")

    assert courses["TX00FL93"] == Course(
        code="TX00FL93",
        name="Sensor Technologies",
        credits=5,
        periods=(Period(1, 2028),),
        group="TXD25S1-1004",
    )


def test_course_without_periods():
    courses, _ = load_curriculum("SXO25S1")

    assert courses["SX00GB01"].periods == ()


def test_top_level_group_has_no_parent():
    _, groups = load_curriculum("TXD25S1")

    assert groups["TXD25S1-1001"] == Group(
        group_id="TXD25S1-1001",
        parent=None,
        name="Basic studies",
        min_credits=60,
        max_credits=60,
    )


def test_empty_max_is_none():
    _, groups = load_curriculum("TXD24S1")

    assert groups["TXD24S1-1003"].max_credits is None


@pytest.mark.parametrize(
    "curriculum_id, programme",
    [("TXD25S1", "Electronics"), ("SXO24S1", "Nursing")],
)
def test_programme_of(curriculum_id, programme):
    assert programme_of(curriculum_id) == programme


def test_programme_of_unknown_id():
    with pytest.raises(ValueError):
        programme_of("ABC25S1")


def test_list_curricula():
    assert list_curricula() == ALL_CURRICULA


@pytest.mark.parametrize("curriculum_id", ALL_CURRICULA)
def test_every_course_group_exists(curriculum_id):
    courses, groups = load_curriculum(curriculum_id)

    assert {course.group for course in courses.values()} <= groups.keys()


@pytest.mark.parametrize("curriculum_id", ALL_CURRICULA)
def test_every_parent_exists(curriculum_id):
    _, groups = load_curriculum(curriculum_id)

    assert {g.parent for g in groups.values() if g.parent is not None} <= groups.keys()


@pytest.mark.parametrize("curriculum_id", ALL_CURRICULA)
def test_top_level_minimums_add_up_to_degree(curriculum_id):
    _, groups = load_curriculum(curriculum_id)

    total = sum(g.min_credits for g in groups.values() if g.parent is None)

    assert total == DEGREE_CREDITS[programme_of(curriculum_id)]
