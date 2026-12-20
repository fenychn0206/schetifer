"""Server connectivity probes for Ping and GameDig modes.

``probe()`` never raises for ordinary network failures.  It returns a
:class:`MonitorResult` whose ``state`` is:

* ``"online"`` – the server answered.
* ``"offline"`` – the server could not be reached / did not answer.
* ``"error"`` – the probe could not be performed at all (bad configuration,
  missing dependency, insufficient socket permissions ...).

The distinction matters: ``"error"`` must not trigger a "server restarting"
notification because the server itself may be perfectly healthy.
"""

from __future__ import annotations

import asyncio
import contextlib
import ipaddress
import socket
import time
from dataclasses import asdict, dataclass
from typing import Any

from .models import (
    MODE_GAMEDIG,
    MODE_PING,
    PING_PROTOCOL_TCP,
    Server,
)

STATE_ONLINE = "online"
STATE_OFFLINE = "offline"
STATE_ERROR = "error"

_PLAYER_KEYS = ("players_online", "numplayers", "players")
_MAX_PLAYER_KEYS = ("players_maximum", "maxplayers", "max_players")


@dataclass(slots=True)
class MonitorResult:
    """Outcome of a single probe."""

    state: str
    latency_ms: float | None = None
    players: int | None = None
    max_players: int | None = None
    map_name: str | None = None
    server_name: str | None = None
    error: str | None = None
    error_code: str | None = None

    @property
    def online(self) -> bool:
        return self.state == STATE_ONLINE

    @property
    def offline(self) -> bool:
        return self.state == STATE_OFFLINE

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _offline(message: str, *, code: str | None = None, **kwargs: Any) -> MonitorResult:
    return MonitorResult(state=STATE_OFFLINE, error=message, error_code=code, **kwargs)


def _error(message: str, *, code: str | None = None, **kwargs: Any) -> MonitorResult:
    return MonitorResult(state=STATE_ERROR, error=message, error_code=code, **kwargs)


def _latency_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 2)


async def _probe_tcp(host: str, port: int, timeout: float) -> MonitorResult:
    started = time.perf_counter()
    writer: asyncio.StreamWriter | None = None
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=timeout,
        )
    except TimeoutError:
        return _offline("TCP 连接超时", code="tcp_timeout")
    except OSError as exc:
        return _offline(f"TCP 连接失败：{exc}", code="tcp_failed")
    except Exception as exc:  # pragma: no cover - defensive
        return _error(f"TCP 探测发生未预期错误：{exc}", code="tcp_unexpected")
    finally:
        if writer is not None:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()
    return MonitorResult(state=STATE_ONLINE, latency_ms=_latency_ms(started))


async def _probe_icmp(host: str, timeout: float) -> MonitorResult:
    try:
        import icmplib
        from icmplib.exceptions import NameLookupError, SocketPermissionError
    except ImportError:
        return _error("缺少 icmplib 依赖，无法使用 ICMP Ping", code="icmp_missing")

    started = time.perf_counter()
    last_permission_error: Exception | None = None
    # Prefer the unprivileged socket; fall back to the privileged one if the
    # host does not allow ping sockets for this user.
    for privileged in (False, True):
        try:
            reply = await icmplib.async_ping(
                host,
                count=1,
                timeout=timeout,
                privileged=privileged,
            )
        except SocketPermissionError as exc:
            last_permission_error = exc
            continue
        except NameLookupError as exc:
            return _offline(f"无法解析主机名称：{exc}", code="icmp_dns_failed")
        except TimeoutError:
            return _offline("ICMP Ping 超时", code="icmp_timeout")
        except Exception as exc:
            return _error(f"ICMP Ping 失败：{exc}", code="icmp_failed")
        if getattr(reply, "is_alive", False):
            rtt = getattr(reply, "avg_rtt", None)
            latency = round(float(rtt), 2) if rtt is not None else _latency_ms(started)
            return MonitorResult(state=STATE_ONLINE, latency_ms=latency)
        return _offline("ICMP Ping 无响应", code="icmp_no_response")

    return _error(
        "ICMP Ping 权限不足，请改用 TCP Ping 或 GameDig"
        + (f"（{last_permission_error}）" if last_permission_error else ""),
        code="icmp_permission",
    )


def _first_int(payload: dict[str, Any], keys: tuple[str, ...]) -> int | None:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, bool):
            continue
        if isinstance(value, int):
            return value
        if isinstance(value, float) and value.is_integer():
            return int(value)
        if isinstance(value, str):
            try:
                return int(value)
            except ValueError:
                continue
    return None


