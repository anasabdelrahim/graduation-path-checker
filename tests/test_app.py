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
    assert "bottleneck" in page


def test_plan_page_with_a_missed_target(client):
    form = dict(SETTINGS, target="2/2027", chosen=["TX00FL93"])

    page = client.post("/plan", data=form).get_data(as_text=True)

    assert "1/2028 (autumn 2028)" in page
    assert "not reachable" in page
    assert "its next offering is 1/2028 (autumn 2028)" in page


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
