"""Shared fixtures. The records follow PlanIt's published data dictionary."""

import json

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.uk_planning_applications.const import API_URL, DOMAIN

PLACE = {"latitude": 50.2632, "longitude": -5.0510, "radius": 500}


def record(number: int, **changes):
    """Build an invented application."""
    return {
        "name": f"Testshire/PA/{number}",
        "uid": f"PA/{number}",
        "address": f"{number} Example Road",
        "description": "Single storey  rear extension",
        "app_state": "Undecided",
        "app_type": "Full",
        "app_size": "Small",
        "start_date": f"2026-12-{number:02d}",
        "decided_date": None,
        "consulted_date": "2027-01-08",
        "location_x": -5.0510,
        "location_y": 50.2632 + number / 10000,
        "url": f"https://planning.example/{number}",
        "link": f"https://www.planit.org.uk/planapplic/{number}/",
        **changes,
    }


def serve(mock, *records, **kwargs):
    """Answer the next requests with these records."""
    mock.clear_requests()
    text = json.dumps({"records": records, "from": 0, "to": len(records) - 1})
    mock.get(API_URL, **({"text": text} | kwargs))


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load the integration."""


@pytest.fixture(autouse=True)
async def _uk_time(hass: HomeAssistant):
    await hass.config.async_set_time_zone("Europe/London")


@pytest.fixture
def home() -> MockConfigEntry:
    """Return a configured place."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={"email": "me@example.com", "location": PLACE},
    )
