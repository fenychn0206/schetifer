from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from astrbot_plugin_schetifer.engine import EVENT_DOWN, EVENT_RECOVERY, MonitorEngine
from astrbot_plugin_schetifer.models import Server
from astrbot_plugin_schetifer.monitor import MonitorResult
from astrbot_plugin_schetifer.settings import Settings
from astrbot_plugin_schetifer.store import ServerState

TZ = ZoneInfo("Asia/Shanghai")
INSIDE = datetime(2026, 12, 21, 4, 30, tzinfo=TZ)
OUTSIDE = datetime(2026, 12, 21, 6, 0, tzinfo=TZ)


def make_server(**overrides) -> Server:
    data = {
        "id": "srv",
        "name": "生存服",
        "mode": "ping",
        "host": "mc.example.com",
        "ping_protocol": "tcp",
        "port": 25565,
        "ranges": [{"id": "r1", "start": "04:00", "end": "05:00"}],
    }
    data.update(overrides)
    return Server.from_dict(data)


def make_engine(**setting_overrides) -> tuple[MonitorEngine, Server]:
    settings = Settings.from_config({"failure_threshold": 1, **setting_overrides})
    server = make_server()
    return MonitorEngine(settings, [server]), server


OFFLINE = MonitorResult(state="offline", error="timeout")
ONLINE = MonitorResult(state="online", latency_ms=4.0, players=2, max_players=10)
ERROR = MonitorResult(state="error", error="bad config")


def test_probe_due_only_inside_schedule() -> None:
    engine, server = make_engine()
    assert engine.is_probe_due(server, INSIDE, monotonic=0, force=True) is True
    assert engine.is_probe_due(server, OUTSIDE, monotonic=0, force=True) is False

    engine.mark_probed(server.id, 100)
    assert engine.is_probe_due(server, INSIDE, monotonic=105) is False
    assert engine.is_probe_due(server, INSIDE, monotonic=110) is True


def test_disabled_server_never_due() -> None:
    settings = Settings.from_config({})
    server = make_server(enabled=False)
    engine = MonitorEngine(settings, [server])
    assert engine.is_probe_due(server, INSIDE, 0, force=True) is False


def test_offline_inside_schedule_notifies_once() -> None:
    engine, server = make_engine()
    events = engine.process_result(server, OFFLINE, INSIDE)
    assert [event.kind for event in events] == [EVENT_DOWN]
    assert events[0].active_range == "每天 04:00–05:00"
    state = engine.states[server.id]
    assert state.outage is True
    assert state.failures == 1

    assert engine.process_result(server, OFFLINE, INSIDE) == []
    assert engine.states[server.id].outage is True


def test_offline_outside_schedule_does_not_notify() -> None:
    engine, server = make_engine()
    assert engine.process_result(server, OFFLINE, OUTSIDE) == []
    state = engine.states[server.id]
    assert state.outage is False
    assert state.failures == 0


def test_recovery_notifies_and_resets() -> None:
    engine, server = make_engine()
    engine.process_result(server, OFFLINE, INSIDE)
    events = engine.process_result(server, ONLINE, OUTSIDE)
    assert [event.kind for event in events] == [EVENT_RECOVERY]
    state = engine.states[server.id]
    assert state.outage is False
    assert state.failures == 0
    assert state.recovery_notified_at is not None
    # Another online result must not emit another recovery notice.
    assert engine.process_result(server, ONLINE, OUTSIDE) == []


def test_probe_continues_outside_schedule_while_outage() -> None:
    engine, server = make_engine()
    engine.process_result(server, OFFLINE, INSIDE)
    engine.mark_probed(server.id, 0)
    assert engine.is_probe_due(server, OUTSIDE, monotonic=10) is True


def test_failure_threshold() -> None:
    engine, server = make_engine(failure_threshold=2)
    assert engine.process_result(server, OFFLINE, INSIDE) == []
    assert engine.states[server.id].failures == 1
    events = engine.process_result(server, OFFLINE, INSIDE)
    assert [event.kind for event in events] == [EVENT_DOWN]


def test_error_result_does_not_count_or_reset() -> None:
    engine, server = make_engine()
    assert engine.process_result(server, ERROR, INSIDE) == []
    assert engine.states[server.id].failures == 0

    engine.process_result(server, OFFLINE, INSIDE)
    assert engine.process_result(server, ERROR, INSIDE) == []
    state = engine.states[server.id]
    assert state.outage is True
    assert state.last_result == "error"
    assert state.last_error == "bad config"


def test_notifications_can_be_disabled() -> None:
    engine, server = make_engine(notify_on_down=False)
    assert engine.process_result(server, OFFLINE, INSIDE) == []
    assert engine.states[server.id].outage is False

    engine, server = make_engine(notify_on_recovery=False)
    engine.process_result(server, OFFLINE, INSIDE)
    assert engine.process_result(server, ONLINE, OUTSIDE) == []
    assert engine.states[server.id].outage is False


def test_set_servers_prunes_state() -> None:
    settings = Settings.from_config({})
    server = make_server()
    engine = MonitorEngine(
        settings, [server], {"srv": ServerState(outage=True), "gone": ServerState()}
    )
    engine.mark_probed("srv", 1)
    engine.mark_probed("gone", 1)
    engine.set_servers([])
    assert engine.states == {}
    assert engine._last_probe == {}


def test_restored_outage_continues_probing_outside_schedule() -> None:
    settings = Settings.from_config({})
    server = make_server()
    engine = MonitorEngine(settings, [server], {"srv": ServerState(outage=True)})
    assert engine.is_probe_due(server, OUTSIDE, 0, force=True) is True
    events = engine.process_result(server, ONLINE, OUTSIDE)
    assert [event.kind for event in events] == [EVENT_RECOVERY]


def test_error_code_is_persisted_in_state() -> None:
    engine, server = make_engine()
    result = MonitorResult(state="error", error="bad config", error_code="gamedig_config")
    engine.process_result(server, result, INSIDE)
    state = engine.states[server.id]
    assert state.last_error_code == "gamedig_config"
    assert state.last_result == "error"
    # A later offline result replaces the error code with its own.
    offline = MonitorResult(state="offline", error="timeout", error_code="tcp_timeout")
    engine.process_result(server, offline, INSIDE)
    assert engine.states[server.id].last_error_code == "tcp_timeout"


def test_active_range_uses_notification_language() -> None:
    weekly = [{"id": "r1", "start": "04:00", "end": "05:00", "frequency": "weekly", "days": [0]}]
    settings = Settings.from_config({"failure_threshold": 1, "notification_language": "en-US"})
    server = make_server(ranges=weekly)
    engine = MonitorEngine(settings, [server])
    events = engine.process_result(server, OFFLINE, INSIDE)
    assert [event.kind for event in events] == [EVENT_DOWN]
    assert events[0].active_range == "Weekly (Mon) 04:00–05:00"

    server_override = make_server(notification_language="zh-TW", ranges=weekly)
    engine = MonitorEngine(settings, [server_override])
    events = engine.process_result(server_override, OFFLINE, INSIDE)
    assert [event.kind for event in events] == [EVENT_DOWN]
    assert events[0].active_range == "每星期（星期一） 04:00–05:00"
