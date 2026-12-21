from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from astrbot_plugin_schetifer.models import (
    FREQUENCY_DAILY,
    FREQUENCY_WEEKDAYS,
    FREQUENCY_WEEKENDS,
    FREQUENCY_WEEKLY,
    MODE_GAMEDIG,
    MODE_PING,
    PING_PROTOCOL_TCP,
    Range,
    Server,
    ValidationError,
    validate_servers_payload,
)

TZ = ZoneInfo("Asia/Shanghai")


def at(day: int, hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, second, tzinfo=TZ)


def test_normalize_hhmm_accepts_single_digit_hour() -> None:
    assert Range.from_dict({"start": "4:05", "end": "05:00"}).start == "04:05"


@pytest.mark.parametrize("value", ["24:00", "04:60", "4am", "04:5", "", 405])
def test_normalize_hhmm_rejects_invalid_values(value) -> None:
    with pytest.raises(ValidationError):
        Range.from_dict({"start": value, "end": "05:00"})


def test_daily_range_is_active_inside_window() -> None:
    current = Range.from_dict({"start": "04:00", "end": "05:00", "frequency": FREQUENCY_DAILY})
    assert current.is_active(at(20, 4, 0)) is True
    assert current.is_active(at(20, 4, 30)) is True
    assert current.is_active(at(20, 5, 0)) is False
    assert current.is_active(at(20, 3, 59, 59)) is False


def test_weekday_frequencies() -> None:
    weekdays = Range.from_dict({"start": "04:00", "end": "05:00", "frequency": FREQUENCY_WEEKDAYS})
    weekend = Range.from_dict({"start": "04:00", "end": "05:00", "frequency": FREQUENCY_WEEKENDS})
    saturday = at(19, 4, 30)  # 2026-12-19 is Saturday
    monday = at(21, 4, 30)
    assert weekdays.is_active(monday) is True
    assert weekdays.is_active(saturday) is False
    assert weekend.is_active(saturday) is True
    assert weekend.is_active(monday) is False


def test_weekly_range_uses_selected_days() -> None:
    current = Range.from_dict(
        {
            "start": "04:00",
            "end": "05:00",
            "frequency": FREQUENCY_WEEKLY,
            "days": [2, 0],  # Wednesday + Monday
        }
    )
    assert current.days == [0, 2]
    assert current.is_active(at(21, 4, 10)) is True  # Monday
    assert current.is_active(at(22, 4, 10)) is False  # Tuesday
    assert current.is_active(at(23, 4, 10)) is True  # Wednesday


def test_weekly_requires_a_day() -> None:
    with pytest.raises(ValidationError, match="至少需要选择"):
        Range.from_dict({"frequency": FREQUENCY_WEEKLY})


def test_overnight_range_uses_start_weekday() -> None:
    current = Range.from_dict(
        {
            "start": "23:00",
            "end": "01:00",
            "frequency": FREQUENCY_WEEKLY,
            "days": [0],  # Monday night into Tuesday
        }
    )
    assert current.is_active(at(21, 23, 30)) is True  # Monday
    assert current.is_active(at(22, 0, 30)) is True  # Tuesday early morning
    assert current.is_active(at(22, 23, 30)) is False  # Tuesday night
    assert current.is_active(at(21, 22, 30)) is False


def test_full_day_range_when_start_equals_end() -> None:
    current = Range.from_dict({"start": "04:00", "end": "04:00"})
    assert current.is_active(at(21, 4, 0)) is True
    assert current.is_active(at(21, 3, 59)) is True
    assert current.is_active(at(21, 4, 1)) is True


def test_next_start() -> None:
    current = Range.from_dict({"start": "04:00", "end": "05:00"})
    now = at(21, 3, 0)
    assert current.next_start(now) == at(21, 4, 0)
    assert current.next_start(at(21, 4, 0)) == at(22, 4, 0)


def test_range_describe() -> None:
    daily = Range.from_dict({"start": "04:00", "end": "05:00"})
    weekly = Range.from_dict(
        {
            "start": "23:00",
            "end": "01:00",
            "frequency": FREQUENCY_WEEKLY,
            "days": [0, 2],
        }
    )
    assert daily.describe() == "每天 04:00–05:00"
    assert weekly.describe() == "每周（周一、周三） 23:00–01:00（跨午夜）"


def make_server(**overrides) -> dict:
    data = {
        "id": "srv1",
        "name": "生存服",
        "mode": MODE_PING,
        "host": "mc.example.com",
        "ping_protocol": "icmp",
        "ranges": [
            {"id": "r1", "start": "04:00", "end": "05:00", "frequency": "daily"},
            {"id": "r2", "start": "23:00", "end": "01:00", "frequency": "weekly", "days": [5]},
        ],
    }
    data.update(overrides)
    return data


def test_server_from_dict_and_round_trip() -> None:
    server = Server.from_dict(make_server())
    assert server.id == "srv1"
    assert server.name == "生存服"
    assert len(server.ranges) == 2
    restored = Server.from_dict(server.to_dict())
    assert restored.to_dict() == server.to_dict()


def test_server_notification_language() -> None:
    server = Server.from_dict(make_server(notification_language="zh-HK"))
    assert server.notification_language == "zh-TW"
    assert Server.from_dict(server.to_dict()).notification_language == "zh-TW"
    assert Server.from_dict(make_server()).notification_language == ""
    with pytest.raises(ValidationError, match="通知语言"):
        Server.from_dict(make_server(notification_language="fr-FR"))


def test_server_validation_requires_fields() -> None:
    with pytest.raises(ValidationError, match="名称"):
        Server.from_dict(make_server(name="  "))
    with pytest.raises(ValidationError, match="主机"):
        Server.from_dict(make_server(host=""))
    with pytest.raises(ValidationError, match="端口"):
        Server.from_dict(make_server(mode=MODE_GAMEDIG, game="minecraft", port=None))
    with pytest.raises(ValidationError, match="游戏类型"):
        Server.from_dict(make_server(mode=MODE_GAMEDIG, game="", port=25565))
    with pytest.raises(ValidationError, match="端口"):
        Server.from_dict(make_server(ping_protocol=PING_PROTOCOL_TCP, port=None))


def test_validate_servers_payload_collects_errors() -> None:
    servers, errors = validate_servers_payload(
        [make_server(), {"name": "坏掉的"}, make_server(id="srv2")]
    )
    assert len(servers) == 2
    assert errors and "第 2 个服务器" in errors[0]


def test_validate_servers_payload_rejects_non_list() -> None:
    servers, errors = validate_servers_payload({"name": "x"})
    assert servers == []
    assert errors == ["服务器数据必须是数组"]


def test_validate_servers_payload_generates_unique_range_ids() -> None:
    data = make_server(
        ranges=[
            {"id": "dup", "start": "04:00", "end": "05:00"},
            {"id": "dup", "start": "06:00", "end": "07:00"},
        ]
    )
    servers, errors = validate_servers_payload([data])
    assert errors == []
    assert servers[0].ranges[0].id != servers[0].ranges[1].id
