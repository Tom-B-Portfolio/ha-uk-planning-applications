"""Tests with a running Home Assistant."""

from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.uk_planning_applications import api
from custom_components.uk_planning_applications.const import DOMAIN
from custom_components.uk_planning_applications.coordinator import DATA_CLIENT

from .conftest import PLACE, record, serve

NOW = "2026-12-26 12:00:00+00:00"


@pytest.fixture(autouse=True)
def _clock(freezer, monkeypatch):
    """Tie the request spacing to the frozen clock."""
    freezer.move_to(NOW)
    monkeypatch.setattr(api, "monotonic", lambda: dt_util.utcnow().timestamp())


async def setup(hass, entry):
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def pass_time(hass, freezer, **kwargs):
    freezer.tick(timedelta(**kwargs))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)


async def next_night(hass, freezer):
    """Step through 24 hours a minute at a time, as a real clock would."""
    for _ in range(24 * 60):
        freezer.tick(60)
        async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_states_and_request(hass, aioclient_mock, home):
    serve(
        aioclient_mock,
        record(9),
        record(2),
        record(5, app_state="Permitted"),
        {"no": "name"},
    )
    await setup(hass, home)
    state = hass.states.get("sensor.home_open_planning_applications")
    assert state.state == "2"
    nearest = state.attributes["applications"][0]
    assert nearest["reference"] == "PA/2"
    assert nearest["distance_m"] == 20
    assert nearest["description"] == "Single storey rear extension"
    latest = hass.states.get("sensor.home_latest_planning_application")
    assert latest.state == "9 Example Road"
    assert hass.states.get("event.home_planning_news").state == "unknown"

    _, url, _, headers = aioclient_mock.mock_calls[0]
    assert "me@example.com" in headers["User-Agent"]
    assert url.query["krad"] == "0.500"
    assert "distance" not in url.query["select"].split(",")


async def test_news_overnight(hass, aioclient_mock, home, freezer):
    serve(aioclient_mock, record(1), record(2))
    await setup(hass, home)
    seen = async_capture_events(hass, "state_changed")
    serve(aioclient_mock, record(1, app_state="Rejected"), record(2), record(3))
    await next_night(hass, freezer)
    assert aioclient_mock.call_count == 1  # once a night
    news = [
        (
            e.data["new_state"].attributes["event_type"],
            e.data["new_state"].attributes["reference"],
        )
        for e in seen
        if e.data["entity_id"] == "event.home_planning_news"
    ]
    assert news == [("decision", "PA/1"), ("new_application", "PA/3")]


async def test_checks_run_in_the_evening_or_night(hass, aioclient_mock, freezer):
    serve(aioclient_mock, record(1))
    entry = MockConfigEntry(
        domain=DOMAIN, title="A", data={"email": "a@b.uk", "location": PLACE}
    )
    await setup(hass, entry)
    await next_night(hass, freezer)
    checked = dt_util.as_local(entry.runtime_data.checked)
    assert checked.hour >= 18 or checked.hour < 6


async def test_restart_uses_saved_results(hass, aioclient_mock, home, hass_storage):
    serve(aioclient_mock, record(1))
    await setup(hass, home)
    await hass.config_entries.async_reload(home.entry_id)
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 1
    assert hass.states.get("sensor.home_open_planning_applications").state == "1"


async def test_second_place_waits_its_turn(hass, aioclient_mock, home, freezer):
    serve(aioclient_mock, record(1))
    await setup(hass, home)
    school = MockConfigEntry(
        domain=DOMAIN,
        title="School",
        data={"email": "me@example.com", "location": {**PLACE, "radius": 200}},
    )
    await setup(hass, school)
    assert school.state is ConfigEntryState.SETUP_RETRY
    assert aioclient_mock.call_count == 1
    for _ in range(20):
        await pass_time(hass, freezer, seconds=10)
    assert school.state is ConfigEntryState.LOADED
    assert aioclient_mock.call_count == 2


async def test_failure_keeps_results_and_honours_retry(
    hass, aioclient_mock, home, freezer
):
    serve(aioclient_mock, record(1))
    await setup(hass, home)
    await pass_time(hass, freezer, seconds=70)
    serve(aioclient_mock, status=429, headers={"Retry-After": "600"})
    await home.runtime_data._async_nightly(dt_util.utcnow())
    assert hass.states.get("sensor.home_open_planning_applications").state == "1"
    serve(aioclient_mock, record(1), record(2))
    await pass_time(hass, freezer, seconds=500)
    assert aioclient_mock.call_count == 0
    await pass_time(hass, freezer, seconds=200)
    assert aioclient_mock.call_count == 1
    assert hass.states.get("sensor.home_open_planning_applications").state == "2"


@pytest.mark.parametrize(
    "answer", [{"status": 403}, {"text": "<html>"}, {"text": '{"error": "x"}'}]
)
async def test_bad_answers(hass, aioclient_mock, home, answer):
    serve(aioclient_mock, **answer)
    await setup(hass, home)
    assert home.state is ConfigEntryState.SETUP_RETRY


async def test_calendar(hass, aioclient_mock, home):
    serve(
        aioclient_mock,
        record(1),
        record(2, app_state="Permitted"),
        record(3, consulted_date=None),
    )
    await setup(hass, home)
    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": "calendar.home_planning_comment_deadlines",
            "start_date_time": "2027-01-01 00:00:00",
            "end_date_time": "2027-02-01 00:00:00",
        },
        blocking=True,
        return_response=True,
    )
    events = result["calendar.home_planning_comment_deadlines"]["events"]
    assert [(e["start"], e["summary"]) for e in events] == [
        ("2027-01-08", "Comments close: 1 Example Road")
    ]


async def test_removal_deletes_saved_results(hass, aioclient_mock, home, hass_storage):
    serve(aioclient_mock, record(1))
    await setup(hass, home)
    assert f"{DOMAIN}.{home.entry_id}" in hass_storage
    await hass.config_entries.async_remove(home.entry_id)
    await hass.async_block_till_done()
    assert f"{DOMAIN}.{home.entry_id}" not in hass_storage
    assert DATA_CLIENT in hass.data
