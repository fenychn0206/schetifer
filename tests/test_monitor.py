from __future__ import annotations

import asyncio
from types import SimpleNamespace

import gamedig
import icmplib
import pytest

from astrbot_plugin_schetifer import monitor
from astrbot_plugin_schetifer.models import Server

pytestmark = pytest.mark.asyncio


def make_server(**overrides) -> Server:
    data = {
        "id": "srv",
        "name": "测试服",
        "mode": "ping",
        "host": "127.0.0.1",
        "ping_protocol": "tcp",
        "port": 25565,
        "ranges": [],
    }
    data.update(overrides)
    return Server.from_dict(data)


async def start_tcp_server() -> tuple[asyncio.Server, int]:
    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.close()
        await writer.wait_closed()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    return server, server.sockets[0].getsockname()[1]


async def test_tcp_ping_online() -> None:
    tcp_server, port = await start_tcp_server()
    try:
        result = await monitor.probe(make_server(port=port), timeout=2)
        assert result.state == monitor.STATE_ONLINE
        assert result.latency_ms is not None
    finally:
        tcp_server.close()
        await tcp_server.wait_closed()


async def test_tcp_ping_offline_on_closed_port() -> None:
    tcp_server, port = await start_tcp_server()
    tcp_server.close()
    await tcp_server.wait_closed()
    result = await monitor.probe(make_server(port=port), timeout=1)
    assert result.state == monitor.STATE_OFFLINE
    assert result.online is False
    assert result.error_code == "tcp_failed"


async def test_icmp_online(monkeypatch) -> None:
    async def fake_ping(*args, **kwargs):
        assert kwargs["privileged"] is False
        return SimpleNamespace(is_alive=True, avg_rtt=12.345)

    monkeypatch.setattr(icmplib, "async_ping", fake_ping)
    result = await monitor.probe(make_server(ping_protocol="icmp"), timeout=2)
    assert result.state == monitor.STATE_ONLINE
    assert result.latency_ms == 12.35


async def test_icmp_offline(monkeypatch) -> None:
    async def fake_ping(*args, **kwargs):
        return SimpleNamespace(is_alive=False, avg_rtt=None)

    monkeypatch.setattr(icmplib, "async_ping", fake_ping)
    result = await monitor.probe(make_server(ping_protocol="icmp"), timeout=2)
    assert result.state == monitor.STATE_OFFLINE


async def test_icmp_permission_error_becomes_error(monkeypatch) -> None:
    async def fake_ping(*args, **kwargs):
        raise icmplib.SocketPermissionError("denied")

    monkeypatch.setattr(icmplib, "async_ping", fake_ping)
    result = await monitor.probe(make_server(ping_protocol="icmp"), timeout=2)
    assert result.state == monitor.STATE_ERROR
    assert "权限不足" in (result.error or "")
    assert result.error_code == "icmp_permission"


async def test_gamedig_online(monkeypatch) -> None:
    captured = {}

    def fake_query(game, address, port, timeout_settings=None):
        captured.update(
            game=game,
            address=address,
            port=port,
            timeout_settings=timeout_settings,
        )
        return {
            "name": "Minecraft Server",
            "map": "world",
            "players_online": 3,
            "players_maximum": 20,
        }

    monkeypatch.setattr(gamedig, "query", fake_query)
    server = make_server(
        mode="gamedig",
        game="minecraft",
        port=25565,
        ping_protocol="icmp",
    )
    result = await monitor.probe(server, timeout=3)
    assert result.state == monitor.STATE_ONLINE
    assert result.players == 3
    assert result.max_players == 20
    assert result.server_name == "Minecraft Server"
    assert result.map_name == "world"
    assert captured["game"] == "minecraft"
    assert captured["address"] == "127.0.0.1"
    assert captured["port"] == 25565
    assert captured["timeout_settings"]["connect"] == 3
    assert captured["timeout_settings"]["retries"] == 0


