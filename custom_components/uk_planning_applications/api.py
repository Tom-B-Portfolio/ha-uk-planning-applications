"""A small, polite client for UK PlanIt."""

from __future__ import annotations

import asyncio
import json
from time import monotonic
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import (
    API_URL,
    FIELDS,
    LOOKBACK_DAYS,
    MIN_REQUEST_GAP,
    PAGE_SIZE,
    RETRY_AFTER_FAILURE,
    USER_AGENT,
)


class PlanItError(Exception):
    """A request failed, or it is too soon to make one."""

    def __init__(self, message: str, retry_after: float = RETRY_AFTER_FAILURE) -> None:
        """Remember how long to wait before trying again."""
        super().__init__(message)
        self.retry_after = retry_after


class PlanItClient:
    """Share one request allowance between every location."""

    def __init__(self, session: ClientSession) -> None:
        """Initialise the client."""
        self._session = session
        self._lock = asyncio.Lock()
        self._next_allowed = 0.0

    async def async_search(
        self, email: str, latitude: float, longitude: float, radius_m: float
    ) -> dict[str, Any]:
        """Return recent applications around a point.

        Never queues: callers get a PlanItError saying how long to wait.
        """
        async with self._lock:
            wait = self._next_allowed - monotonic()
            if wait > 0:
                raise PlanItError("Waiting between requests to PlanIt", wait)
            self._next_allowed = monotonic() + MIN_REQUEST_GAP
            try:
                return await self._async_request(email, latitude, longitude, radius_m)
            except PlanItError as err:
                self._next_allowed = monotonic() + err.retry_after
                raise

    async def _async_request(
        self, email: str, latitude: float, longitude: float, radius_m: float
    ) -> dict[str, Any]:
        params = {
            "lat": f"{latitude:.5f}",
            "lng": f"{longitude:.5f}",
            "krad": f"{radius_m / 1000:.3f}",
            "recent": str(LOOKBACK_DAYS),
            "pg_sz": str(PAGE_SIZE),
            "select": ",".join(FIELDS),
            "sort": "-start_date",
            "compress": "on",
        }
        try:
            async with self._session.get(
                API_URL,
                params=params,
                headers={"User-Agent": USER_AGENT.format(email=email)},
                timeout=ClientTimeout(total=60),
            ) as response:
                if response.status != 200:
                    raise PlanItError(
                        f"PlanIt answered with status {response.status}",
                        _retry_after(response.headers.get("Retry-After")),
                    )
                payload = json.loads(await response.text())
        except (ClientError, TimeoutError, ValueError) as err:
            raise PlanItError(f"Could not read from PlanIt: {err!r}") from err
        if not isinstance(payload, dict) or not isinstance(
            payload.get("records"), list
        ):
            raise PlanItError("PlanIt sent an answer in an unexpected format")
        return payload


def _retry_after(value: str | None) -> float:
    try:
        seconds = float(value or "")
    except ValueError:
        return RETRY_AFTER_FAILURE
    return min(max(seconds, MIN_REQUEST_GAP), 86400)
