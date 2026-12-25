from __future__ import annotations

import asyncio
import importlib.util
import json
import logging
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

from astrbot_plugin_schetifer.models import DEFAULT_DOWN_MESSAGE, DEFAULT_RECOVERY_MESSAGE
from astrbot_plugin_schetifer.monitor import MonitorResult

ROOT = Path(__file__).resolve().parents[1]


class FakeMessageChain:
    def __init__(self) -> None:
        self.parts: list[str] = []

    def message(self, text: str) -> FakeMessageChain:
        self.parts.append(text)
        return self


class FakeRequest:
    def __init__(self) -> None:
        self.payload: object = {}

    async def json(self, default=None):
        return default if self.payload is None else self.payload


class FakeConfig(dict):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.save_calls = 0

    def save_config(self) -> None:
        self.save_calls += 1


class FakeMeta:
    def __init__(self, platform_id: str, name: str) -> None:
        self.id = platform_id
        self.name = name


class FakePlatform:
    def __init__(self, platform_id: str, name: str, scenes: dict | None = None) -> None:
        self._meta = FakeMeta(platform_id, name)
        self._session_scene = scenes or {}

    def meta(self):
        return self._meta


class FakePlatformManager:
    def __init__(self) -> None:
        self.instances: list[FakePlatform] = []

    def get_insts(self):
        return self.instances


class FakeContext:
    def __init__(self) -> None:
        self.routes: dict[tuple[str, tuple[str, ...]], object] = {}
        self.sent: list[tuple[str, list[str]]] = []
        self.send_ok = True
        self.platform_manager = FakePlatformManager()

    def register_web_api(self, route, handler, methods, desc) -> None:
        self.routes[(route, tuple(methods))] = handler

    async def send_message(self, umo, chain) -> bool:
        self.sent.append((umo, list(chain.parts)))
        return self.send_ok

    def get_db(self):
        return None


