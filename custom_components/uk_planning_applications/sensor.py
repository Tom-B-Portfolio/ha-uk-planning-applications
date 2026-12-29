"""Counts and the latest application."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PlanningConfigEntry, PlanningCoordinator
from .entity import PlanningEntity
from .model import Application

PARALLEL_UPDATES = 0
MAX_LISTED = 25


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PlanningConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            OpenApplications(coordinator),
            LatestApplication(coordinator),
            LastChecked(coordinator),
        ]
    )


class OpenApplications(PlanningEntity, SensorEntity):
    """How many applications are waiting for a decision."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"applications"})

    def __init__(self, coordinator: PlanningCoordinator) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, "open_applications")

    @property
    def _open(self) -> list[Application]:
        return [item for item in self.coordinator.data if item.is_open]

    @property
    def native_value(self) -> int:
        """Return the count."""
        return len(self._open)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """List the nearest ones."""
        return {
            "applications": [item.as_dict() for item in self._open[:MAX_LISTED]],
            "incomplete": self.coordinator.incomplete,
        }


class LatestApplication(PlanningEntity, SensorEntity):
    """The address of the most recent application."""

    def __init__(self, coordinator: PlanningCoordinator) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, "latest_application")

    @property
    def _latest(self) -> Application | None:
        return max(
            self.coordinator.data,
            key=lambda a: (a.submitted or date.min, a.name),
            default=None,
        )

    @property
    def native_value(self) -> str | None:
        """Return the address, within Home Assistant's length limit."""
        return self._latest.address[:255] if self._latest else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the details."""
        return self._latest.as_dict() if self._latest else None


class LastChecked(PlanningEntity, SensorEntity):
    """When PlanIt last answered."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: PlanningCoordinator) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, "last_checked")

    @property
    def native_value(self) -> datetime | None:
        """Return the time."""
        return self.coordinator.checked
