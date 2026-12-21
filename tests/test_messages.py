from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from astrbot_plugin_schetifer.messages import (
    build_values,
    describe_mode,
    format_status,
    render_down_message,
    render_recovery_message,
)
from astrbot_plugin_schetifer.models import DEFAULT_DOWN_MESSAGE, DEFAULT_RECOVERY_MESSAGE, Server
from astrbot_plugin_schetifer.monitor import MonitorResult

TZ = ZoneInfo("Asia/Shanghai")
NOW = datetime(2026, 12, 21, 4, 0, 5, tzinfo=TZ)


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


def test_format_status_online() -> None:
    result = MonitorResult(
        state="online",
        latency_ms=12.34,
        players=3,
        max_players=20,
        map_name="world",
    )
    assert format_status(result) == "玩家 3/20、地图 world、延迟 12.3 ms"


def test_format_status_offline_and_error() -> None:
    assert format_status(MonitorResult(state="offline", error="连接超时")) == "离线（连接超时）"
    assert format_status(MonitorResult(state="error", error="坏了")) == "探测错误（坏了）"


def test_describe_mode() -> None:
    assert describe_mode(make_server()) == "Ping（TCP）"
    assert describe_mode(make_server(ping_protocol="icmp")) == "Ping（ICMP）"
    assert describe_mode(make_server(mode="gamedig", game="minecraft")) == "GameDig（minecraft）"


def test_build_values() -> None:
    values = build_values(
        server=make_server(),
        result=MonitorResult(state="online", latency_ms=5.0, players=2, max_players=10),
        now=NOW,
        active_range="每天 04:00–05:00",
    )
    assert values["server"] == "生存服"
    assert values["time"] == "2026-12-21 04:00:05"
    assert values["range"] == "每天 04:00–05:00"
    assert values["port"] == "25565"
    assert values["players"] == "2"
    assert values["latency"] == "5.0 ms"


def test_render_down_message_default() -> None:
    message = render_down_message(
        server=make_server(),
        result=MonitorResult(state="offline", error="TCP 连接失败"),
        now=NOW,
        active_range="每天 04:00–05:00",
    )
    assert "生存服" in message
    assert "每天 04:00–05:00" in message
    assert "离线（TCP 连接失败）" in message
    assert DEFAULT_DOWN_MESSAGE.splitlines()[0].replace("{server}", "生存服") in message


def test_render_recovery_message_default() -> None:
    message = render_recovery_message(
        server=make_server(),
        result=MonitorResult(state="online", latency_ms=8.0, players=1, max_players=10),
        now=NOW,
    )
    assert "生存服" in message
    assert "已恢复上线" in message
    assert "玩家 1/10" in message
    assert DEFAULT_RECOVERY_MESSAGE.splitlines()[0].replace("{server}", "生存服") in message


def test_unknown_placeholder_is_empty() -> None:
    server = make_server(down_message="hello {server} {unknown}")
    message = render_down_message(
        server=server,
        result=MonitorResult(state="offline"),
        now=NOW,
        active_range="",
    )
    assert message == "hello 生存服 "


def test_malformed_template_falls_back_to_default() -> None:
    server = make_server(down_message="oops {server")
    message = render_down_message(
        server=server,
        result=MonitorResult(state="offline"),
        now=NOW,
        active_range="",
    )
    assert "生存服" in message
    assert "开始重启" in message


def test_per_server_override() -> None:
    server = make_server(recovery_message="back: {server} ({players})")
    message = render_recovery_message(
        server=server,
        result=MonitorResult(state="online", players=7),
        now=NOW,
    )
    assert message == "back: 生存服 (7)"


def test_build_values_and_render_follow_notification_language() -> None:
    server = make_server(down_message="状态：{status}\n错误：{error}\n模式：{mode}")
    result = MonitorResult(state="offline", error="TCP 连接超时", error_code="tcp_timeout")
    values = build_values(
        server=server,
        result=result,
        now=NOW,
        active_range="Daily 04:00–05:00",
        language="en-US",
    )
    assert values["status"] == "Offline (TCP connection timed out)"
    assert values["error"] == "TCP connection timed out"
    assert values["mode"] == "Ping (TCP)"
    message = render_down_message(
        server=server,
        result=result,
        now=NOW,
        active_range="Daily 04:00–05:00",
        language="en-US",
    )
    assert "Offline (TCP connection timed out)" in message
    assert "Ping (TCP)" in message
