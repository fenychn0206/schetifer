"""Discover AstrBot sessions that can be selected as notification targets.

The discovery approach is inspired by ``astrbot_plugin_broadcast`` by
TonyV2Intl (MIT): combine the platform adapters' in-memory session scene cache,
the known UMOs stored in AstrBot's database, and (on explicit refresh) the
aiocqhttp group/friend list.  All database access is read-only.
"""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

UMO_PATTERN = re.compile(r"^[^:\s]+:[^:\s]+:.+$")
GROUP_MESSAGE_TYPE = "GroupMessage"
FRIEND_MESSAGE_TYPE = "FriendMessage"
NON_BROADCAST_PLATFORMS = {"webchat", "unknown", ""}
DB_UMO_LIMIT = 5000
REMOTE_REFRESH_TIMEOUT = 8.0


def is_valid_umo(umo: str) -> bool:
    """Return whether ``umo`` looks like ``platform:message_type:session_id``."""
    return bool(UMO_PATTERN.match(str(umo or "")))


def split_umo(umo: str) -> tuple[str, str, str]:
    """Split a UMO into ``(platform, message_type, session_id)``."""
    parts = str(umo or "").split(":", 2)
    if len(parts) < 3:
        return (
            parts[0] if parts else "",
            parts[1] if len(parts) > 1 else "",
            str(umo or ""),
        )
    return parts[0], parts[1], parts[2]


def parse_umo_list(raw: Any, field_name: str = "target_groups") -> list[str]:
    """Validate and deduplicate a list of UMOs from the plugin page."""
    items: list[str] = []
    if isinstance(raw, str):
        raw = [line.strip() for line in raw.splitlines()]
    if not isinstance(raw, list):
        return items
    for item in raw:
        value = str(item or "").strip()
        if not value:
            continue
        if not is_valid_umo(value):
            raise ValueError(
                f"{field_name} 中的「{value}」不是合法的 UMO，应形如 平台ID:GroupMessage:会话ID"
            )
        if value not in items:
            items.append(value)
    return items


@dataclass(slots=True)
class SessionInfo:
    """One discovered AstrBot session."""

    umo: str
    platform: str
    message_type: str
    session_id: str
    display_name: str = ""
    adapter: str = ""
    sources: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "umo": self.umo,
            "platform": self.platform,
            "adapter": self.adapter or self.platform,
            "message_type": self.message_type,
            "session_id": self.session_id,
            "display_name": self.display_name or self.session_id,
            "sources": list(self.sources),
        }


