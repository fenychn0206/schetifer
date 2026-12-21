"""Notification message rendering."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .models import (
    DEFAULT_DOWN_MESSAGE,
    DEFAULT_RECOVERY_MESSAGE,
    Server,
)
from .monitor import MonitorResult
from .notification_i18n import (
    DEFAULT_NOTIFICATION_LANGUAGE,
    describe_mode,
    format_latency,
    format_status,
    localized_error_text,
)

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


def build_values(
    *,
    server: Server,
    result: MonitorResult,
    now: datetime,
    active_range: str = "",
    language: str = DEFAULT_NOTIFICATION_LANGUAGE,
) -> dict[str, str]:
    """Build the placeholder values available to message templates."""
    return {
        "server": server.name or server.host,
        "time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "clock": now.strftime("%H:%M:%S"),
        "range": active_range,
        "mode": describe_mode(server, language),
        "host": server.host,
        "port": "" if server.port is None else str(server.port),
        "status": format_status(result, language),
        "players": "" if result.players is None else str(result.players),
        "max_players": "" if result.max_players is None else str(result.max_players),
        "map": result.map_name or "",
        "latency": format_latency(result.latency_ms),
        "error": localized_error_text(result, language),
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
    language: str = DEFAULT_NOTIFICATION_LANGUAGE,
) -> str:
    """Render the "server went down / restarting" notification."""
    template = server.down_message.strip() or default_template
    values = build_values(
        server=server,
        result=result,
        now=now,
        active_range=active_range,
        language=language,
    )
    return _render(template, values, DEFAULT_DOWN_MESSAGE)


def render_recovery_message(
    *,
    server: Server,
    result: MonitorResult,
    now: datetime,
    active_range: str = "",
    default_template: str = DEFAULT_RECOVERY_MESSAGE,
    language: str = DEFAULT_NOTIFICATION_LANGUAGE,
) -> str:
    """Render the "server recovered" notification."""
    template = server.recovery_message.strip() or default_template
    values = build_values(
        server=server,
        result=result,
        now=now,
        active_range=active_range,
        language=language,
    )
    return _render(template, values, DEFAULT_RECOVERY_MESSAGE)


def preview_values(
    server: Server,
    now: datetime,
    language: str = DEFAULT_NOTIFICATION_LANGUAGE,
) -> dict[str, str]:
    """Placeholder values for a browser-side preview."""
    return {key: "" for key in PLACEHOLDERS} | {
        "server": server.name,
        "time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "clock": now.strftime("%H:%M:%S"),
        "host": server.host,
        "port": "" if server.port is None else str(server.port),
        "mode": describe_mode(server, language),
    }


def template_examples(now: datetime) -> dict[str, Any]:
    """Documentation data returned by the plugin page API."""
    return {
        "placeholders": list(PLACEHOLDERS),
        "default_down_message": DEFAULT_DOWN_MESSAGE,
        "default_recovery_message": DEFAULT_RECOVERY_MESSAGE,
        "now": now.strftime("%Y-%m-%d %H:%M:%S"),
    }
