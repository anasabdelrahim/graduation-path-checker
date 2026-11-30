import pytest

from gpc.periods import Period, parse_periods


def test_parse_one_period():
    assert Period.parse("3/2027") == Period(number=3, year=2027)


@pytest.mark.parametrize("text", ["", "3", "0/2027", "5/2027", "a/2027", "3/2027/1"])
def test_parse_rejects_bad_text(text):
    with pytest.raises(ValueError):
        Period.parse(text)


def test_sort_follows_academic_year():
    expected = "1/2026 2/2026 3/2027 4/2027 1/2027 2/2027 3/2028".split()
    shuffled = "1/2027 4/2027 3/2028 2/2026 3/2027 2/2027 1/2026".split()

    result = sorted(map(Period.parse, shuffled), key=Period.sort_key)

    assert result == [Period.parse(text) for text in expected]


@pytest.mark.parametrize(
    "text, label",
    [
        ("1/2026", "autumn 2026"),
        ("2/2026", "autumn 2026"),
        ("3/2027", "spring 2027"),
        ("4/2027", "spring 2027"),
    ],
)
def test_semester_label(text, label):
    assert Period.parse(text).semester_label() == label


def test_empty_field_gives_empty_list():
    assert parse_periods("") == []


def test_two_period_course():
    assert parse_periods("1/2025 2/2025") == [Period(1, 2025), Period(2, 2025)]
