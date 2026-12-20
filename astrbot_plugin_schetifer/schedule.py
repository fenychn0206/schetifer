"""Helpers for evaluating schedule ranges."""

from __future__ import annotations

from datetime import datetime

from .models import Range, Server


def active_ranges(server: Server, now: datetime) -> list[Range]:
    """Return every enabled range of ``server`` active at ``now``."""
    return [current for current in server.ranges if current.enabled and current.is_active(now)]


def is_in_schedule(server: Server, now: datetime) -> bool:
    """Return whether any enabled range of ``server`` is active at ``now``."""
    return bool(active_ranges(server, now))


def describe_active_ranges(server: Server, now: datetime) -> str:
    """Describe the currently active ranges, or an empty string."""
    ranges = active_ranges(server, now)
    return "、".join(current.describe() for current in ranges)


def next_window_start(server: Server, now: datetime) -> datetime | None:
    """Return the next schedule start for ``server``, if it has one."""
    candidates = [current.next_start(now) for current in server.ranges if current.enabled]
    if not candidates:
        return None
    return min(candidates)


def format_datetime(now: datetime) -> str:
    """Format a timezone-aware datetime for notifications."""
    return now.strftime("%Y-%m-%d %H:%M:%S")
