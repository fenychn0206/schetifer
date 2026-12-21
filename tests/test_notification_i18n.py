from __future__ import annotations

from astrbot_plugin_schetifer.models import Range, Server
from astrbot_plugin_schetifer.monitor import MonitorResult
from astrbot_plugin_schetifer.notification_i18n import (
    DEFAULT_NOTIFICATION_LANGUAGE,
    describe_mode,
    format_latency,
    format_status,
    get_text,
    list_separator,
    normalize_notification_language,
    parse_notification_language,
    resolve_notification_language,
)


def make_server(**overrides) -> Server:
    data = {
        "id": "srv",
        "name": "生存服",
        "mode": "ping",
        "host": "mc.example.com",
        "ping_protocol": "tcp",
        "port": 25565,
        "ranges": [],
    }
    data.update(overrides)
    return Server.from_dict(data)


def test_language_normalization_and_resolution() -> None:
    assert parse_notification_language("zh-hk") == "zh-TW"
    assert parse_notification_language("en") == "en-US"
    assert parse_notification_language("zh") == "zh-CN"
    assert parse_notification_language("fr-FR") is None
    assert normalize_notification_language("invalid") == DEFAULT_NOTIFICATION_LANGUAGE
    assert resolve_notification_language("en-US", "") == "en-US"
    assert resolve_notification_language("en-US", "zh-TW") == "zh-TW"
    assert resolve_notification_language("invalid", "invalid") == DEFAULT_NOTIFICATION_LANGUAGE


def test_english_status_and_mode() -> None:
    result = MonitorResult(
        state="online",
        latency_ms=12.34,
        players=3,
        max_players=20,
        map_name="world",
    )
    assert describe_mode(make_server(), "en-US") == "Ping (TCP)"
    assert (
        describe_mode(make_server(mode="gamedig", game="minecraft"), "en-US")
        == "GameDig (minecraft)"
    )
    assert format_status(result, "en-US") == "Players 3/20, Map world, Latency 12.3 ms"
    assert format_latency(12.34) == "12.3 ms"
    assert format_latency(120.0) == "120 ms"
    assert format_latency(None) == ""


def test_traditional_status() -> None:
    result = MonitorResult(
        state="online",
        latency_ms=5.0,
        players=2,
        max_players=10,
        map_name="world",
    )
    assert format_status(result, "zh-TW") == "玩家 2/10、地圖 world、延遲 5.0 ms"
    assert (
        format_status(
            MonitorResult(state="offline", error="x", error_code="tcp_timeout"),
            "zh-TW",
        )
        == "離線（TCP 連線逾時）"
    )


def test_offline_without_error_uses_localized_fallback() -> None:
    assert format_status(MonitorResult(state="offline")) == "离线（无响应）"
    assert format_status(MonitorResult(state="offline"), "en-US") == "Offline (No response)"
    assert format_status(MonitorResult(state="error", error="坏"), "zh-CN") == "探测错误（坏）"


def test_english_error_code_and_separator() -> None:
    assert (
        format_status(
            MonitorResult(state="offline", error="x", error_code="tcp_timeout"),
            "en-US",
        )
        == "Offline (TCP connection timed out)"
    )
    assert list_separator("en-US") == ", "
    assert list_separator("zh-CN") == "、"
    assert get_text("en-US", "views.servers.probe.players", players=1, max=2) == "Players 1/2"


def test_range_descriptions_follow_language() -> None:
    daily = Range.from_dict({"start": "04:00", "end": "05:00"})
    weekly = Range.from_dict(
        {
            "start": "23:00",
            "end": "01:00",
            "frequency": "weekly",
            "days": [0, 2],
        }
    )
    assert daily.describe("en-US") == "Daily 04:00–05:00"
    assert weekly.describe("en-US") == "Weekly (Mon, Wed) 23:00–01:00 (overnight)"
    assert weekly.describe("zh-TW") == "每星期（星期一、星期三） 23:00–01:00（跨午夜）"
