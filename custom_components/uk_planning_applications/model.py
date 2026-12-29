"""Planning application logic. Deliberately free of Home Assistant imports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from math import asin, cos, radians, sin, sqrt
from typing import Any

EVENT_NEW = "new_application"
EVENT_DECISION = "decision"

DECISIONS = {"Permitted", "Conditions", "Rejected", "Withdrawn"}


@dataclass(frozen=True, slots=True)
class Application:
    """One planning application."""

    name: str
    reference: str
    address: str
    description: str
    status: str
    type: str | None
    size: str | None
    submitted: date | None
    decided: date | None
    comments_close: date | None
    distance_m: int | None
    url: str | None

    @property
    def is_open(self) -> bool:
        """Return whether the council has still to decide."""
        return self.status not in DECISIONS

    def as_dict(self) -> dict[str, Any]:
        """Return the details for attributes and events."""
        return {
            "reference": self.reference,
            "address": self.address,
            "description": self.description,
            "status": self.status,
            "type": self.type,
            "size": self.size,
            "submitted": _iso(self.submitted),
            "decided": _iso(self.decided),
            "comments_close": _iso(self.comments_close),
            "distance_m": self.distance_m,
            "url": self.url,
        }


def parse_application(
    record: dict[str, Any], latitude: float, longitude: float
) -> Application | None:
    """Read one PlanIt record, or return None if it has no name."""
    if not (name := _text(record.get("name"))):
        return None
    return Application(
        name=name,
        reference=_text(record.get("uid")) or name,
        address=_text(record.get("address")) or "Address not given",
        description=_text(record.get("description")) or "No description",
        status=_text(record.get("app_state")) or "Undecided",
        type=_text(record.get("app_type")),
        size=_text(record.get("app_size")),
        submitted=_date(record.get("start_date")),
        decided=_date(record.get("decided_date")),
        comments_close=_date(record.get("consulted_date")),
        distance_m=_distance(
            latitude, longitude, record.get("location_y"), record.get("location_x")
        ),
        url=_web_link(record.get("url")) or _web_link(record.get("link")),
    )


def find_changes(
    applications: list[Application], known: dict[str, str]
) -> list[tuple[str, Application]]:
    """Return what is new since the statuses in known, oldest first."""
    changes = []
    for item in sorted(applications, key=lambda a: a.submitted or date.min):
        if item.name not in known:
            changes.append((EVENT_NEW, item))
        elif not item.is_open and known[item.name] not in DECISIONS:
            changes.append((EVENT_DECISION, item))
    return changes


def _text(value: Any) -> str | None:
    return " ".join(str(value).split()) or None if value is not None else None


def _date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _web_link(value: Any) -> str | None:
    text = _text(value)
    return text if text and text.startswith(("https://", "http://")) else None


def _distance(lat1: float, lng1: float, lat2: Any, lng2: Any) -> int | None:
    """Return metres between two points, to the nearest 10 m."""
    try:
        lat2, lng2 = float(lat2), float(lng2)
    except (TypeError, ValueError):
        return None
    a = (
        sin(radians(lat2 - lat1) / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(radians(lng2 - lng1) / 2) ** 2
    )
    return round(2 * 6371000 * asin(sqrt(a)), -1)


def day_after(day: date) -> date:
    """Return the next day, for all-day calendar events."""
    return day + timedelta(days=1)
