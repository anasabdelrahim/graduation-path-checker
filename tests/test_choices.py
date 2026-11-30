from gpc.choices import Problem, check_choices
from gpc.curriculum import load_curriculum


def codes_in(courses, *group_ids):
    """Codes of the courses directly in these groups, in file order."""
    return {course.code for course in courses.values() if course.group in group_ids}


def full_degree_plan(courses):
    """A set of courses and free credits that completes TXD25S1 exactly."""
    codes = codes_in(
        courses,
        "TXD25S1-1001",  # Basic studies, 60
        "TXD25S1-1002",  # Vocational studies, 45
        "TXD25S1-1003",  # Radio, 25
        "TXD25S1-1004",  # Embedded, 20
        "TXD25S1-1013",  # Minno, 10
        "TXD25S1-1010",  # Work placement, 30
        "TXD25S1-1012",  # Thesis, 15
    )
    codes |= {"TX00FL87", "TX00FL95"}  # Microelectronics, 10
    codes |= {"TX00EN52"}  # Language studies, 5
    free_credits = {"TXD25S1-1014": 5, "TXD25S1-1015": 15}
    return codes, free_credits


def test_complete_choices_give_no_problems():
    courses, groups = load_curriculum("TXD25S1")
    chosen, free_credits = full_degree_plan(courses)

    assert check_choices(courses, groups, set(), chosen, free_credits) == []


def test_done_and_chosen_count_together():
    courses, groups = load_curriculum("TXD25S1")
    plan, free_credits = full_degree_plan(courses)
    done = codes_in(courses, "TXD25S1-1001")

    assert check_choices(courses, groups, done, plan - done, free_credits) == []


def test_short_child_group_is_reported():
    courses, groups = load_curriculum("TXD25S1")
    chosen = codes_in(courses, "TXD25S1-1003", "TXD25S1-1004", "TXD25S1-1006")

    problems = check_choices(courses, groups, set(), chosen, {})

    assert Problem("TXD25S1-1005", "Microelectronics design: 5 cr short") in problems
    assert Problem("TXD25S1-1017", "Advanced studies: 5 cr short") in problems


def test_group_over_max_is_reported():
    courses, groups = load_curriculum("TXD25S1")
    chosen, free_credits = full_degree_plan(courses)
    chosen |= codes_in(courses, "TXD25S1-1005")  # adds the third course, 5 cr

    problems = check_choices(courses, groups, set(), chosen, free_credits)

    assert problems == [
        Problem("TXD25S1-1017", "Advanced studies: 5 cr over the max will not count")
    ]


def test_chosen_code_not_in_curriculum():
    courses, groups = load_curriculum("TXD25S1")
    chosen, free_credits = full_degree_plan(courses)

    problems = check_choices(
        courses, groups, set(), chosen | {"ZZ99ZZ99"}, free_credits
    )

    assert problems == [Problem("ZZ99ZZ99", "ZZ99ZZ99: not in this curriculum")]


def test_chosen_code_already_done_is_reported_and_counted_once():
    courses, groups = load_curriculum("TXD25S1")
    chosen, free_credits = full_degree_plan(courses)

    problems = check_choices(courses, groups, {"TX00FL23"}, chosen, free_credits)

    assert problems == [Problem("TX00FL23", "TX00FL23: already done")]


def test_free_credits_rejected_for_a_group_with_courses():
    courses, groups = load_curriculum("TXD25S1")

    problems = check_choices(courses, groups, set(), set(), {"TXD25S1-1001": 60})

    assert (
        Problem("TXD25S1-1001", "Basic studies: free credits are not accepted here")
        in problems
    )
    # The rejected credits are not counted.
    assert Problem("TXD25S1-1001", "Basic studies: 60 cr short") in problems


def test_free_credits_accepted_when_only_child_groups_have_courses():
    courses, groups = load_curriculum("TXD24S1")

    problems = check_choices(courses, groups, set(), set(), {"TXD24S1-1004": 20})

    # No rejection and no shortage: the 20 cr were counted.
    assert [p for p in problems if p.about == "TXD24S1-1004"] == []


def test_free_credits_with_unknown_group_id():
    courses, groups = load_curriculum("TXD25S1")
    chosen, free_credits = full_degree_plan(courses)
    free_credits["TXD25S1-9999"] = 5

    problems = check_choices(courses, groups, set(), chosen, free_credits)

    assert problems == [
        Problem("TXD25S1-9999", "TXD25S1-9999: no such group in this curriculum")
    ]
