"""Notification message rendering."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .models import (
    DEFAULT_DOWN_MESSAGE,
    DEFAULT_RECOVERY_MESSAGE,
    MODE_GAMEDIG,
    PING_PROTOCOL_TCP,
    Server,
)
from .monitor import STATE_OFFLINE, STATE_ONLINE, MonitorResult

PLACEHOLDERS: tuple[str, ...] = (
    "server",
    "time",
    "date",
    "clock",
    "range",
    "mode",
    "host",
    "port",
    "status",
    "players",
    "max_players",
    "map",
    "latency",
    "error",
)


class _SafeValues(dict[str, str]):
    def __missing__(self, key: str) -> str:
        return ""


def describe_mode(server: Server) -> str:
    """Return a human readable monitoring mode."""
    if server.mode == MODE_GAMEDIG:
        return f"GameDig（{server.game}）" if server.game else "GameDig"
    if server.ping_protocol == PING_PROTOCOL_TCP:
        return "Ping（TCP）"
    return "Ping（ICMP）"


def _format_latency(latency_ms: float | None) -> str:
    if latency_ms is None:
        return ""
    if latency_ms >= 100:
        return f"{latency_ms:.0f} ms"
    return f"{latency_ms:.1f} ms"


def format_status(result: MonitorResult) -> str:
    """Build a compact status line used by the ``{status}`` placeholder."""
    if result.state == STATE_OFFLINE:
        return f"离线（{result.error or '无响应'}）"
    if result.state != STATE_ONLINE:
        return f"探测错误（{result.error or '未知错误'}）"
    parts: list[str] = []
    if result.players is not None:
        if result.max_players is not None:
            parts.append(f"玩家 {result.players}/{result.max_players}")
        else:
            parts.append(f"玩家 {result.players}")
    if result.map_name:
        parts.append(f"地图 {result.map_name}")
    latency = _format_latency(result.latency_ms)
    if latency:
        parts.append(f"延迟 {latency}")
    return "、".join(parts) or "在线"


def build_values(
    *,
    server: Server,
    result: MonitorResult,
    now: datetime,
    active_range: str = "",
) -> dict[str, str]:
    """Build the placeholder values available to message templates."""
    return {
        "server": server.name or server.host,
        "time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "clock": now.strftime("%H:%M:%S"),
        "range": active_range,
        "mode": describe_mode(server),
        "host": server.host,
        "port": "" if server.port is None else str(server.port),
        "status": format_status(result),
        "players": "" if result.players is None else str(result.players),
        "max_players": "" if result.max_players is None else str(result.max_players),
        "map": result.map_name or "",
        "latency": _format_latency(result.latency_ms),
        "error": result.error or "",
    }


def _render(template: str, values: dict[str, str], fallback: str) -> str:
    try:
        return template.format_map(_SafeValues(values))
    except (KeyError, IndexError, ValueError, AttributeError):
        try:
            return fallback.format_map(_SafeValues(values))
        except Exception:  # pragma: no cover - defaults are always valid
            return fallback


def render_down_message(
    *,
    server: Server,
    result: MonitorResult,
    now: datetime,
    active_range: str,
    default_template: str = DEFAULT_DOWN_MESSAGE,
) -> str:
    """Render the "server went down / restarting" notification."""
    template = server.down_message.strip() or default_template
    values = build_values(server=server, result=result, now=now, active_range=active_range)
    return _render(template, values, DEFAULT_DOWN_MESSAGE)


def render_recovery_message(
    *,
    server: Server,
    result: MonitorResult,
    now: datetime,
    active_range: str = "",
    default_template: str = DEFAULT_RECOVERY_MESSAGE,
) -> str:
    """Render the "server recovered" notification."""
    template = server.recovery_message.strip() or default_template
    values = build_values(server=server, result=result, now=now, active_range=active_range)
    return _render(template, values, DEFAULT_RECOVERY_MESSAGE)


def preview_values(server: Server, now: datetime) -> dict[str, str]:
    """Placeholder values for a browser-side preview."""
    return {key: "" for key in PLACEHOLDERS} | {
        "server": server.name,
        "time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "clock": now.strftime("%H:%M:%S"),
        "host": server.host,
        "port": "" if server.port is None else str(server.port),
        "mode": describe_mode(server),
    }


def template_examples(now: datetime) -> dict[str, Any]:
    """Documentation data returned by the plugin page API."""
    return {
        "placeholders": list(PLACEHOLDERS),
        "default_down_message": DEFAULT_DOWN_MESSAGE,
        "default_recovery_message": DEFAULT_RECOVERY_MESSAGE,
        "now": now.strftime("%Y-%m-%d %H:%M:%S"),
    }
