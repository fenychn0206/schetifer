from __future__ import annotations

import asyncio
import importlib.util
import logging
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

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


class FakeContext:
    def __init__(self) -> None:
        self.routes: dict[tuple[str, tuple[str, ...]], object] = {}
        self.sent: list[tuple[str, list[str]]] = []
        self.send_ok = True

    def register_web_api(self, route, handler, methods, desc) -> None:
        self.routes[(route, tuple(methods))] = handler

    async def send_message(self, umo, chain) -> bool:
        self.sent.append((umo, list(chain.parts)))
        return self.send_ok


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
    util.get_astrbot_plugin_data_path = lambda: str(tmp_path / "plugin_data")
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
    config = {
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
    plugin = module.SchetiferPlugin(context, config)
    return SimpleNamespace(
        module=module,
        plugin=plugin,
        context=context,
        request=request_obj,
        data_dir=tmp_path / "plugin_data" / "astrbot_plugin_schetifer",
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


def test_server_store_uses_plugin_data_dir(plugin_env) -> None:
    assert plugin_env.plugin.server_store.path == plugin_env.data_dir / "servers.json"
    assert plugin_env.plugin.state_store.path == plugin_env.data_dir / "state.json"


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
    assert "名稱" in response["message"]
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
    assert "開始重啟" in parts[0]


@pytest.mark.asyncio
async def test_monitor_loop_sends_down_and_recovery(plugin_env, monkeypatch) -> None:
    plugin = plugin_env.plugin
    plugin_env.request.payload = {"servers": [server_payload()]}
    await plugin.api_save_servers()
    plugin.settings.probe_interval = 0.01
    plugin._tick_seconds = 0.01

    results = iter(
        [
            MonitorResult(state="offline", error="連線逾時"),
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
    assert any("開始重啟" in message for message in messages)
    assert any("已恢復上線" in message for message in messages)
    state = plugin.engine.states["srv1"]
    assert state.outage is False
    assert state.last_result == "online"
    assert plugin.state_store.path.exists()


@pytest.mark.asyncio
async def test_outage_state_is_persisted(plugin_env) -> None:
    plugin = plugin_env.plugin
    plugin.engine.states["srv1"] = plugin_env.module.ServerState(outage=True)
    plugin._save_state()
    loaded = plugin.state_store.load()
    assert loaded["srv1"].outage is True
