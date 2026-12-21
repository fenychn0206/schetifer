"""Parse persisted global settings into a typed settings object."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, tzinfo
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .models import DEFAULT_DOWN_MESSAGE, DEFAULT_RECOVERY_MESSAGE
from .notification_i18n import (
    DEFAULT_NOTIFICATION_LANGUAGE,
    normalize_notification_language,
)

logger = logging.getLogger(__name__)

DEFAULT_TIMEZONE = "Asia/Shanghai"
DEFAULT_PROBE_INTERVAL = 10
DEFAULT_PROBE_TIMEOUT = 5
DEFAULT_FAILURE_THRESHOLD = 1


def _read(config: Any, key: str, default: Any) -> Any:
    try:
        value = config.get(key, default)
    except Exception:
        return default
    return default if value is None else value


def _read_int(config: Any, key: str, default: int, minimum: int, maximum: int) -> int:
    raw = _read(config, key, default)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, value))


def _read_bool(config: Any, key: str, default: bool) -> bool:
    raw = _read(config, key, default)
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        lowered = raw.strip().lower()
        if lowered in {"1", "true", "yes", "on"}:
            return True
        if lowered in {"0", "false", "no", "off"}:
            return False
    return default


def _read_string(config: Any, key: str, default: str) -> str:
    raw = _read(config, key, default)
    if not isinstance(raw, str):
        return default
    value = raw.strip()
    return value or default


def _read_string_list(config: Any, key: str) -> list[str]:
    raw = _read(config, key, [])
    if not isinstance(raw, (list, tuple, set)):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, str):
            continue
        value = item.strip()
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def system_timezone() -> tzinfo:
    """Return the host's local timezone."""
    local = datetime.now().astimezone().tzinfo
    return local or ZoneInfo("UTC")


def resolve_timezone(name: str) -> tzinfo:
    """Resolve an IANA timezone name, falling back to the system timezone."""
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        logger.warning("无效的时区设置 %r，改用系统时区", name)
        return system_timezone()


def is_valid_timezone(name: str) -> bool:
    """Return whether ``name`` is a known IANA timezone name."""
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        return False
    return True


@dataclass(slots=True)
class Settings:
    """Typed view of the plugin's persisted global settings."""

    target_groups: list[str] = field(default_factory=list)
    timezone_name: str = DEFAULT_TIMEZONE
    timezone: tzinfo = field(default_factory=lambda: ZoneInfo(DEFAULT_TIMEZONE))
    probe_interval: int = DEFAULT_PROBE_INTERVAL
    probe_timeout: int = DEFAULT_PROBE_TIMEOUT
    failure_threshold: int = DEFAULT_FAILURE_THRESHOLD
    notify_on_down: bool = True
    notify_on_recovery: bool = True
    down_message: str = DEFAULT_DOWN_MESSAGE
    recovery_message: str = DEFAULT_RECOVERY_MESSAGE
    notification_language: str = DEFAULT_NOTIFICATION_LANGUAGE

    @classmethod
    def from_config(cls, config: Any) -> Settings:
        raw_timezone = _read(config, "timezone", DEFAULT_TIMEZONE)
        timezone_name = raw_timezone.strip() if isinstance(raw_timezone, str) else DEFAULT_TIMEZONE
        if not timezone_name:
            timezone = system_timezone()
            timezone_name = ""
        else:
            timezone = resolve_timezone(timezone_name)
        return cls(
            target_groups=_read_string_list(config, "target_groups"),
            timezone_name=timezone_name,
            timezone=timezone,
            probe_interval=_read_int(config, "probe_interval", DEFAULT_PROBE_INTERVAL, 1, 3600),
            probe_timeout=_read_int(config, "probe_timeout", DEFAULT_PROBE_TIMEOUT, 1, 120),
            failure_threshold=_read_int(
                config, "failure_threshold", DEFAULT_FAILURE_THRESHOLD, 1, 20
            ),
            notify_on_down=_read_bool(config, "notify_on_down", True),
            notify_on_recovery=_read_bool(config, "notify_on_recovery", True),
            down_message=_read_string(config, "down_message", DEFAULT_DOWN_MESSAGE),
            recovery_message=_read_string(config, "recovery_message", DEFAULT_RECOVERY_MESSAGE),
            notification_language=normalize_notification_language(
                _read(config, "notification_language", DEFAULT_NOTIFICATION_LANGUAGE)
            ),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_groups": list(self.target_groups),
            "timezone": self.timezone_name,
            "probe_interval": self.probe_interval,
            "probe_timeout": self.probe_timeout,
            "failure_threshold": self.failure_threshold,
            "notify_on_down": self.notify_on_down,
            "notify_on_recovery": self.notify_on_recovery,
            "down_message": self.down_message,
            "recovery_message": self.recovery_message,
            "notification_language": self.notification_language,
        }
