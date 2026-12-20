"""Data models and validation for servers and schedule ranges.

All structures in this module are plain JSON-serialisable dataclasses.  The
AstrBot plugin page sends user input to the backend, which normalises and
validates it with :func:`validate_servers_payload` before it is persisted.
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

WEEKDAY_LABELS: tuple[str, ...] = (
    "週一",
    "週二",
    "週三",
    "週四",
    "週五",
    "週六",
    "週日",
)

FREQUENCY_DAILY = "daily"
FREQUENCY_WEEKDAYS = "weekdays"
FREQUENCY_WEEKENDS = "weekends"
FREQUENCY_WEEKLY = "weekly"
FREQUENCIES: tuple[str, ...] = (
    FREQUENCY_DAILY,
    FREQUENCY_WEEKDAYS,
    FREQUENCY_WEEKENDS,
    FREQUENCY_WEEKLY,
)
FREQUENCY_LABELS: dict[str, str] = {
    FREQUENCY_DAILY: "每天",
    FREQUENCY_WEEKDAYS: "工作日",
    FREQUENCY_WEEKENDS: "週末",
    FREQUENCY_WEEKLY: "每週",
}

MODE_PING = "ping"
MODE_GAMEDIG = "gamedig"
MODES: tuple[str, ...] = (MODE_PING, MODE_GAMEDIG)

PING_PROTOCOL_ICMP = "icmp"
PING_PROTOCOL_TCP = "tcp"
PING_PROTOCOLS: tuple[str, ...] = (PING_PROTOCOL_ICMP, PING_PROTOCOL_TCP)

MAX_SERVERS = 100
MAX_RANGES_PER_SERVER = 50

DEFAULT_DOWN_MESSAGE = (
    "🔴 伺服器【{server}】開始重啟／維護，暫時無法連線。\n"
    "時間：{time}\n"
    "計劃：{range}\n"
    "狀態：{status}"
)
DEFAULT_RECOVERY_MESSAGE = "🟢 伺服器【{server}】已恢復上線。\n時間：{time}\n狀態：{status}"
# Kept for backwards compatibility with early drafts of the project.
DEFAULT_REBOOT_MESSAGE = DEFAULT_DOWN_MESSAGE

_TIME_PATTERN = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")


class ValidationError(ValueError):
    """Raised when user supplied server or range data is invalid."""


def new_id() -> str:
    """Return a short random identifier used for servers and ranges."""
    return secrets.token_hex(6)


def normalize_hhmm(value: Any, *, field_name: str = "時間") -> str:
    """Normalise a ``H:MM`` / ``HH:MM`` string to ``HH:MM``.

    Args:
        value: The raw value from JSON or a form.
        field_name: Name used in the error message.

    Raises:
        ValidationError: If the value is not a valid 24 hour time.
    """
    if not isinstance(value, str):
        raise ValidationError(f"{field_name}必須是 HH:MM 格式")
    match = _TIME_PATTERN.match(value)
    if not match:
        raise ValidationError(f"{field_name}必須是 HH:MM 格式，收到：{value!r}")
    hour = int(match.group(1))
    minute = int(match.group(2))
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        raise ValidationError(f"{field_name}超出範圍：{value!r}")
    return f"{hour:02d}:{minute:02d}"


def hhmm_to_minutes(value: str) -> int:
    """Convert a validated ``HH:MM`` string to minutes since midnight."""
    hour, minute = value.split(":", 1)
    return int(hour) * 60 + int(minute)


def _as_bool(value: Any, *, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "on"}:
            return True
        if lowered in {"0", "false", "no", "off", ""}:
            return False
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def _as_optional_port(value: Any, *, field_name: str = "連接埠") -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValidationError(f"{field_name}必須是 1–65535 的整數")
    if isinstance(value, float) and not value.is_integer():
        raise ValidationError(f"{field_name}必須是 1–65535 的整數")
    try:
        port = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name}必須是 1–65535 的整數") from exc
    if not 1 <= port <= 65535:
        raise ValidationError(f"{field_name}必須是 1–65535 的整數")
    return port


def _normalize_days(value: Any) -> list[int]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError("星期設定必須是陣列")
    days: set[int] = set()
    for item in value:
        if isinstance(item, bool):
            raise ValidationError("星期設定只能是 0–6 的整數")
        try:
            day = int(item)
        except (TypeError, ValueError) as exc:
            raise ValidationError("星期設定只能是 0–6 的整數") from exc
        if not 0 <= day <= 6:
            raise ValidationError("星期設定只能是 0–6 的整數")
        days.add(day)
    return sorted(days)


@dataclass(slots=True)
class Range:
    """One daily maintenance window plus its weekly recurrence rule."""

    id: str = field(default_factory=new_id)
    start: str = "04:00"
    end: str = "05:00"
    frequency: str = FREQUENCY_DAILY
    days: list[int] = field(default_factory=list)
    enabled: bool = True

    @classmethod
    def from_dict(cls, data: Any) -> Range:
        """Build a validated range from a dictionary."""
        if not isinstance(data, dict):
            raise ValidationError("計劃範圍必須是物件")
        raw_id = data.get("id")
        range_id = raw_id.strip() if isinstance(raw_id, str) else ""
        start = normalize_hhmm(data.get("start", "04:00"), field_name="開始時間")
        end = normalize_hhmm(data.get("end", "05:00"), field_name="結束時間")
        frequency = str(data.get("frequency", FREQUENCY_DAILY)).strip().lower()
        if frequency not in FREQUENCIES:
            raise ValidationError(f"不支援的頻率 {frequency!r}，可用值：{', '.join(FREQUENCIES)}")
        days = _normalize_days(data.get("days"))
        if frequency == FREQUENCY_WEEKLY and not days:
            raise ValidationError("每週模式至少需要選擇一個星期")
        return cls(
            id=range_id or new_id(),
            start=start,
            end=end,
            frequency=frequency,
            days=days,
            enabled=_as_bool(data.get("enabled"), default=True),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "enabled": self.enabled,
            "start": self.start,
            "end": self.end,
            "frequency": self.frequency,
            "days": list(self.days),
        }

    def _qualifies(self, weekday: int) -> bool:
        if self.frequency == FREQUENCY_DAILY:
            return True
        if self.frequency == FREQUENCY_WEEKDAYS:
            return weekday < 5
        if self.frequency == FREQUENCY_WEEKENDS:
            return weekday >= 5
        if self.frequency == FREQUENCY_WEEKLY:
            return weekday in self.days
        return False

    def _start_seconds(self) -> int:
        return hhmm_to_minutes(self.start) * 60

    def _end_seconds(self) -> int:
        return hhmm_to_minutes(self.end) * 60

    def is_active(self, now: datetime) -> bool:
        """Return whether ``now`` falls inside this range's window.

        Windows are inclusive of ``start`` and exclusive of ``end``.  If
        ``end <= start`` the window crosses midnight and belongs to the
        weekday on which it started.  ``end == start`` means 24 hours.
        """
        now_seconds = now.hour * 3600 + now.minute * 60 + now.second
        start = self._start_seconds()
        end = self._end_seconds()
        if end > start:
            return self._qualifies(now.weekday()) and start <= now_seconds < end
        # Overnight / 24-hour window: the start weekday owns the whole window.
        if now_seconds >= start:
            return self._qualifies(now.weekday())
        if now_seconds < end:
            return self._qualifies((now.weekday() - 1) % 7)
        return False

    def next_start(self, now: datetime) -> datetime:
        """Return the next future time at which this range starts."""
        start_hour, start_minute = (int(part) for part in self.start.split(":", 1))
        for offset in range(0, 9):
            day = now.date() + timedelta(days=offset)
            candidate = now.replace(
                year=day.year,
                month=day.month,
                day=day.day,
                hour=start_hour,
                minute=start_minute,
                second=0,
                microsecond=0,
            )
            if candidate > now and self._qualifies(candidate.weekday()):
                return candidate
        # Every frequency includes at least one weekday, so this is unreachable
        # in practice; raise instead of returning a misleading timestamp.
        raise ValueError("找不到未來的計劃開始時間")

    def describe(self) -> str:
        """Return a short human readable description used in messages."""
        if self.frequency == FREQUENCY_WEEKLY:
            day_text = "、".join(WEEKDAY_LABELS[day] for day in self.days)
            frequency_text = f"每週（{day_text}）"
        else:
            frequency_text = FREQUENCY_LABELS[self.frequency]
        window = f"{self.start}–{self.end}"
        if self.end == self.start:
            window += "（24 小時）"
        elif hhmm_to_minutes(self.end) <= hhmm_to_minutes(self.start):
            window += "（跨午夜）"
        return f"{frequency_text} {window}"


@dataclass(slots=True)
class Server:
    """A monitored server and its schedule ranges."""

    id: str = field(default_factory=new_id)
    name: str = ""
    enabled: bool = True
    mode: str = MODE_PING
    host: str = ""
    port: int | None = None
    game: str = ""
    ping_protocol: str = PING_PROTOCOL_ICMP
    ranges: list[Range] = field(default_factory=list)
    down_message: str = ""
    recovery_message: str = ""

    @classmethod
    def from_dict(cls, data: Any) -> Server:
        """Build a validated server from a dictionary."""
        if not isinstance(data, dict):
            raise ValidationError("伺服器必須是物件")
        raw_id = data.get("id")
        server_id = raw_id.strip() if isinstance(raw_id, str) else ""
        name = str(data.get("name", "") or "").strip()
        if not name:
            raise ValidationError("伺服器名稱不能為空")
        mode = str(data.get("mode", MODE_PING) or MODE_PING).strip().lower()
        if mode not in MODES:
            raise ValidationError(f"不支援的監控模式 {mode!r}")
        host = str(data.get("host", "") or "").strip()
        if not host:
            raise ValidationError("主機位址不能為空")
        port = _as_optional_port(data.get("port"))
        ping_protocol = (
            str(data.get("ping_protocol", PING_PROTOCOL_ICMP) or PING_PROTOCOL_ICMP).strip().lower()
        )
        if ping_protocol not in PING_PROTOCOLS:
            raise ValidationError(f"不支援的 Ping 方式 {ping_protocol!r}")
        game = str(data.get("game", "") or "").strip()
        if mode == MODE_GAMEDIG:
            if port is None:
                raise ValidationError("GameDig 模式需要設定連接埠")
            if not game:
                raise ValidationError("GameDig 模式需要設定遊戲類型（GameDig game id）")
        elif mode == MODE_PING and ping_protocol == PING_PROTOCOL_TCP and port is None:
            raise ValidationError("TCP Ping 模式需要設定連接埠")

        raw_ranges = data.get("ranges", [])
        if raw_ranges is None:
            raw_ranges = []
        if not isinstance(raw_ranges, list):
            raise ValidationError("計劃範圍必須是陣列")
        if len(raw_ranges) > MAX_RANGES_PER_SERVER:
            raise ValidationError(f"每個伺服器最多只能設定 {MAX_RANGES_PER_SERVER} 個範圍")
        ranges: list[Range] = []
        seen_range_ids: set[str] = set()
        for index, raw_range in enumerate(raw_ranges):
            try:
                current = Range.from_dict(raw_range)
            except ValidationError as exc:
                raise ValidationError(f"第 {index + 1} 個計劃範圍：{exc}") from exc
            if current.id in seen_range_ids:
                current.id = new_id()
            seen_range_ids.add(current.id)
            ranges.append(current)

        return cls(
            id=server_id or new_id(),
            name=name,
            enabled=_as_bool(data.get("enabled"), default=True),
            mode=mode,
            host=host,
            port=port,
            game=game,
            ping_protocol=ping_protocol,
            ranges=ranges,
            down_message=str(data.get("down_message", "") or "").strip(),
            recovery_message=str(data.get("recovery_message", "") or "").strip(),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "enabled": self.enabled,
            "mode": self.mode,
            "host": self.host,
            "port": self.port,
            "game": self.game,
            "ping_protocol": self.ping_protocol,
            "ranges": [current.to_dict() for current in self.ranges],
            "down_message": self.down_message,
            "recovery_message": self.recovery_message,
        }

    @property
    def label(self) -> str:
        return self.name or self.host or self.id


def validate_servers_payload(raw: Any) -> tuple[list[Server], list[str]]:
    """Validate the whole server payload from the plugin page.

    Returns:
        A tuple of ``(valid_servers, errors)``.  Invalid entries are skipped and
        described in ``errors`` so the page can show every problem at once.
    """
    if raw is None:
        return [], []
    if not isinstance(raw, list):
        return [], ["伺服器資料必須是陣列"]
    servers: list[Server] = []
    errors: list[str] = []
    seen_ids: set[str] = set()
    for index, item in enumerate(raw):
        try:
            server = Server.from_dict(item)
        except ValidationError as exc:
            errors.append(f"第 {index + 1} 個伺服器：{exc}")
            continue
        if server.id in seen_ids:
            errors.append(f"第 {index + 1} 個伺服器：伺服器 ID 重複（{server.id}）")
            continue
        seen_ids.add(server.id)
        servers.append(server)
        if len(servers) > MAX_SERVERS:
            errors.append(f"最多只能設定 {MAX_SERVERS} 個伺服器，超出的已忽略")
            break
    return servers, errors
