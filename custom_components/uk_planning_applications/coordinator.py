"""Check one location each night and work out what changed."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any
from zlib import crc32

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_EMAIL,
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LONGITUDE,
    CONF_RADIUS,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .api import PlanItClient, PlanItError
from .const import DOMAIN, NIGHT_MINUTES, NIGHT_START_HOUR, PAGE_SIZE
from .model import Application, find_changes, parse_application

_LOGGER = logging.getLogger(__name__)

_STALE_AFTER = timedelta(hours=36)

type PlanningConfigEntry = ConfigEntry[PlanningCoordinator]

DATA_CLIENT: HassKey[PlanItClient] = HassKey(DOMAIN)


@callback
def async_get_client(hass: HomeAssistant) -> PlanItClient:
    """Return the client shared by every location."""
    if DATA_CLIENT not in hass.data:
        hass.data[DATA_CLIENT] = PlanItClient(async_get_clientsession(hass))
    return hass.data[DATA_CLIENT]


def get_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Return the storage for one location."""
    return Store(hass, 1, f"{DOMAIN}.{entry_id}")


class PlanningCoordinator(DataUpdateCoordinator[list[Application]]):
    """Applications around one location, nearest first."""

    config_entry: PlanningConfigEntry

    def __init__(self, hass: HomeAssistant, entry: PlanningConfigEntry) -> None:
        """Initialise the coordinator."""
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=entry.title, update_interval=None
        )
        self.checked: datetime | None = None
        self.incomplete = False
        self._location = entry.data[CONF_LOCATION]
        self._store = get_store(hass, entry.entry_id)
        self._known: dict[str, str] | None = None
        self._listeners_for_changes: list[Callable[[str, Application], None]] = []
        self._cancel_retry: CALLBACK_TYPE | None = None

    async def _async_setup(self) -> None:
        """Load the last results, so a restart does not cost a request."""
        if saved := await self._store.async_load():
            self._known = saved["known"]
            self.checked = dt_util.parse_datetime(saved["checked"])
            self.incomplete = saved["incomplete"]
            self.data = self._parse(saved["records"])

    async def _async_update_data(self) -> list[Application]:
        fresh = self.checked and dt_util.utcnow() - self.checked < _STALE_AFTER
        if self.data is not None and fresh:
            return self.data
        try:
            return await self._async_fetch()
        except PlanItError as err:
            if self.data is None:
                raise UpdateFailed(str(err)) from err
            self._schedule_retry(err)
            return self.data

    @callback
    def async_start(self) -> None:
        """Check every night, at a time that differs between homes."""
        minute = NIGHT_START_HOUR * 60 + (
            crc32(self.config_entry.entry_id.encode()) % NIGHT_MINUTES
        )
        self.config_entry.async_on_unload(
            async_track_time_change(
                self.hass,
                self._async_nightly,
                hour=minute // 60 % 24,
                minute=minute % 60,
                second=0,
            )
        )
        self.config_entry.async_on_unload(self._stop_retry)

    async def _async_nightly(self, _now: datetime) -> None:
        self._stop_retry()
        try:
            self.async_set_updated_data(await self._async_fetch())
        except PlanItError as err:
            self._schedule_retry(err)

    @callback
    def _schedule_retry(self, err: PlanItError) -> None:
        _LOGGER.info("Keeping the last planning results for %s: %s", self.name, err)
        self._stop_retry()
        self._cancel_retry = async_call_later(
            self.hass, err.retry_after + 1, self._async_retry
        )

    async def _async_retry(self, now: datetime) -> None:
        self._cancel_retry = None
        await self._async_nightly(now)

    @callback
    def _stop_retry(self) -> None:
        if self._cancel_retry:
            self._cancel_retry()
            self._cancel_retry = None

    async def _async_fetch(self) -> list[Application]:
        payload = await async_get_client(self.hass).async_search(
            self.config_entry.data[CONF_EMAIL],
            self._location[CONF_LATITUDE],
            self._location[CONF_LONGITUDE],
            self._location[CONF_RADIUS],
        )
        records = [item for item in payload["records"] if isinstance(item, dict)]
        applications = self._parse(records)

        # The first check is the starting point, not a flood of news.
        changes = [] if self._known is None else find_changes(applications, self._known)
        self._known = {
            **(self._known or {}),
            **{item.name: item.status for item in applications},
        }
        self.checked = dt_util.utcnow()
        self.incomplete = len(records) >= PAGE_SIZE
        await self._store.async_save(
            {
                "checked": self.checked.isoformat(),
                "incomplete": self.incomplete,
                "known": self._known,
                "records": records,
            }
        )
        for kind, item in changes:
            for listener in self._listeners_for_changes:
                listener(kind, item)
        return applications

    def _parse(self, records: list[dict[str, Any]]) -> list[Application]:
        parsed = (
            parse_application(
                record, self._location[CONF_LATITUDE], self._location[CONF_LONGITUDE]
            )
            for record in records
        )
        return sorted(
            (item for item in parsed if item),
            key=lambda a: (a.distance_m is None, a.distance_m or 0, a.name),
        )

    @callback
    def async_listen_for_changes(
        self, listener: Callable[[str, Application], None]
    ) -> CALLBACK_TYPE:
        """Call the listener for each new application or decision."""
        self._listeners_for_changes.append(listener)
        return lambda: self._listeners_for_changes.remove(listener)
