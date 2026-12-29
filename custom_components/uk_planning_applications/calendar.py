"""A calendar of comment deadlines."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import PlanningConfigEntry, PlanningCoordinator
from .entity import PlanningEntity
from .model import Application, day_after

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PlanningConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the calendar."""
    async_add_entities([CommentDeadlines(entry.runtime_data)])


class CommentDeadlines(PlanningEntity, CalendarEntity):
    """The last day to comment on each undecided application."""

    def __init__(self, coordinator: PlanningCoordinator) -> None:
        """Initialise the calendar."""
        super().__init__(coordinator, "comment_deadlines")

    @property
    def _events(self) -> list[CalendarEvent]:
        return sorted(
            (
                _to_event(item)
                for item in self.coordinator.data
                if item.is_open and item.comments_close
            ),
            key=lambda event: event.start,
        )

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next deadline."""
        today = dt_util.now().date()
        return next((event for event in self._events if event.end > today), None)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return the deadlines between two times."""
        return [
            event
            for event in self._events
            if event.start_datetime_local < end_date
            and event.end_datetime_local > start_date
        ]


def _to_event(item: Application) -> CalendarEvent:
    return CalendarEvent(
        summary=f"Comments close: {item.address}",
        start=item.comments_close,
        end=day_after(item.comments_close),
        description="\n".join(
            filter(None, [item.description, f"Reference: {item.reference}", item.url])
        ),
        location=item.address,
        uid=item.name,
    )