async def test_gamedig_timeout_becomes_offline(monkeypatch) -> None:
    def fake_query(*args, **kwargs):
        raise gamedig.PacketReceiveError("timeout")

    monkeypatch.setattr(gamedig, "query", fake_query)
    server = make_server(mode="gamedig", game="minecraft", port=25565)
    result = await monitor.probe(server, timeout=2)
    assert result.state == monitor.STATE_OFFLINE
    assert result.error_code == "gamedig_failed"


async def test_gamedig_unknown_game_is_error(monkeypatch) -> None:
    def fake_query(*args, **kwargs):
        raise ValueError("Unknown game id: nope")

    monkeypatch.setattr(gamedig, "query", fake_query)
    server = make_server(mode="gamedig", game="nope", port=25565)
    result = await monitor.probe(server, timeout=2)
    assert result.state == monitor.STATE_ERROR
    assert result.error_code == "gamedig_config"
    assert "配置错误" in (result.error or "")
    assert result.error_code == "gamedig_config"


async def test_gamedig_bad_game_is_error(monkeypatch) -> None:
    def fake_query(*args, **kwargs):
        raise gamedig.BadGameError("wrong game")

    monkeypatch.setattr(gamedig, "query", fake_query)
    server = make_server(mode="gamedig", game="tf2", port=25565)
    result = await monitor.probe(server, timeout=2)
    assert result.state == monitor.STATE_ERROR
    assert result.error_code == "gamedig_config"


async def test_gamedig_resolves_hostname(monkeypatch) -> None:
    import socket

    def fake_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        assert host == "mc.example.com"
        return [(socket.AF_INET, socket.SOCK_DGRAM, 17, "", ("203.0.113.7", 0))]

    captured = {}

    def fake_query(game, address, port, timeout_settings=None):
        captured["address"] = address
        return {"name": "Minecraft Server", "players_online": 1, "players_maximum": 5}

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(gamedig, "query", fake_query)
    server = make_server(
        mode="gamedig",
        game="minecraft",
        host="mc.example.com",
        port=25565,
    )
    result = await monitor.probe(server, timeout=2)
    assert result.state == monitor.STATE_ONLINE
    assert captured["address"] == "203.0.113.7"


async def test_gamedig_prefers_ipv4(monkeypatch) -> None:
    import socket

    def fake_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        return [
            (socket.AF_INET6, socket.SOCK_DGRAM, 17, "", ("2001:db8::1", 0, 0, 0)),
            (socket.AF_INET, socket.SOCK_DGRAM, 17, "", ("203.0.113.8", 0)),
        ]

    captured = {}

    def fake_query(game, address, port, timeout_settings=None):
        captured["address"] = address
        return {"name": "Server"}

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(gamedig, "query", fake_query)
    server = make_server(mode="gamedig", game="minecraft", host="dual.example.com", port=25565)
    result = await monitor.probe(server, timeout=2)
    assert result.state == monitor.STATE_ONLINE
    assert captured["address"] == "203.0.113.8"


async def test_gamedig_dns_failure_is_offline(monkeypatch) -> None:
    import socket

    def fake_getaddrinfo(*args, **kwargs):
        raise socket.gaierror("nope")

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    server = make_server(
        mode="gamedig",
        game="minecraft",
        host="missing.example.com",
        port=25565,
    )
    result = await monitor.probe(server, timeout=2)
    assert result.state == monitor.STATE_OFFLINE
    assert "DNS" in (result.error or "")
    assert result.error_code == "gamedig_dns_failed"


async def test_gamedig_accepts_ip_literal_without_dns(monkeypatch) -> None:
    import socket

    def fail_getaddrinfo(*args, **kwargs):
        raise AssertionError("DNS should not be called for an IP literal")

    captured = {}

    def fake_query(game, address, port, timeout_settings=None):
        captured["address"] = address
        return {"name": "Server"}

    monkeypatch.setattr(socket, "getaddrinfo", fail_getaddrinfo)
    monkeypatch.setattr(gamedig, "query", fake_query)
    server = make_server(mode="gamedig", game="minecraft", host="203.0.113.7", port=25565)
    result = await monitor.probe(server, timeout=2)
    assert result.state == monitor.STATE_ONLINE
    assert captured["address"] == "203.0.113.7"
