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


def test_thesis_is_placed_after_the_other_courses():
    # TXD25S1 thesis parts run in 4/2029. Sensor Technologies runs in 1/2028.
    courses, _ = load_curriculum("TXD25S1")
    calendar = offering_calendar("Electronics")
    thesis = {"XX00EL75", "XX00EL76", "XX00EL77"}

    result = build_plan(courses, calendar, thesis | {"TX00FL93"}, 0, Period(3, 2027), 30,
                        final_codes=thesis)

    assert result.semesters[-1].label == "spring 2029"
    assert set(result.semesters[-1].courses) == thesis


def test_thesis_with_no_offering_after_the_other_courses_is_unscheduled():
    # TXD24S1's thesis TX00ED85 runs only in 3/2028, before Sensor Technologies (1/2028 is
    # autumn 2028, later). It must not be planned in the middle of the studies.
    courses, _ = load_curriculum("TXD24S1")
    calendar = offering_calendar("Electronics")

    result = build_plan(courses, calendar, {"TX00ED85", "TX00FL93"}, 0, Period(3, 2027), 30,
                        final_codes={"TX00ED85"})

    assert Unscheduled("TX00ED85", "no offering after your other courses") in result.unscheduled


def test_prerequisite_pushes_a_course_after_it():
    # From autumn 2027: Radio Technology (TX00FL86) next runs in 3/2028 (spring 2028).
    # EMC (TX00FL88) runs in 1/2027 (autumn 2027), but the study guide asks for
    # Radio Technology first, so EMC moves to 1/2028 (autumn 2028).
    courses, _ = load_curriculum("TXD25S1")
    calendar = offering_calendar("Electronics")
    codes = {"TX00FL86", "TX00FL88"}

    free = build_plan(courses, calendar, codes, 0, Period(1, 2027), 30)
    ordered = build_plan(courses, calendar, codes, 0, Period(1, 2027), 30,
                         prerequisites={"TX00FL88": ["TX00FL86"]})

    assert ("TX00FL88",) in [s.courses for s in free.semesters if s.label == "autumn 2027"]
    assert [s.label for s in ordered.semesters if "TX00FL88" in s.courses] == ["autumn 2028"]


def test_prerequisites_file_is_read():
    from gpc.curriculum import load_prerequisites

    prereqs = load_prerequisites()

    assert ("TX00FL85", "Mikrokontrollerit ja ohjelmointi tai vastaavat tiedot") in prereqs["TX00FL89"]
