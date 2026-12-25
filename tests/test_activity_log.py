from __future__ import annotations

import json

from astrbot_plugin_schetifer.activity_log import (
    LOG_EVENT_NOTIFICATION_SENT,
    LOG_EVENT_SERVER_ONLINE,
    LOG_LEVEL_INFO,
    ActivityLog,
)


def test_activity_log_records_and_persists_newest_first(tmp_path) -> None:
    path = tmp_path / "logs.json"
    log = ActivityLog(path)
    assert log.recent() == []

    first = log.record(
        LOG_LEVEL_INFO,
        LOG_EVENT_SERVER_ONLINE,
        server_id="srv",
        server_name="生存服",
    )
    log.record(
        LOG_LEVEL_INFO,
        LOG_EVENT_NOTIFICATION_SENT,
        server_id="srv",
        server_name="生存服",
        target_umo="test:GroupMessage:123",
        params={"kind": "down"},
    )

    assert first.timestamp.endswith("+00:00")
    assert [entry.event for entry in log.recent()] == [
        LOG_EVENT_NOTIFICATION_SENT,
        LOG_EVENT_SERVER_ONLINE,
    ]
    assert log.total == 2
    assert log.recent(1)[0].event == LOG_EVENT_NOTIFICATION_SENT
    assert log.recent(0) == []

    reloaded = ActivityLog(path)
    entries = reloaded.entries()
    assert [entry.event for entry in entries] == [
        LOG_EVENT_SERVER_ONLINE,
        LOG_EVENT_NOTIFICATION_SENT,
    ]
    assert entries[-1].target_umo == "test:GroupMessage:123"
    assert entries[-1].params == {"kind": "down"}


def test_activity_log_keeps_only_the_newest_entries(tmp_path) -> None:
    path = tmp_path / "logs.json"
    log = ActivityLog(path, max_entries=2)
    for index in range(5):
        log.record(LOG_LEVEL_INFO, LOG_EVENT_SERVER_ONLINE, params={"index": index})

    assert log.total == 2
    assert [entry.params["index"] for entry in log.entries()] == [3, 4]
    assert [entry.params["index"] for entry in ActivityLog(path, max_entries=2).recent()] == [
        4,
        3,
    ]


def test_activity_log_normalizes_fields_and_params(tmp_path) -> None:
    log = ActivityLog(tmp_path / "logs.json")
    long_text = "错" * 1200
    params = {"error": long_text, "count": 3, "ok": True, "empty": None}
    params.update({f"extra{index}": index for index in range(30)})
    entry = log.record(
        "not-a-level",
        "",
        server_id="  srv  ",
        server_name="   ",
        target_umo="",
        params=params,
    )

    assert entry.level == LOG_LEVEL_INFO
    assert entry.event == "unknown"
    assert entry.server_id == "srv"
    assert entry.server_name is None
    assert entry.target_umo is None
    assert len(entry.params) == 20
    assert entry.params["count"] == 3
    assert entry.params["ok"] is True
    assert "empty" not in entry.params
    assert len(entry.params["error"]) == 1000
    assert entry.params["error"].endswith("…")


def test_activity_log_loads_defensive_entries(tmp_path) -> None:
    path = tmp_path / "logs.json"
    path.write_text(
        json.dumps(
            [
                {"id": "one", "level": "weird", "event": "", "params": "nope"},
                "not-an-object",
                {"event": "server_online", "level": "warning"},
            ]
        ),
        encoding="utf-8",
    )
    entries = ActivityLog(path).entries()
    assert [entry.level for entry in entries] == ["info", "warning"]
    assert entries[0].event == "unknown"
    assert entries[0].params == {}
    assert entries[1].id


def test_activity_log_quarantines_broken_files(tmp_path) -> None:
    path = tmp_path / "logs.json"
    path.write_text("{not json", encoding="utf-8")
    assert ActivityLog(path).recent() == []
    assert not path.exists()
    assert list(tmp_path.glob("logs.json.corrupt-*"))

    path.write_text(json.dumps({"entries": []}), encoding="utf-8")
    assert ActivityLog(path).recent() == []
    assert list(tmp_path.glob("logs.json.corrupt-*"))
