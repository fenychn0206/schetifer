"""Bounded, structured activity log exposed on the plugin page.

Entries store a stable event code plus optional server / target identifiers and
parameters instead of translated prose.  The plugin page renders the message in
its current language, so switching languages re-renders existing history.
"""

from __future__ import annotations

import logging
import secrets
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .store import atomic_write_json, quarantine, read_json

logger = logging.getLogger(__name__)

DEFAULT_MAX_ENTRIES = 500
MAX_PARAMS = 20
MAX_PARAM_LENGTH = 1000

LOG_LEVEL_INFO = "info"
LOG_LEVEL_WARNING = "warning"
LOG_LEVEL_ERROR = "error"
LOG_LEVELS: tuple[str, ...] = (LOG_LEVEL_INFO, LOG_LEVEL_WARNING, LOG_LEVEL_ERROR)

LOG_EVENT_PLUGIN_STARTED = "plugin_started"
LOG_EVENT_PLUGIN_STARTED_WITHOUT_TARGETS = "plugin_started_without_targets"
LOG_EVENT_PLUGIN_STOPPED = "plugin_stopped"
LOG_EVENT_CONFIG_SAVED = "config_saved"
LOG_EVENT_MONITOR_LOOP_ERROR = "monitor_loop_error"
LOG_EVENT_STATE_SAVE_ERROR = "state_save_error"
LOG_EVENT_SERVER_ONLINE = "server_online"
LOG_EVENT_SERVER_OFFLINE = "server_offline"
LOG_EVENT_SERVER_ERROR = "server_error"
LOG_EVENT_PROBE_EXCEPTION = "probe_exception"
LOG_EVENT_NOTIFICATION_SENT = "notification_sent"
LOG_EVENT_NOTIFICATION_FAILED = "notification_failed"
LOG_EVENT_NOTIFICATION_TARGET_MISSING = "notification_target_missing"
LOG_EVENT_NOTIFICATION_NO_TARGETS = "notification_no_targets"
LOG_EVENT_NOTIFICATION_DISPATCH_FAILED = "notification_dispatch_failed"
LOG_EVENTS: tuple[str, ...] = (
    LOG_EVENT_PLUGIN_STARTED,
    LOG_EVENT_PLUGIN_STARTED_WITHOUT_TARGETS,
    LOG_EVENT_PLUGIN_STOPPED,
    LOG_EVENT_CONFIG_SAVED,
    LOG_EVENT_MONITOR_LOOP_ERROR,
    LOG_EVENT_STATE_SAVE_ERROR,
    LOG_EVENT_SERVER_ONLINE,
    LOG_EVENT_SERVER_OFFLINE,
    LOG_EVENT_SERVER_ERROR,
    LOG_EVENT_PROBE_EXCEPTION,
    LOG_EVENT_NOTIFICATION_SENT,
    LOG_EVENT_NOTIFICATION_FAILED,
    LOG_EVENT_NOTIFICATION_TARGET_MISSING,
    LOG_EVENT_NOTIFICATION_NO_TARGETS,
    LOG_EVENT_NOTIFICATION_DISPATCH_FAILED,
)


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _sanitize_params(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    params: dict[str, Any] = {}
    for key, value in raw.items():
        if len(params) >= MAX_PARAMS:
            break
        name = str(key).strip()
        if not name or value is None:
            continue
        if isinstance(value, (bool, int, float)):
            params[name] = value
        else:
            text = str(value)
            if len(text) > MAX_PARAM_LENGTH:
                text = f"{text[: MAX_PARAM_LENGTH - 1]}…"
            params[name] = text
    return params


@dataclass(slots=True)
class LogEntry:
    """One activity log record."""

    id: str = field(default_factory=lambda: secrets.token_hex(8))
    timestamp: str = ""
    level: str = LOG_LEVEL_INFO
    event: str = ""
    server_id: str | None = None
    server_name: str | None = None
    target_umo: str | None = None
    params: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: Any) -> LogEntry:
        data = raw if isinstance(raw, dict) else {}
        level = str(data.get("level", LOG_LEVEL_INFO) or "").strip().lower()
        if level not in LOG_LEVELS:
            level = LOG_LEVEL_INFO
        return cls(
            id=_optional_text(data.get("id")) or secrets.token_hex(8),
            timestamp=_optional_text(data.get("timestamp")) or "",
            level=level,
            event=_optional_text(data.get("event")) or "unknown",
            server_id=_optional_text(data.get("server_id")),
            server_name=_optional_text(data.get("server_name")),
            target_umo=_optional_text(data.get("target_umo")),
            params=_sanitize_params(data.get("params")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "level": self.level,
            "event": self.event,
            "server_id": self.server_id,
            "server_name": self.server_name,
            "target_umo": self.target_umo,
            "params": dict(self.params),
        }


class ActivityLog:
    """A bounded activity log persisted as a JSON array.

    Logging must never take down monitoring, so persistence failures are
    reported through the module logger and the in-memory entry is kept.
    """

    def __init__(self, path: Path, max_entries: int = DEFAULT_MAX_ENTRIES) -> None:
        self.path = Path(path)
        self.max_entries = max(1, int(max_entries))
        self._lock = threading.Lock()
        self._entries = self._load()

    def _load(self) -> list[LogEntry]:
        try:
            raw = read_json(self.path)
        except (OSError, ValueError) as exc:
            logger.error("读取活动日志失败：%s", exc)
            if self.path.exists():
                quarantine(self.path, "无法解析")
            return []
        if raw is None:
            return []
        if not isinstance(raw, list):
            logger.error("活动日志格式错误，已忽略")
            if self.path.exists():
                quarantine(self.path, "格式错误")
            return []
        entries = [LogEntry.from_dict(item) for item in raw if isinstance(item, dict)]
        if len(entries) > self.max_entries:
            entries = entries[-self.max_entries :]
        return entries

    def _persist_locked(self) -> None:
        try:
            atomic_write_json(self.path, [entry.to_dict() for entry in self._entries])
        except Exception:
            logger.exception("保存活动日志失败")

    def record(
        self,
        level: str,
        event: str,
        *,
        server_id: str | None = None,
        server_name: str | None = None,
        target_umo: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> LogEntry:
        """Append one entry and persist the bounded list."""
        normalized_level = str(level).strip().lower()
        if normalized_level not in LOG_LEVELS:
            normalized_level = LOG_LEVEL_INFO
        entry = LogEntry(
            timestamp=datetime.now(UTC).isoformat(timespec="seconds"),
            level=normalized_level,
            event=str(event or "unknown").strip() or "unknown",
            server_id=_optional_text(server_id),
            server_name=_optional_text(server_name),
            target_umo=_optional_text(target_umo),
            params=_sanitize_params(params),
        )
        with self._lock:
            self._entries.append(entry)
            if len(self._entries) > self.max_entries:
                del self._entries[: len(self._entries) - self.max_entries]
            self._persist_locked()
        return entry

    def entries(self) -> list[LogEntry]:
        """Return entries in chronological order."""
        with self._lock:
            return list(self._entries)

    def recent(self, limit: int | None = None) -> list[LogEntry]:
        """Return entries newest first, optionally capped at ``limit``."""
        with self._lock:
            entries = list(self._entries)
        if limit is not None:
            cap = max(0, int(limit))
            entries = entries[-cap:] if cap else []
        entries.reverse()
        return entries

    @property
    def total(self) -> int:
        with self._lock:
            return len(self._entries)
