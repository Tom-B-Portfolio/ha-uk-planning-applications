"""UK Planning Applications: what is being proposed near you."""

from __future__ import annotations

from datetime import datetime

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change

from .coordinator import PlanningConfigEntry, PlanningCoordinator, get_store

PLATFORMS = [Platform.CALENDAR, Platform.EVENT, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: PlanningConfigEntry) -> bool:
    """Set up one location."""
    coordinator = PlanningCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.async_start()

    @callback
    def _new_day(_now: datetime) -> None:
        coordinator.async_update_listeners()

    entry.async_on_unload(
        async_track_time_change(hass, _new_day, hour=0, minute=0, second=1)
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PlanningConfigEntry) -> bool:
    """Unload one location."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: PlanningConfigEntry) -> None:
    """Delete the saved results along with the location."""
    await get_store(hass, entry.entry_id).async_remove()