class SessionDirectory:
    """Collect known sessions for the target-session picker."""

    def __init__(self, context: Any) -> None:
        self.context = context

    async def collect(self, refresh: bool = False) -> list[SessionInfo]:
        """Return all known sessions, optionally querying aiocqhttp remotely."""
        found: dict[str, SessionInfo] = {}
        adapter_names = self._adapter_name_map()

        def add(umo: str, name: str = "", source: str = "") -> None:
            if not is_valid_umo(umo):
                return
            platform, message_type, session_id = split_umo(umo)
            if platform in NON_BROADCAST_PLATFORMS:
                return
            item = found.get(umo)
            if item is None:
                item = SessionInfo(
                    umo=umo,
                    platform=platform,
                    message_type=message_type,
                    session_id=session_id,
                    adapter=adapter_names.get(platform, ""),
                )
                found[umo] = item
            if name and not item.display_name:
                item.display_name = name
            if source and source not in item.sources:
                item.sources.append(source)

        for session in self._adapter_sessions():
            add(session["umo"], session.get("name", ""), "adapter")

        for umo, name in await self._db_sessions():
            add(umo, name, "database")

        if refresh:
            for session in await self._sync_aiocqhttp():
                add(session["umo"], session.get("name", ""), "aiocqhttp")

        return sorted(
            found.values(),
            key=lambda item: (
                item.platform,
                item.message_type,
                item.display_name or item.session_id,
            ),
        )

    # ------------------------------------------------------------------
    # Platform adapters
    # ------------------------------------------------------------------
    def _platform_instances(self) -> list[Any]:
        manager = getattr(self.context, "platform_manager", None)
        if manager is None:
            return []
        getter = getattr(manager, "get_insts", None)
        if callable(getter):
            try:
                return list(getter())
            except Exception:
                return []
        instances = getattr(manager, "platform_insts", None)
        return list(instances) if isinstance(instances, list) else []

    def _adapter_name_map(self) -> dict[str, str]:
        """Map platform instance IDs to their adapter type names."""
        mapping: dict[str, str] = {}
        for instance in self._platform_instances():
            try:
                meta = instance.meta()
            except Exception:
                continue
            platform_id = str(getattr(meta, "id", "") or "")
            name = str(getattr(meta, "name", "") or "")
            if platform_id and name:
                mapping[platform_id] = name
        return mapping

    def _adapter_sessions(self) -> list[dict[str, str]]:
        """Read sessions cached in platform adapters (duck-typed)."""
        result: list[dict[str, str]] = []
        for instance in self._platform_instances():
            try:
                platform_id = str(instance.meta().id or "")
            except Exception:
                continue
            scenes = getattr(instance, "_session_scene", None)
            if not isinstance(scenes, dict):
                continue
            for session_id, scene in list(scenes.items()):
                if scene == "group":
                    message_type = GROUP_MESSAGE_TYPE
                elif scene in {"friend", "private"}:
                    message_type = FRIEND_MESSAGE_TYPE
                else:
                    continue
                result.append({"umo": f"{platform_id}:{message_type}:{session_id}"})
        return result

    async def _sync_aiocqhttp(self) -> list[dict[str, str]]:
        """Ask aiocqhttp for the current group and friend lists."""
        collected: list[dict[str, str]] = []
        for instance in self._platform_instances():
            try:
                meta = instance.meta()
            except Exception:
                continue
            if str(getattr(meta, "name", "") or "") != "aiocqhttp":
                continue
            platform_id = str(getattr(meta, "id", "") or "")
            if not platform_id:
                continue
            try:
                client = instance.get_client()
            except Exception:
                client = None
            if client is None:
                continue
            api = getattr(client, "api", None)
            call_action = getattr(api, "call_action", None)
            if not callable(call_action):
                continue
            for action, message_type in (
                ("get_group_list", GROUP_MESSAGE_TYPE),
                ("get_friend_list", FRIEND_MESSAGE_TYPE),
            ):
                try:
                    rows = await asyncio.wait_for(
                        call_action(action),
                        timeout=REMOTE_REFRESH_TIMEOUT,
                    )
                except Exception as exc:
                    logger.debug("读取 %s 会话失败：%s", action, exc)
                    continue
                if not isinstance(rows, list):
                    continue
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    session_id = row.get("group_id") or row.get("user_id")
                    if session_id is None:
                        continue
                    name = str(row.get("group_name") or row.get("nickname") or "")
                    collected.append(
                        {
                            "umo": f"{platform_id}:{message_type}:{session_id}",
                            "name": name,
                        }
                    )
        return collected

    # ------------------------------------------------------------------
    # Database
    # ------------------------------------------------------------------
    async def _db_sessions(self) -> list[tuple[str, str]]:
        """Read known UMOs and display names from AstrBot's database."""
        try:
            from sqlalchemy import text as sql_text
        except Exception:
            return []
        try:
            db = self.context.get_db()
        except Exception:
            return []
        if db is None:
            return []

        queries = (
            "SELECT DISTINCT umo FROM conversations_v3 WHERE umo IS NOT NULL AND umo != ''",
            # Older AstrBot installations used conversations.user_id as the UMO.
            "SELECT DISTINCT user_id FROM conversations "
            "WHERE user_id IS NOT NULL AND user_id != ''",
            "SELECT DISTINCT umo FROM umo_senders WHERE umo IS NOT NULL AND umo != ''",
            "SELECT DISTINCT umo FROM umo_aliases WHERE umo IS NOT NULL AND umo != ''",
        )
        seen: dict[str, None] = {}
        for sql in queries:
            try:
                async with db.get_db() as session:
                    result = await session.execute(sql_text(sql))
                    for row in result.fetchall():
                        umo = str(row[0])
                        if umo:
                            seen.setdefault(umo, None)
            except Exception as exc:
                logger.debug("查询会话来源失败：%s", exc)
            if len(seen) >= DB_UMO_LIMIT:
                break

        names: dict[str, str] = {}
        try:
            async with db.get_db() as session:
                result = await session.execute(
                    sql_text(
                        "SELECT umo, COALESCE(NULLIF(user_alias, ''), "
                        "NULLIF(auto_name, ''), '') FROM umo_aliases"
                    )
                )
                for row in result.fetchall():
                    umo, name = str(row[0]), str(row[1] or "")
                    if name:
                        names[umo] = name
        except Exception:
            pass

        umos = list(seen)[:DB_UMO_LIMIT]
        return [(umo, names.get(umo, "")) for umo in umos]
