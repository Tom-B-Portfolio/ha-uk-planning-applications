"""Tests for the config flow."""

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.uk_planning_applications.const import DOMAIN

from .conftest import PLACE, record, serve

GOOD = {"name": "Home", "email": "me@example.com", "location": PLACE}


async def submit(hass, user_input):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    return await hass.config_entries.flow.async_configure(result["flow_id"], user_input)


async def test_add_place_once(hass, aioclient_mock):
    serve(aioclient_mock, record(1))
    result = await submit(hass, GOOD)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    result = await submit(hass, GOOD)
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("change", "errors"),
    [
        ({"email": "nope"}, {"email": "invalid_email"}),
        ({"email": "a@b.uk\r\nX: y"}, {"email": "invalid_email"}),
        ({"location": {**PLACE, "latitude": 40.0}}, {"location": "outside_uk"}),
        ({"location": {**PLACE, "radius": 9000}}, {"location": "invalid_radius"}),
    ],
)
async def test_errors(hass, change, errors):
    result = await submit(hass, GOOD | change)
    assert result["errors"] == errors
