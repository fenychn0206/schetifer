from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from astrbot_plugin_schetifer.models import Server
from astrbot_plugin_schetifer.schedule import (
    active_ranges,
    format_datetime,
    is_in_schedule,
    next_window_start,
)

TZ = ZoneInfo("Asia/Shanghai")


def at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=TZ)


def server(*ranges) -> Server:
    return Server.from_dict(
        {
            "id": "srv",
            "name": "测试服",
            "host": "example.com",
            "port": 25565,
            "mode": "gamedig",
            "game": "minecraft",
            "ranges": list(ranges),
        }
    )


def test_active_ranges_only_returns_enabled_ranges() -> None:
    current = server(
        {"id": "a", "start": "04:00", "end": "05:00"},
        {"id": "b", "start": "04:00", "end": "05:00", "enabled": False},
    )
    ranges = active_ranges(current, at(21, 4, 30))
    assert [item.id for item in ranges] == ["a"]
    assert is_in_schedule(current, at(21, 4, 30)) is True
    assert is_in_schedule(current, at(21, 6, 0)) is False


def test_next_window_start_ignores_disabled_ranges() -> None:
    current = server(
        {"id": "a", "start": "10:00", "end": "11:00", "enabled": False},
        {"id": "b", "start": "06:00", "end": "07:00"},
    )
    assert next_window_start(current, at(21, 4, 0)) == at(21, 6, 0)
    assert next_window_start(server(), at(21, 4, 0)) is None


def test_format_datetime() -> None:
    assert format_datetime(at(21, 4, 5)) == "2026-12-21 04:05:00"
