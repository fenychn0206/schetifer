"""JSON persistence for servers and runtime notification state."""

from __future__ import annotations

import json
import logging
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import Server, validate_servers_payload

logger = logging.getLogger(__name__)


def _read_json(path: Path) -> Any:
    """Read JSON from ``path``; return ``None`` when it does not exist."""
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)


def _quarantine(path: Path, reason: str) -> None:
    """Keep a broken file around for debugging instead of silently overwriting it."""
    suffix = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = path.with_name(f"{path.name}.corrupt-{suffix}")
    try:
        path.replace(target)
        logger.error("数据文件 %s %s，已备份为 %s", path, reason, target)
    except OSError as exc:  # pragma: no cover - filesystem failure
        logger.error("数据文件 %s %s，且无法备份：%s", path, reason, exc)


class ServerStore:
    """Load and save the plugin page's server definitions."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load(self) -> list[Server]:
        try:
            raw = _read_json(self.path)
        except (OSError, json.JSONDecodeError) as exc:
            logger.error("读取服务器保存失败：%s", exc)
            if self.path.exists():
                _quarantine(self.path, "无法解析")
            return []
        if raw is None:
            return []
        servers, errors = validate_servers_payload(raw)
        for message in errors:
            logger.warning("服务器配置有误：%s", message)
        return servers

    def save(self, servers: list[Server]) -> None:
        payload = [server.to_dict() for server in servers]
        _, errors = validate_servers_payload(payload)
        if errors:
            raise ValueError("；".join(errors))
        _atomic_write_json(self.path, payload)

    def exists(self) -> bool:
        return self.path.exists()


class SettingsStore:
    """Load and save the plugin page's global settings."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load(self) -> dict[str, Any] | None:
        try:
            raw = _read_json(self.path)
        except (OSError, json.JSONDecodeError) as exc:
            logger.error("读取全局设置失败：%s", exc)
            if self.path.exists():
                _quarantine(self.path, "无法解析")
            return None
        if raw is None:
            return None
        if not isinstance(raw, dict):
            logger.error("全局设置格式错误，已忽略")
            if self.path.exists():
                _quarantine(self.path, "格式错误")
            return None
        return raw

    def save(self, settings: dict[str, Any]) -> None:
        if not isinstance(settings, dict):
            raise ValueError("全局设置必须是对象")
        _atomic_write_json(self.path, settings)

    def exists(self) -> bool:
        return self.path.exists()


@dataclass(slots=True)
class ServerState:
    """Runtime state for one server, persisted across plugin reloads."""

    failures: int = 0
    outage: bool = False
    outage_started_at: str | None = None
    last_probe_at: str | None = None
    last_result: str | None = None
    last_error: str | None = None
    last_error_code: str | None = None
    recovery_notified_at: str | None = None

    @classmethod
    def from_dict(cls, raw: Any) -> ServerState:
        if not isinstance(raw, dict):
            return cls()
        try:
            failures = max(0, int(raw.get("failures", 0) or 0))
        except (TypeError, ValueError):
            failures = 0
        return cls(
            failures=failures,
            outage=bool(raw.get("outage", False)),
            outage_started_at=_optional_str(raw.get("outage_started_at")),
            last_probe_at=_optional_str(raw.get("last_probe_at")),
            last_result=_optional_str(raw.get("last_result")),
            last_error=_optional_str(raw.get("last_error")),
            last_error_code=_optional_str(raw.get("last_error_code")),
            recovery_notified_at=_optional_str(raw.get("recovery_notified_at")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "failures": self.failures,
            "outage": self.outage,
            "outage_started_at": self.outage_started_at,
            "last_probe_at": self.last_probe_at,
            "last_result": self.last_result,
            "last_error": self.last_error,
            "last_error_code": self.last_error_code,
            "recovery_notified_at": self.recovery_notified_at,
        }

    def reset_outage(self) -> None:
        self.failures = 0
        self.outage = False
        self.outage_started_at = None


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


class StateStore:
    """Load and save per-server runtime state."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load(self) -> dict[str, ServerState]:
        try:
            raw = _read_json(self.path)
        except (OSError, json.JSONDecodeError) as exc:
            logger.error("读取运行状态失败：%s", exc)
            if self.path.exists():
                _quarantine(self.path, "无法解析")
            return {}
        if raw is None:
            return {}
        if not isinstance(raw, dict):
            logger.error("运行状态格式错误，已忽略")
            return {}
        return {
            str(server_id): ServerState.from_dict(value)
            for server_id, value in raw.items()
            if isinstance(server_id, str) and server_id
        }

    def save(self, states: dict[str, ServerState]) -> None:
        payload = {str(key): value.to_dict() for key, value in states.items()}
        _atomic_write_json(self.path, payload)
