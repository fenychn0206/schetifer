from __future__ import annotations

import json

import pytest

from astrbot_plugin_schetifer.models import Server
from astrbot_plugin_schetifer.store import (
    ServerState,
    ServerStore,
    SettingsStore,
    StateStore,
)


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


def test_server_store_round_trip(tmp_path) -> None:
    store = ServerStore(tmp_path / "servers.json")
    assert store.load() == []
    servers = [make_server(), make_server(id="srv2", name="创世服", port=25566)]
    store.save(servers)
    loaded = store.load()
    assert [item.to_dict() for item in loaded] == [item.to_dict() for item in servers]


def test_server_store_quarantines_corrupt_file(tmp_path) -> None:
    path = tmp_path / "servers.json"
    path.write_text("{not json", encoding="utf-8")
    store = ServerStore(path)
    assert store.load() == []
    assert not path.exists()
    backups = list(tmp_path.glob("servers.json.corrupt-*"))
    assert len(backups) == 1


def test_server_store_logs_invalid_entries(tmp_path, caplog) -> None:
    path = tmp_path / "servers.json"
    path.write_text(
        json.dumps([make_server().to_dict(), {"name": "坏的"}]),
        encoding="utf-8",
    )
    with caplog.at_level("WARNING"):
        loaded = ServerStore(path).load()
    assert len(loaded) == 1
    assert any("第 2 个服务器" in record.message for record in caplog.records)


def test_server_store_rejects_invalid_save(tmp_path) -> None:
    store = ServerStore(tmp_path / "servers.json")
    bad = make_server()
    bad.name = ""
    with pytest.raises(ValueError):
        store.save([bad])
    assert not store.exists()


def test_state_store_round_trip(tmp_path) -> None:
    store = StateStore(tmp_path / "state.json")
    states = {
        "srv": ServerState(
            failures=2,
            outage=True,
            outage_started_at="2026-12-21T04:00:00+08:00",
            last_probe_at="2026-12-21T04:00:10+08:00",
            last_result="offline",
            last_error="timeout",
            last_error_code="tcp_timeout",
        )
    }
    store.save(states)
    loaded = store.load()
    assert loaded == states


def test_state_store_tolerates_bad_shapes(tmp_path) -> None:
    store = StateStore(tmp_path / "state.json")
    store.path.write_text(json.dumps(["nope"]), encoding="utf-8")
    assert store.load() == {}

    store.path.write_text(
        json.dumps({"srv": {"failures": "oops", "outage": 1, "extra": 1}}),
        encoding="utf-8",
    )
    loaded = store.load()
    assert loaded["srv"].failures == 0
    assert loaded["srv"].outage is True


def test_state_store_quarantines_corrupt_file(tmp_path) -> None:
    path = tmp_path / "state.json"
    path.write_text("null null", encoding="utf-8")
    assert StateStore(path).load() == {}
    assert list(tmp_path.glob("state.json.corrupt-*"))


def test_settings_store_round_trip(tmp_path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    assert store.load() is None
    payload = {
        "target_groups": ["a:GroupMessage:1"],
        "timezone": "Asia/Hong_Kong",
        "probe_interval": 20,
        "probe_timeout": 9,
        "failure_threshold": 3,
        "notify_on_down": False,
        "notify_on_recovery": True,
        "down_message": "离线 {server}",
        "recovery_message": "恢复 {server}",
    }
    store.save(payload)
    assert store.load() == payload


def test_settings_store_quarantines_corrupt_file(tmp_path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{not json", encoding="utf-8")
    assert SettingsStore(path).load() is None
    assert not path.exists()
    assert list(tmp_path.glob("settings.json.corrupt-*"))

    path.write_text(json.dumps(["nope"]), encoding="utf-8")
    assert SettingsStore(path).load() is None
    assert list(tmp_path.glob("settings.json.corrupt-*"))
