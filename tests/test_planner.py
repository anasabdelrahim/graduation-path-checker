import pytest

from gpc.calendar import offering_calendar
from gpc.curriculum import load_curriculum
from gpc.periods import Period
from gpc.planner import Semester, Unscheduled, build_plan


def plan(planned_codes, free_credits_total=0, limit=30):
    """Build an Electronics plan that starts in 3/2027."""
    courses, _ = load_curriculum("TXD25S1")
    calendar = offering_calendar("Electronics")
    return build_plan(
        courses, calendar, planned_codes, free_credits_total, Period(3, 2027), limit
    )


def test_one_course_goes_to_its_next_offering():
    result = plan({"TX00FL93"})

    assert result.semesters == [Semester("autumn 2028", ("TX00FL93",), 0, 5)]
    assert result.graduation == Period(1, 2028)
    assert result.unscheduled == []


def test_full_semester_pushes_a_course_to_a_later_offering():
    result = plan({"TX00FL89", "TX00FL93"}, limit=5)

    assert result.semesters == [
        Semester("autumn 2028", ("TX00FL89",), 0, 5),
        Semester("autumn 2029", ("TX00FL93",), 0, 5),
    ]
    assert result.graduation == Period(1, 2029)


def test_course_without_a_later_offering_is_unscheduled():
    result = plan({"TX00FL68"})

    assert result.unscheduled == [
        Unscheduled("TX00FL68", "no offering in the published data")
    ]
    assert result.semesters == []
    assert result.graduation is None


def test_course_bigger_than_the_limit_is_unscheduled():
    result = plan({"TX00BQ40"}, limit=10)  # 15 cr

    assert result.unscheduled == [
        Unscheduled("TX00BQ40", "does not fit the credit limit")
    ]


def test_free_credits_fill_the_first_semester():
    result = plan({"TX00FL93"}, free_credits_total=10)

    assert result.semesters == [
        Semester("spring 2027", (), 10, 10),
        Semester("autumn 2028", ("TX00FL93",), 0, 5),
    ]
    assert result.graduation == Period(1, 2028)


def test_free_credits_use_only_the_leftover_room():
    # TX00BQ40 (15 cr, periods 1-2) is in autumn 2027.
    result = plan({"TX00BQ40"}, free_credits_total=40, limit=20)

    assert result.semesters == [
        Semester("spring 2027", (), 20, 20),
        Semester("autumn 2027", ("TX00BQ40",), 5, 20),
        Semester("spring 2028", (), 15, 15),
    ]
    assert result.graduation == Period(4, 2028)


def test_two_period_course_ends_in_its_last_period():
    result = plan({"TX00BQ40"})

    assert result.graduation == Period(2, 2027)


def test_nothing_planned():
    result = plan(set())

    assert result.semesters == []
    assert result.graduation is None


def test_limit_must_be_positive():
    with pytest.raises(ValueError):
        plan(set(), free_credits_total=5, limit=0)


def test_course_with_one_chance_left_is_placed_first():
    # Spring 2027, limit 5: Electronics 2 (TX00FL77) has only one offering
    # left (4/2027). Radio Technology (TX00FL86) starts earlier (3/2027) but
    # has another chance in 3/2028. The scarce course gets the room.
    result = plan({"TX00FL77", "TX00FL86"}, limit=5)

    assert result.semesters == [
        Semester("spring 2027", ("TX00FL77",), 0, 5),
        Semester("spring 2028", ("TX00FL86",), 0, 5),
    ]
    assert result.unscheduled == []
