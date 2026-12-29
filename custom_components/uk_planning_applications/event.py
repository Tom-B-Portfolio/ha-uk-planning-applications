"""News about planning applications, for automations."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PlanningConfigEntry, PlanningCoordinator
from .entity import PlanningEntity
from .model import EVENT_DECISION, EVENT_NEW, Application

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PlanningConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the event entity."""
    async_add_entities([PlanningNews(entry.runtime_data)])


class PlanningNews(PlanningEntity, EventEntity):
    """Fires once for each new application and each decision."""

    _attr_event_types = [EVENT_NEW, EVENT_DECISION]

    def __init__(self, coordinator: PlanningCoordinator) -> None:
        """Initialise the entity."""
        super().__init__(coordinator, "news")

    async def async_added_to_hass(self) -> None:
        """Start listening."""
        await super().async_added_to_hass()
        self.async_on_remove(self.coordinator.async_listen_for_changes(self._announce))

    @callback
    def _announce(self, kind: str, application: Application) -> None:
        self._trigger_event(kind, application.as_dict())
        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Ignore ordinary updates; only news changes this entity."""
