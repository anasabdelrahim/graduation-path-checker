from datetime import date

import pytest

import app as gpc_app
from gpc.advice import next_period_after, periods_between, upcoming_periods
from gpc.periods import Period

SETTINGS = {"curriculum": "TXD25S1", "start": "3/2027", "limit": "30", "target": ""}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)  # offline, no network
    monkeypatch.delenv("APP_PASSWORD", raising=False)
    return gpc_app.app.test_client()


def test_start_page_lists_the_curricula(client):
    page = client.get("/").get_data(as_text=True)

    assert "TXD25S1" in page and "SXO24S1" in page


def test_start_page_shows_every_course_of_the_curriculum(client):
    page = client.get("/?curriculum=TXD25S1&start=3/2027").get_data(as_text=True)

    assert "Sensor Technologies" in page and "Thesis" in page
    assert "Next: 1/2028 (autumn 2028)" in page
    assert "Bottleneck radar" not in page
    assert "https://opinto-opas.metropolia.fi/88094/en/67/70329/3694/0/66795" in page  # Sensor Technologies


def test_ticked_courses_are_kept_when_the_transcript_is_matched(client):
    form = dict(SETTINGS, pasted="", done=["TX00FL23"])

    page = client.post("/match", data=form).get_data(as_text=True)

    assert '<input type="hidden" name="done" value="TX00FL23">' in page


def test_match_page_shows_offline_mode_and_a_direct_code_match(client):
    form = dict(SETTINGS, pasted="TX00FL72 Orientation 5 op 4")

    page = client.post("/match", data=form).get_data(as_text=True)

    assert "offline (fuzzy matching)" in page
    assert 'value="TX00FL72" selected' in page


def test_unknown_curriculum_is_rejected(client):
    form = dict(SETTINGS, curriculum="../secret")

    assert client.post("/match", data=form).status_code == 400


def test_choose_page_shows_what_is_still_needed(client):
    page = client.post("/choose", data=SETTINGS).get_data(as_text=True)

    assert "240 cr" in page
    assert "Sensor Technologies" in page
    assert "Next: 1/2028 (autumn 2028)" in page  # Sensor Technologies: published gap


def test_plan_page_with_a_missed_target(client):
    form = dict(SETTINGS, target="2/2027", chosen=["TX00FL93"])

    page = client.post("/plan", data=form).get_data(as_text=True)

    assert "1/2028 (autumn 2028)" in page
    assert "not reachable" in page
    assert "its next offering is 1/2028 (autumn 2028)" in page
    assert "What if you studied more" in page
    assert "offline (template)" in page  # no API key in tests


def test_password_is_asked_when_set(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "demo")

    assert client.get("/").status_code == 401
    ok = client.get("/", auth=("metropolia", "demo"))
    assert ok.status_code == 200


@pytest.mark.parametrize(
    "today, period",
    [
        (date(2026, 12, 7), Period(3, 2027)),
        (date(2027, 2, 1), Period(4, 2027)),
        (date(2027, 5, 1), Period(1, 2027)),
        (date(2027, 9, 1), Period(2, 2027)),
    ],
)
def test_next_period_after(today, period):
    assert next_period_after(today) == period


def test_upcoming_periods_follow_the_academic_year():
    result = upcoming_periods(Period(3, 2027), 4)

    assert result == [Period(3, 2027), Period(4, 2027), Period(1, 2027), Period(2, 2027)]


def test_periods_between():
    assert periods_between(Period(3, 2027), Period(1, 2028)) == 6


def test_capacity_floor():
    from gpc.advice import capacity_floor

    # 165 cr at 30 cr per semester from spring 2027: 6 semesters, ends autumn 2029.
    assert capacity_floor(165, 30, Period(3, 2027)) == (6, Period(2, 2029))
    assert capacity_floor(0, 30, Period(3, 2027)) == (0, None)


def test_semester_slots_for_sensor_technologies():
    from gpc.advice import semester_slots
    from gpc.calendar import offering_calendar

    calendar = offering_calendar("Electronics")
    slots = semester_slots(calendar["TX00FL93"], Period(3, 2027))

    assert [label for label, _ in slots] == ["Sp 27", "Au 27", "Sp 28", "Au 28", "Sp 29", "Au 29"]
    assert [offered for _, offered in slots] == [False, False, False, True, False, True]


def test_plan_warns_about_a_missing_prerequisite(client):
    form = dict(SETTINGS, chosen=["TX00FL89"])  # Embedded Programming, without Microcontrollers

    page = client.post("/plan", data=form).get_data(as_text=True)

    assert "Prerequisites to check" in page
    assert "Microcontrollers and Programming" in page


def test_yearly_course_shows_an_expected_run(client):
    page = client.get("/?curriculum=TXD24S1&start=3/2027").get_data(as_text=True)
    # C Programming ran every autumn 2024-2026; autumn 2027 is not published yet.
    assert "1/2027 (autumn 2027) · expected" in page
    assert "dot exp" in page
    assert "TXD24S1 = Electronics, started autumn 2024" in page
    assert "tick the box on the left" in page


def test_work_placement_2_is_open_every_semester(client):
    page = client.get("/?curriculum=TXD24S1&start=3/2027").get_data(as_text=True)
    row = page[page.index("TX00BQ41"):]
    row = row[:row.index("</label>")]
    assert "Next: 3/2027 + 4/2027 (spring 2027)" in row
    assert row.count("dot on") == 6