def _install_astrbot_stubs(monkeypatch, tmp_path):
    request_obj = FakeRequest()
    astrbot = types.ModuleType("astrbot")
    astrbot.__path__ = []  # type: ignore[attr-defined]
    api = types.ModuleType("astrbot.api")
    api.__path__ = []  # type: ignore[attr-defined]
    api.AstrBotConfig = dict
    api.logger = logging.getLogger("schetifer-test")
    event = types.ModuleType("astrbot.api.event")
    event.MessageChain = FakeMessageChain
    star = types.ModuleType("astrbot.api.star")

    class Star:
        def __init__(self, context) -> None:
            self.context = context

    star.Star = Star
    star.Context = object
    util = types.ModuleType("astrbot.api.util")
    util.get_astrbot_data_path = lambda: str(tmp_path / "data")
    util.get_astrbot_plugin_data_path = lambda: str(tmp_path / "data" / "plugin_data")
    web = types.ModuleType("astrbot.api.web")
    web.request = request_obj

    def json_response(data=None, *, status_code=200, headers=None):
        return {"__json__": True, "data": data, "status_code": status_code}

    def error_response(message, *, status_code=400, data=None, headers=None):
        return {
            "__error__": True,
            "message": message,
            "status_code": status_code,
            "data": data,
        }

    web.json_response = json_response
    web.error_response = error_response
    modules = {
        "astrbot": astrbot,
        "astrbot.api": api,
        "astrbot.api.event": event,
        "astrbot.api.star": star,
        "astrbot.api.util": util,
        "astrbot.api.web": web,
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    astrbot.api = api  # type: ignore[attr-defined]
    return request_obj


def _load_main(monkeypatch):
    package_name = "schetifer_test_pkg"
    package = types.ModuleType(package_name)
    package.__path__ = [str(ROOT)]  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, package_name, package)
    spec = importlib.util.spec_from_file_location(f"{package_name}.main", ROOT / "main.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def plugin_env(tmp_path, monkeypatch):
    request_obj = _install_astrbot_stubs(monkeypatch, tmp_path)
    module = _load_main(monkeypatch)
    context = FakeContext()
    config = FakeConfig(
        {
            "target_groups": ["test:GroupMessage:123"],
            "timezone": "Asia/Shanghai",
            "probe_interval": 1,
            "probe_timeout": 1,
            "failure_threshold": 1,
            "notify_on_down": True,
            "notify_on_recovery": True,
            "down_message": "",
            "recovery_message": "",
        }
    )
    plugin = module.SchetiferPlugin(context, config)
    return SimpleNamespace(
        module=module,
        plugin=plugin,
        context=context,
        request=request_obj,
        config=config,
        data_dir=tmp_path / "data" / "plugin_data" / "astrbot_plugin_schetifer",
    )


def server_payload(**overrides):
    data = {
        "id": "srv1",
        "name": "生存服",
        "enabled": True,
        "mode": "ping",
        "host": "127.0.0.1",
        "port": 25565,
        "ping_protocol": "tcp",
        "ranges": [
            {
                "id": "r1",
                "enabled": True,
                "start": "00:00",
                "end": "00:00",
                "frequency": "daily",
                "days": [],
            }
        ],
    }
    data.update(overrides)
    return data


async def _wait_for(predicate, timeout: float = 3.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition was not met in time")


def test_routes_registered(plugin_env) -> None:
    routes = plugin_env.context.routes
    assert ("/astrbot_plugin_schetifer/servers", ("GET",)) in routes
    assert ("/astrbot_plugin_schetifer/servers", ("POST",)) in routes
    assert ("/astrbot_plugin_schetifer/probe", ("POST",)) in routes
    assert ("/astrbot_plugin_schetifer/test-notification", ("POST",)) in routes
    assert ("/astrbot_plugin_schetifer/sessions", ("GET",)) in routes
    assert ("/astrbot_plugin_schetifer/sessions/refresh", ("POST",)) in routes
    assert ("/astrbot_plugin_schetifer/logs", ("GET",)) in routes


def test_server_store_uses_plugin_data_dir(plugin_env) -> None:
    assert plugin_env.plugin.server_store.path == plugin_env.data_dir / "servers.json"
    assert plugin_env.plugin.state_store.path == plugin_env.data_dir / "state.json"
    assert plugin_env.plugin.settings_store.path == plugin_env.data_dir / "settings.json"
    assert plugin_env.plugin.activity_log.path == plugin_env.data_dir / "logs.json"


@pytest.mark.asyncio
async def test_save_servers_and_get_snapshot(plugin_env) -> None:
    plugin_env.request.payload = {"servers": [server_payload()]}
    response = await plugin_env.plugin.api_save_servers()
    assert response["__json__"] is True
    assert response["data"]["saved"] is True
    assert plugin_env.plugin.server_store.path.exists()
    assert [server.id for server in plugin_env.plugin.engine.servers] == ["srv1"]

    snapshot = (await plugin_env.plugin.api_get_snapshot())["data"]
    assert snapshot["servers"][0]["name"] == "生存服"
    assert snapshot["states"]["srv1"]["in_schedule"] is True
    assert snapshot["settings"]["target_groups"] == ["test:GroupMessage:123"]
    assert snapshot["meta"]["placeholders"]


@pytest.mark.asyncio
async def test_save_servers_rejects_invalid_payload(plugin_env) -> None:
    plugin_env.request.payload = {"servers": [server_payload(name="")]}
    response = await plugin_env.plugin.api_save_servers()
    assert response["__error__"] is True
    assert response["status_code"] == 400
    assert "名称" in response["message"]
    assert plugin_env.plugin.engine.servers == []
    assert not plugin_env.plugin.server_store.path.exists()


@pytest.mark.asyncio
async def test_probe_endpoint_uses_form_payload(plugin_env, monkeypatch) -> None:
    async def fake_probe(server, timeout):
        assert server.host == "127.0.0.1"
        assert timeout == 1.0
        return MonitorResult(state="online", latency_ms=4.2, players=1, max_players=10)

    monkeypatch.setattr(plugin_env.module, "probe", fake_probe)
    plugin_env.request.payload = {"server": server_payload()}
    response = await plugin_env.plugin.api_probe_server()
    assert response["__json__"] is True
    assert response["data"]["result"]["state"] == "online"
    assert "玩家 1/10" in response["data"]["status"]


@pytest.mark.asyncio
async def test_test_notification_endpoint(plugin_env) -> None:
    plugin_env.request.payload = {"servers": [server_payload()]}
    await plugin_env.plugin.api_save_servers()
    plugin_env.request.payload = {"server_id": "srv1", "kind": "down"}
    response = await plugin_env.plugin.api_test_notification()
    assert response["__json__"] is True
    assert response["data"]["sent"] == 1
    assert plugin_env.context.sent
    umo, parts = plugin_env.context.sent[0]
    assert umo == "test:GroupMessage:123"
    assert "生存服" in parts[0]
    assert "开始重启" in parts[0]


@pytest.mark.asyncio
async def test_monitor_loop_sends_down_and_recovery(plugin_env, monkeypatch) -> None:
    plugin = plugin_env.plugin
    plugin_env.request.payload = {"servers": [server_payload()]}
    await plugin.api_save_servers()
    plugin.settings.probe_interval = 0.01
    plugin._tick_seconds = 0.01

    results = iter(
        [
            MonitorResult(state="offline", error="连接超时"),
            MonitorResult(state="online", latency_ms=5.0, players=2, max_players=10),
        ]
    )
    fallback = MonitorResult(state="online", latency_ms=5.0, players=2, max_players=10)

    async def fake_probe(server, timeout):
        return next(results, fallback)

    monkeypatch.setattr(plugin_env.module, "probe", fake_probe)
    await plugin.initialize()
    try:
        await _wait_for(lambda: len(plugin_env.context.sent) >= 2)
    finally:
        await plugin.terminate()

    messages = [parts[0] for _, parts in plugin_env.context.sent]
    assert any("开始重启" in message for message in messages)
    assert any("已恢复上线" in message for message in messages)
    state = plugin.engine.states["srv1"]
    assert state.outage is False
    assert state.last_result == "online"
    assert plugin.state_store.path.exists()


@pytest.mark.asyncio
async def test_logs_endpoint_starts_empty_and_records_save(plugin_env) -> None:
    plugin = plugin_env.plugin
    response = await plugin.api_get_logs()
    assert response["__json__"] is True
    assert response["data"]["entries"] == []
    assert response["data"]["total"] == 0
    assert response["data"]["max_entries"] == 500

    plugin_env.request.payload = {"servers": [server_payload()]}
    await plugin.api_save_servers()
    entries = (await plugin.api_get_logs())["data"]["entries"]
    assert entries[0]["event"] == "config_saved"
    assert entries[0]["params"] == {"servers": 1, "targets": 1}


@pytest.mark.asyncio
async def test_activity_log_records_server_and_group_events(plugin_env, monkeypatch) -> None:
    plugin = plugin_env.plugin
    plugin_env.request.payload = {"servers": [server_payload()]}
    await plugin.api_save_servers()

    results = iter(
        [
            MonitorResult(state="offline", error="TCP 连接超时", error_code="tcp_timeout"),
            MonitorResult(state="online", latency_ms=5.0),
        ]
    )

    async def fake_probe(server, timeout):
        return next(results)

    monkeypatch.setattr(plugin_env.module, "probe", fake_probe)
    server = plugin.engine.servers[0]
    await plugin._run_probe(server)
    await plugin._run_probe(server)

    payload = (await plugin.api_get_logs())["data"]
    entries = payload["entries"]
    assert payload["total"] == len(entries)
    events = [entry["event"] for entry in entries]
    assert "config_saved" in events
    assert "server_offline" in events
    assert "server_online" in events

    offline = next(entry for entry in entries if entry["event"] == "server_offline")
    assert offline["level"] == "warning"
    assert offline["server_id"] == "srv1"
    assert offline["server_name"] == "生存服"
    assert offline["params"]["error_code"] == "tcp_timeout"

    notifications = [entry for entry in entries if entry["event"] == "notification_sent"]
    assert {entry["params"]["kind"] for entry in notifications} == {"down", "recovery"}
    assert {entry["target_umo"] for entry in notifications} == {"test:GroupMessage:123"}
    assert all(entry["server_id"] == "srv1" for entry in notifications)


@pytest.mark.asyncio
async def test_activity_log_records_missing_target_platform(plugin_env) -> None:
    plugin = plugin_env.plugin
    plugin_env.request.payload = {"servers": [server_payload()]}
    await plugin.api_save_servers()
    plugin_env.context.send_ok = False
    plugin_env.request.payload = {"server_id": "srv1", "kind": "down"}
    response = await plugin.api_test_notification()
    assert response["data"]["failed"] == 1

    entries = (await plugin.api_get_logs())["data"]["entries"]
    entry = next(item for item in entries if item["event"] == "notification_target_missing")
    assert entry["level"] == "warning"
    assert entry["server_id"] == "srv1"
    assert entry["target_umo"] == "test:GroupMessage:123"
    assert entry["params"]["kind"] == "test"


@pytest.mark.asyncio
async def test_activity_log_records_plugin_lifecycle(plugin_env) -> None:
    plugin = plugin_env.plugin
    await plugin.initialize()
    await plugin.terminate()
    events = [entry.event for entry in plugin.activity_log.entries()]
    assert events == ["plugin_started", "plugin_stopped"]


@pytest.mark.asyncio
async def test_outage_state_is_persisted(plugin_env) -> None:
    plugin = plugin_env.plugin
    plugin.engine.states["srv1"] = plugin_env.module.ServerState(outage=True)
    plugin._save_state()
    loaded = plugin.state_store.load()
    assert loaded["srv1"].outage is True


@pytest.mark.asyncio
async def test_save_global_settings(plugin_env) -> None:
    payload = {
        "servers": [server_payload()],
        "settings": {
            "target_groups": ["aiocqhttp:GroupMessage:999"],
            "timezone": "Asia/Tokyo",
            "probe_interval": 15,
            "probe_timeout": 8,
            "failure_threshold": 2,
            "notify_on_down": False,
            "notify_on_recovery": False,
            "down_message": "自定义重启 {server}",
            "recovery_message": "自定义恢复 {server}",
            "notification_language": "en-US",
        },
    }
    plugin_env.request.payload = payload
    response = await plugin_env.plugin.api_save_servers()
    assert response["__json__"] is True
    plugin = plugin_env.plugin
    assert plugin.settings.target_groups == ["aiocqhttp:GroupMessage:999"]
    assert plugin.settings.timezone_name == "Asia/Tokyo"
    assert plugin.settings.probe_interval == 15
    assert plugin.settings.probe_timeout == 8
    assert plugin.settings.failure_threshold == 2
    assert plugin.settings.notify_on_down is False
    assert plugin.settings.notify_on_recovery is False
    assert plugin.settings.down_message == "自定义重启 {server}"
    assert plugin.settings.recovery_message == "自定义恢复 {server}"
    assert plugin.settings.notification_language == "en-US"
    assert plugin.engine.settings is plugin.settings
    stored = json.loads(plugin.settings_store.path.read_text(encoding="utf-8"))
    assert stored["target_groups"] == ["aiocqhttp:GroupMessage:999"]
    assert stored["timezone"] == "Asia/Tokyo"
    assert stored["probe_interval"] == 15
    assert stored["notify_on_down"] is False
    assert stored["notification_language"] == "en-US"
    assert plugin_env.config["target_groups"] == ["test:GroupMessage:123"]
    assert plugin_env.config["down_message"] == ""
    assert plugin_env.config.save_calls == 0
    snapshot = response["data"]["snapshot"]
    assert snapshot["settings"]["target_groups"] == ["aiocqhttp:GroupMessage:999"]
    assert snapshot["settings"]["timezone"] == "Asia/Tokyo"
    assert snapshot["settings"]["down_message"] == "自定义重启 {server}"
    assert snapshot["settings"]["notification_language"] == "en-US"


@pytest.mark.asyncio
async def test_save_global_settings_rejects_invalid_target(plugin_env) -> None:
    plugin_env.request.payload = {
        "servers": [server_payload()],
        "settings": {"target_groups": ["not-a-valid-umo"]},
    }
    response = await plugin_env.plugin.api_save_servers()
    assert response["__error__"] is True
    assert response["status_code"] == 400
    assert "UMO" in response["message"]
    assert plugin_env.plugin.settings.target_groups == ["test:GroupMessage:123"]
    assert plugin_env.config.save_calls == 0
    assert not plugin_env.plugin.server_store.path.exists()
    stored = json.loads(plugin_env.plugin.settings_store.path.read_text(encoding="utf-8"))
    assert stored["target_groups"] == ["test:GroupMessage:123"]


@pytest.mark.asyncio
async def test_save_global_settings_rejects_invalid_notification_language(plugin_env) -> None:
    plugin_env.request.payload = {
        "servers": [server_payload()],
        "settings": {"notification_language": "fr-FR"},
    }
    response = await plugin_env.plugin.api_save_servers()
    assert response["__error__"] is True
    assert response["status_code"] == 400
    assert "notification_language" in response["message"]
    assert plugin_env.plugin.settings.notification_language == "zh-CN"
    assert not plugin_env.plugin.server_store.path.exists()


@pytest.mark.asyncio
async def test_test_notification_uses_server_notification_language(plugin_env) -> None:
    plugin_env.request.payload = {
        "servers": [
            server_payload(
                notification_language="en-US",
                down_message="{range} | {status}",
            )
        ],
    }
    await plugin_env.plugin.api_save_servers()
    plugin_env.request.payload = {"server_id": "srv1", "kind": "down"}
    response = await plugin_env.plugin.api_test_notification()
    assert response["__json__"] is True
    assert response["data"]["text"] == "Test notification | Offline (Test notification)"


@pytest.mark.asyncio
async def test_blank_global_templates_fall_back_to_defaults(plugin_env) -> None:
    plugin = plugin_env.plugin
    plugin_env.request.payload = {
        "servers": [server_payload()],
        "settings": {
            "down_message": "旧模板",
            "recovery_message": "旧恢复",
        },
    }
    await plugin.api_save_servers()
    assert plugin.settings.down_message == "旧模板"
    assert plugin.settings.recovery_message == "旧恢复"
    plugin_env.request.payload = {
        "servers": [server_payload()],
        "settings": {"down_message": "  ", "recovery_message": ""},
    }
    response = await plugin.api_save_servers()
    assert response["__json__"] is True
    assert plugin.settings.down_message == DEFAULT_DOWN_MESSAGE
    assert plugin.settings.recovery_message == DEFAULT_RECOVERY_MESSAGE
    stored = json.loads(plugin.settings_store.path.read_text(encoding="utf-8"))
    assert stored["down_message"] == DEFAULT_DOWN_MESSAGE
    assert stored["recovery_message"] == DEFAULT_RECOVERY_MESSAGE
    assert plugin_env.config.save_calls == 0


@pytest.mark.asyncio
async def test_sessions_endpoint_returns_adapter_sessions(plugin_env) -> None:
    plugin_env.context.platform_manager.instances.append(
        FakePlatform("qq_main", "aiocqhttp", {"123456": "group", "654321": "friend"})
    )
    response = await plugin_env.plugin.api_get_sessions()
    assert response["__json__"] is True
    data = response["data"]
    assert [item["umo"] for item in data["sessions"]] == [
        "qq_main:FriendMessage:654321",
        "qq_main:GroupMessage:123456",
    ]
    assert data["platforms"] == ["qq_main"]
    assert data["target_umos"] == ["test:GroupMessage:123"]


@pytest.mark.asyncio
async def test_global_settings_survive_reload(plugin_env) -> None:
    plugin_env.request.payload = {
        "servers": [server_payload()],
        "settings": {
            "target_groups": ["aiocqhttp:GroupMessage:999"],
            "timezone": "",
            "probe_interval": 30,
            "probe_timeout": 12,
            "failure_threshold": 3,
            "notify_on_down": False,
            "notify_on_recovery": True,
            "down_message": "离线 {server}",
            "recovery_message": "恢复 {server}",
            "notification_language": "zh-TW",
        },
    }
    response = await plugin_env.plugin.api_save_servers()
    assert response["__json__"] is True

    reloaded = plugin_env.module.SchetiferPlugin(FakeContext(), FakeConfig())
    assert reloaded.settings.target_groups == ["aiocqhttp:GroupMessage:999"]
    assert reloaded.settings.timezone_name == ""
    assert reloaded.settings.probe_interval == 30
    assert reloaded.settings.probe_timeout == 12
    assert reloaded.settings.failure_threshold == 3
    assert reloaded.settings.notify_on_down is False
    assert reloaded.settings.notify_on_recovery is True
    assert reloaded.settings.down_message == "离线 {server}"
    assert reloaded.settings.recovery_message == "恢复 {server}"
    assert reloaded.settings.notification_language == "zh-TW"
    assert [server.id for server in reloaded.engine.servers] == ["srv1"]


def test_legacy_astrbot_config_is_migrated(tmp_path, monkeypatch) -> None:
    _install_astrbot_stubs(monkeypatch, tmp_path)
    module = _load_main(monkeypatch)
    config_dir = tmp_path / "data" / "config"
    config_dir.mkdir(parents=True)
    legacy_path = config_dir / "astrbot_plugin_schetifer_config.json"
    legacy_path.write_text(
        json.dumps(
            {
                "target_groups": ["legacy:GroupMessage:1"],
                "timezone": "Asia/Tokyo",
                "probe_interval": 20,
                "probe_timeout": 9,
                "failure_threshold": 4,
                "notify_on_down": False,
                "notify_on_recovery": False,
                "down_message": "旧模板 {server}",
                "recovery_message": "旧恢复 {server}",
            }
        ),
        encoding="utf-8",
    )

    plugin = module.SchetiferPlugin(FakeContext(), None)
    assert plugin.settings.target_groups == ["legacy:GroupMessage:1"]
    assert plugin.settings.timezone_name == "Asia/Tokyo"
    assert plugin.settings.probe_interval == 20
    assert plugin.settings.notify_on_down is False
    stored_path = tmp_path / "data" / "plugin_data" / "astrbot_plugin_schetifer" / "settings.json"
    assert stored_path.exists()
    stored = json.loads(stored_path.read_text(encoding="utf-8"))
    assert stored["target_groups"] == ["legacy:GroupMessage:1"]
    assert stored["timezone"] == "Asia/Tokyo"


def test_plugin_loads_without_astrbot_plugin_config(tmp_path, monkeypatch) -> None:
    _install_astrbot_stubs(monkeypatch, tmp_path)
    module = _load_main(monkeypatch)
    plugin = module.SchetiferPlugin(FakeContext())
    assert plugin.settings.target_groups == []
    assert plugin.settings.timezone_name == "Asia/Shanghai"
    assert plugin.settings_store.path.exists()


@pytest.mark.asyncio
async def test_save_global_settings_rejects_invalid_timezone(plugin_env) -> None:
    plugin_env.request.payload = {
        "servers": [server_payload()],
        "settings": {"timezone": "Not/AZone"},
    }
    response = await plugin_env.plugin.api_save_servers()
    assert response["__error__"] is True
    assert response["status_code"] == 400
    assert "时区" in response["message"]
    assert plugin_env.plugin.settings.timezone_name == "Asia/Shanghai"
    assert not plugin_env.plugin.server_store.path.exists()
