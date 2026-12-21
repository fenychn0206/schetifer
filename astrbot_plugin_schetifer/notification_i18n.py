"""Localized text for notification placeholders.

The plugin's UI translations under ``.astrbot-plugin/i18n`` are also the
source of truth for notification placeholder content (status, mode, schedule
descriptions, and probe errors), so the interface and notifications stay
consistent.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .models import Range, Server
    from .monitor import MonitorResult

SUPPORTED_NOTIFICATION_LANGUAGES: tuple[str, ...] = ("zh-CN", "zh-TW", "en-US")
DEFAULT_NOTIFICATION_LANGUAGE = "zh-CN"

_I18N_DIR = Path(__file__).resolve().parents[1] / ".astrbot-plugin" / "i18n"
_WEEKDAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_WEEKDAY_FALLBACKS = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")
_FREQUENCY_FALLBACKS = {
    "daily": "每天",
    "weekdays": "工作日",
    "weekends": "周末",
    "weekly": "每周",
}
_LANGUAGE_ALIASES = {
    "zh-cn": "zh-CN",
    "zh": "zh-CN",
    "zh-sg": "zh-CN",
    "zh-hans": "zh-CN",
    "zh-tw": "zh-TW",
    "zh-hk": "zh-TW",
    "zh-mo": "zh-TW",
    "zh-hant": "zh-TW",
    "en": "en-US",
    "en-us": "en-US",
}


class _SafeValues(dict[str, Any]):
    def __missing__(self, key: str) -> str:
        return ""


def parse_notification_language(value: Any) -> str | None:
    """Return the canonical language code for ``value``, or ``None``."""
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    if not candidate:
        return None
    return _LANGUAGE_ALIASES.get(candidate.lower())


def normalize_notification_language(value: Any) -> str:
    """Return a supported language code, falling back to the default."""
    return parse_notification_language(value) or DEFAULT_NOTIFICATION_LANGUAGE


def resolve_notification_language(global_language: Any, server_language: Any) -> str:
    """Resolve the effective language for one server."""
    return (
        parse_notification_language(server_language)
        or parse_notification_language(global_language)
        or DEFAULT_NOTIFICATION_LANGUAGE
    )


@lru_cache(maxsize=8)
def _load_locale(language: str) -> dict[str, Any]:
    path = _I18N_DIR / f"{language}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _lookup(language: str, key: str) -> str | None:
    current: Any = _load_locale(language)
    for part in key.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current if isinstance(current, str) else None


def _format(template: str, values: dict[str, Any]) -> str:
    try:
        return template.format_map(_SafeValues(values))
    except (KeyError, IndexError, ValueError, AttributeError):
        return template


def get_text(language: str, key: str, default: str = "", **values: Any) -> str:
    """Resolve an i18n key for notification text and format its placeholders."""
    language = normalize_notification_language(language)
    template = _lookup(language, key) or _lookup(DEFAULT_NOTIFICATION_LANGUAGE, key)
    if template is None:
        template = default
    return _format(template, values)


def list_separator(language: str) -> str:
    default = ", " if normalize_notification_language(language) == "en-US" else "、"
    return get_text(language, "views.servers.common.listSeparator", default)


def format_latency_value(latency_ms: float | None) -> str:
    if latency_ms is None:
        return ""
    if latency_ms >= 100:
        return f"{latency_ms:.0f}"
    return f"{latency_ms:.1f}"


def format_latency(latency_ms: float | None) -> str:
    value = format_latency_value(latency_ms)
    return f"{value} ms" if value else ""


def describe_mode(server: Server, language: str = DEFAULT_NOTIFICATION_LANGUAGE) -> str:
    """Return a localized monitoring mode description."""
    language = normalize_notification_language(language)
    if server.mode == "gamedig":
        label = get_text(language, "views.servers.modes.gamedig", "GameDig")
        if server.game:
            if language == "en-US":
                return f"{label} ({server.game})"
            return f"{label}（{server.game}）"
        return label
    label = get_text(language, "views.servers.modes.ping", "Ping")
    protocol = "TCP" if server.ping_protocol == "tcp" else "ICMP"
    return f"{label} ({protocol})" if language == "en-US" else f"{label}（{protocol}）"


def localized_error_text(result: MonitorResult, language: str) -> str:
    """Return the localized error text for a probe result, if any."""
    language = normalize_notification_language(language)
    error_code = getattr(result, "error_code", None)
    if error_code:
        text = get_text(language, f"views.servers.probe.errors.{error_code}", "")
        if text:
            return text
    error = getattr(result, "error", None)
    return str(error) if error else ""


def format_status(result: MonitorResult, language: str = DEFAULT_NOTIFICATION_LANGUAGE) -> str:
    """Build a localized compact status line used by ``{status}``."""
    language = normalize_notification_language(language)
    if result.state == "offline":
        error_text = localized_error_text(result, language) or get_text(
            language, "views.servers.probe.noResponse", "无响应"
        )
        return get_text(
            language,
            "views.servers.probe.offline",
            "离线（{error}）",
            error=error_text,
        )
    if result.state != "online":
        error_text = localized_error_text(result, language) or get_text(
            language, "views.servers.probe.unknownError", "未知错误"
        )
        return get_text(
            language,
            "views.servers.probe.error",
            "探测错误（{error}）",
            error=error_text,
        )

    parts: list[str] = []
    if result.players is not None:
        if result.max_players is not None:
            parts.append(
                get_text(
                    language,
                    "views.servers.probe.players",
                    "玩家 {players}/{max}",
                    players=result.players,
                    max=result.max_players,
                )
            )
        else:
            parts.append(
                get_text(
                    language,
                    "views.servers.probe.playersNoMax",
                    "玩家 {players}",
                    players=result.players,
                )
            )
    if result.map_name:
        parts.append(
            get_text(
                language,
                "views.servers.probe.map",
                "地图 {map}",
                map=result.map_name,
            )
        )
    latency = format_latency_value(result.latency_ms)
    if latency:
        parts.append(
            get_text(
                language,
                "views.servers.probe.latency",
                "延迟 {latency} ms",
                latency=latency,
            )
        )
    return list_separator(language).join(parts) or get_text(
        language, "views.servers.probe.online", "在线"
    )


def describe_range(range_obj: Range, language: str = DEFAULT_NOTIFICATION_LANGUAGE) -> str:
    """Return a localized schedule description used by ``{range}``."""
    language = normalize_notification_language(language)
    frequency = range_obj.frequency
    frequency_text = get_text(
        language,
        f"views.servers.frequencies.{frequency}",
        _FREQUENCY_FALLBACKS.get(frequency, frequency),
    )
    if frequency == "weekly":
        day_text = list_separator(language).join(
            get_text(
                language,
                f"views.servers.weekdays.{_WEEKDAY_KEYS[day]}",
                _WEEKDAY_FALLBACKS[day],
            )
            for day in range_obj.days
        )
        frequency_text = get_text(
            language,
            "views.servers.ranges.weeklyWithDays",
            "每周（{days}）",
            days=day_text or "—",
        )
    window = get_text(
        language,
        "views.servers.ranges.timeRange",
        "{start}–{end}",
        start=range_obj.start,
        end=range_obj.end,
    )
    if range_obj.start and range_obj.end:
        if range_obj.start == range_obj.end:
            window += get_text(language, "views.servers.ranges.fullDaySuffix", "（24 小时）")
        elif range_obj.end < range_obj.start:
            window += get_text(language, "views.servers.ranges.overnightSuffix", "（跨午夜）")
    return f"{frequency_text} {window}"
