from gpc.calendar import next_offering, offering_calendar
from gpc.periods import Period, parse_periods


def offerings_from(*fields):
    """offerings_from("1/2027 2/2027", "1/2028") gives a list of two offerings."""
    return [tuple(parse_periods(field)) for field in fields]


def test_offerings_across_cohorts_are_sorted():
    calendar = offering_calendar("Electronics")

    assert calendar["TX00FL93"] == offerings_from("2/2026", "1/2028", "1/2029")


def test_nursing_merges_all_cohorts_and_ignores_electronics():
    # Electronics uses the code XX00EL75 too, with other periods.
    calendar = offering_calendar("Nursing")

    assert calendar["XX00EL75"] == offerings_from(
        "1/2026 2/2026", "1/2027 2/2027", "1/2028 2/2028"
    )


def test_course_without_periods_has_no_offerings():
    calendar = offering_calendar("Nursing")

    assert calendar["SX00GB01"] == []


def test_same_offering_is_listed_once(tmp_path):
    # No real offering appears twice today, so this test writes its own files.
    for curriculum_id in ["TXD1", "TXD2"]:
        (tmp_path / f"{curriculum_id}.csv").write_text(
            "code;name;credits;periods;group\nAB1;Course;5;1/2027;G\n",
            encoding="utf-8",
        )
        (tmp_path / f"{curriculum_id}_groups.csv").write_text(
            "group_id;parent;name;min_credits;max_credits\nG;;Group;5;5\n",
            encoding="utf-8",
        )

    calendar = offering_calendar("Electronics", data_dir=tmp_path)

    assert calendar["AB1"] == offerings_from("1/2027")


def test_next_offering_skips_autumn_2027():
    offerings = offering_calendar("Electronics")["TX00FL93"]

    assert next_offering(offerings, Period(3, 2027)) == (Period(1, 2028),)


def test_next_offering_includes_the_start_period():
    offerings = offerings_from("2/2026", "1/2028")

    assert next_offering(offerings, Period(1, 2028)) == (Period(1, 2028),)


def test_next_offering_ignores_a_course_that_already_started():
    offerings = offering_calendar("Electronics")["TX00FL68"]

    assert next_offering(offerings, Period(2, 2026)) is None


def test_next_offering_with_no_offerings():
    assert next_offering([], Period(1, 2027)) is None


def test_project_yearly_repeats_the_latest_offering():
    from gpc.calendar import project_yearly
    calendar = {
        "A": [(Period(1, 2025),), (Period(1, 2026),)],
        "B": [(Period(3, 2027), Period(4, 2027))],
        "C": [],  # no timing at all: nothing to repeat
    }
    projected, expected = project_yearly(calendar, 2028)

    assert projected["A"] == [(Period(1, 2025),), (Period(1, 2026),),
                              (Period(1, 2027),), (Period(1, 2028),)]
    assert ("A", (Period(1, 2027),)) in expected
    assert projected["B"][-1] == (Period(3, 2028), Period(4, 2028))
    assert projected["C"] == []