def _optional_text(payload: dict[str, Any], key: str) -> str | None:
    value = payload.get(key)
    if value is None:
        return None
    text = str(value).strip()
    return text or None


async def _resolve_gamedig_address(
    host: str, timeout: float
) -> tuple[str | None, str | None, str | None]:
    """Resolve a hostname to an IP literal for the GameDig Python binding.

    ``python-gamedig`` parses its address argument as an ``IpAddr``; passing a
    hostname makes the Rust side reject it with "invalid IP address syntax".
    The README works around this with ``gethostbyname``, so resolve here.

    Returns:
        ``(address, error_code, error)``.  When resolution fails,
        ``address`` is ``None``.
    """
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        return host, None, None

    try:
        infos = await asyncio.wait_for(
            asyncio.to_thread(socket.getaddrinfo, host, None, 0, socket.SOCK_DGRAM),
            timeout=timeout,
        )
    except TimeoutError:
        return None, "gamedig_dns_timeout", "DNS 解析超时"
    except OSError as exc:
        return None, "gamedig_dns_failed", f"DNS 解析失败：{exc}"
    # Prefer IPv4: more game servers and Rust GameDig protocols support it.
    preferred = [info for info in infos if info and info[0] == socket.AF_INET] or infos
    for info in preferred:
        try:
            address = info[4][0]
        except (IndexError, TypeError):
            continue
        if address:
            return str(address), None, None
    return None, "gamedig_dns_failed", "DNS 解析失败：没有可用地址"


async def _probe_gamedig(game: str, host: str, port: int, timeout: float) -> MonitorResult:
    try:
        import gamedig
    except ImportError:
        return _error("缺少 gamedig 依赖，无法使用 GameDig 模式", code="gamedig_missing")

    address, lookup_code, lookup_error = await _resolve_gamedig_address(host, timeout)
    if address is None:
        return _offline(
            lookup_error or "DNS 解析失败",
            code=lookup_code or "gamedig_dns_failed",
        )

    started = time.perf_counter()
    timeout_settings = {
        "connect": max(1, int(timeout)),
        "read": max(1, int(timeout)),
        "write": max(1, int(timeout)),
        "retries": 0,
    }

    def _query() -> dict[str, Any]:
        return gamedig.query(
            game,
            address,
            port,
            timeout_settings=timeout_settings,
        )

    try:
        payload = await asyncio.wait_for(asyncio.to_thread(_query), timeout + 2)
    except TimeoutError:
        return _offline("GameDig 查询超时", code="gamedig_timeout")
    except ValueError as exc:
        # python-gamedig raises ValueError for unknown game ids / addresses.
        return _error(f"GameDig 配置错误：{exc}", code="gamedig_config")
    except Exception as exc:
        # Bad game / invalid input mean the query itself is misconfigured.
        # Everything else (socket, timeout, host lookup, protocol) means the
        # server could not be reached.
        bad_game = getattr(gamedig, "BadGameError", None)
        invalid_input = getattr(gamedig, "InvalidInputError", None)
        if isinstance(exc, tuple(item for item in (bad_game, invalid_input) if item)):
            return _error(f"GameDig 配置错误：{exc}", code="gamedig_config")
        return _offline(f"GameDig 查询失败：{exc}", code="gamedig_failed")

    if not isinstance(payload, dict):
        return _offline("GameDig 返回了无法解析的响应", code="gamedig_bad_response")
    return MonitorResult(
        state=STATE_ONLINE,
        latency_ms=_latency_ms(started),
        players=_first_int(payload, _PLAYER_KEYS),
        max_players=_first_int(payload, _MAX_PLAYER_KEYS),
        map_name=_optional_text(payload, "map"),
        server_name=_optional_text(payload, "name"),
    )


async def probe(server: Server, timeout: float) -> MonitorResult:
    """Probe ``server`` according to its configured monitoring mode."""
    timeout = max(1.0, float(timeout))
    try:
        if server.mode == MODE_GAMEDIG:
            if not server.game or server.port is None:
                return _error("GameDig 模式缺少游戏类型或端口", code="gamedig_missing_config")
            return await _probe_gamedig(server.game, server.host, server.port, timeout)
        if server.mode == MODE_PING:
            if server.ping_protocol == PING_PROTOCOL_TCP:
                if server.port is None:
                    return _error("TCP Ping 模式缺少端口", code="tcp_missing_config")
                return await _probe_tcp(server.host, server.port, timeout)
            return await _probe_icmp(server.host, timeout)
        return _error(f"不支持的监控模式：{server.mode}", code="unknown_mode")
    except Exception as exc:  # pragma: no cover - last line of defence
        return _error(f"探测发生未预期错误：{exc}", code="unexpected")
