"""AstrBot entry point for the schetifer scheduled restart notifier."""

from __future__ import annotations

import asyncio
import contextlib
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import MessageChain
from astrbot.api.star import Context, Star
from astrbot.api.util import get_astrbot_plugin_data_path
from astrbot.api.web import error_response, json_response, request

from .astrbot_plugin_schetifer.engine import (
    EVENT_DOWN,
    EVENT_RECOVERY,
    MonitorEngine,
    NotificationEvent,
)
from .astrbot_plugin_schetifer.messages import (
    PLACEHOLDERS,
    format_status,
    render_down_message,
    render_recovery_message,
)
from .astrbot_plugin_schetifer.models import (
    DEFAULT_DOWN_MESSAGE,
    DEFAULT_RECOVERY_MESSAGE,
    FREQUENCY_LABELS,
    MODE_GAMEDIG,
    MODE_PING,
    MODES,
    PING_PROTOCOL_ICMP,
    PING_PROTOCOL_TCP,
    WEEKDAY_LABELS,
    Server,
    ValidationError,
    validate_servers_payload,
)
from .astrbot_plugin_schetifer.monitor import (
    STATE_OFFLINE,
    STATE_ONLINE,
    MonitorResult,
    probe,
)
from .astrbot_plugin_schetifer.schedule import (
    active_ranges,
    is_in_schedule,
    next_window_start,
)
from .astrbot_plugin_schetifer.session_directory import SessionDirectory, parse_umo_list
from .astrbot_plugin_schetifer.settings import Settings
from .astrbot_plugin_schetifer.store import ServerState, ServerStore, StateStore

PLUGIN_NAME = "astrbot_plugin_schetifer"
TICK_SECONDS = 1.0
GAMEDIG_SUGGESTIONS: tuple[dict[str, str], ...] = (
    {"value": "minecraft", "label": "Minecraft (Java)"},
    {"value": "minecraftbedrock", "label": "Minecraft (Bedrock)"},
    {"value": "teamfortress2", "label": "Team Fortress 2"},
    {"value": "csgo", "label": "Counter-Strike: Global Offensive"},
    {"value": "counterstrike2", "label": "Counter-Strike 2"},
    {"value": "rust", "label": "Rust"},
    {"value": "valheim", "label": "Valheim"},
    {"value": "projectzomboid", "label": "Project Zomboid"},
    {"value": "garrysmod", "label": "Garry's Mod"},
    {"value": "l4d2", "label": "Left 4 Dead 2"},
    {"value": "squad", "label": "Squad"},
    {"value": "unturned", "label": "Unturned"},
)


class SchetiferPlugin(Star):
    """Notify configured target sessions when a server goes down inside a schedule."""

    def __init__(self, context: Context, config: AstrBotConfig | None = None) -> None:
        super().__init__(context)
        self.context = context
        self.config: Any = config if config is not None else {}

        data_dir = Path(get_astrbot_plugin_data_path()) / PLUGIN_NAME
        self.server_store = ServerStore(data_dir / "servers.json")
        self.state_store = StateStore(data_dir / "state.json")

        self.settings = Settings.from_config(self.config)
        servers = self.server_store.load()
        states = self.state_store.load()
        self.engine = MonitorEngine(self.settings, servers, states)
        self.session_directory = SessionDirectory(self.context)

        self._state_lock = asyncio.Lock()
        self._loop_task: asyncio.Task[None] | None = None
        self._probe_tasks: dict[str, asyncio.Task[None]] = {}
        self._tick_seconds = TICK_SECONDS
        self._register_web_apis()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def initialize(self) -> None:
        if self._loop_task is None or self._loop_task.done():
            self._loop_task = asyncio.create_task(
                self._monitor_loop(),
                name=f"{PLUGIN_NAME}-monitor",
            )
        if self.settings.target_groups:
            logger.info(
                "schetifer 已启动：%s 个服务器，通知 %s 个会话",
                len(self.engine.servers),
                len(self.settings.target_groups),
            )
        else:
            logger.warning(
                "schetifer 已启动，但尚未选择通知目标会话；服务器仍会被监控，但通知不会发送。"
            )

    async def terminate(self) -> None:
        if self._loop_task is not None:
            self._loop_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._loop_task
            self._loop_task = None
        tasks = list(self._probe_tasks.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._probe_tasks.clear()
        self._save_state()

    # ------------------------------------------------------------------
    # Monitoring loop
    # ------------------------------------------------------------------
    async def _monitor_loop(self) -> None:
        while True:
            try:
                now = datetime.now(self.settings.timezone)
                monotonic = time.monotonic()
                for server in list(self.engine.servers):
                    if server.id in self._probe_tasks:
                        continue
                    if not self.engine.is_probe_due(server, now, monotonic):
                        continue
                    task = asyncio.create_task(
                        self._run_probe(server),
                        name=f"{PLUGIN_NAME}-probe-{server.id}",
                    )
                    self._probe_tasks[server.id] = task
                    task.add_done_callback(
                        lambda _task, server_id=server.id: self._probe_tasks.pop(server_id, None)
                    )
                await asyncio.sleep(self._tick_seconds)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("schetifer 监控循环发生错误，5 秒后重试")
                await asyncio.sleep(5)

    async def _run_probe(self, server: Server) -> None:
        try:
            result = await probe(server, float(self.settings.probe_timeout))
            async with self._state_lock:
                current = next(
                    (item for item in self.engine.servers if item.id == server.id),
                    None,
                )
                if current is None or not current.enabled:
                    return
                now = datetime.now(self.settings.timezone)
                events = self.engine.process_result(current, result, now)
                self.engine.mark_probed(current.id, time.monotonic())
                self._save_state()
            for event in events:
                try:
                    await self._dispatch(event)
                except Exception:
                    logger.exception("schetifer 发送通知时发生错误")
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("schetifer 探测服务器 %s 时发生错误", server.label)

    def _save_state(self) -> None:
        try:
            self.state_store.save(self.engine.states)
        except Exception:
            logger.exception("schetifer 保存运行状态失败")

    async def _dispatch(self, event: NotificationEvent) -> None:
        if event.kind == EVENT_DOWN:
            text = render_down_message(
                server=event.server,
                result=event.result,
                now=event.occurred_at,
                active_range=event.active_range,
                default_template=self.settings.down_message,
            )
        elif event.kind == EVENT_RECOVERY:
            text = render_recovery_message(
                server=event.server,
                result=event.result,
                now=event.occurred_at,
                active_range=event.active_range,
                default_template=self.settings.recovery_message,
            )
        else:  # pragma: no cover - only known event kinds are produced
            return
        sent, failed = await self._send_to_groups(text)
        logger.info(
            "schetifer 已处理服务器 %s 的 %s 通知：成功 %s，失败 %s",
            event.server.label,
            event.kind,
            sent,
            failed,
        )

    async def _send_to_groups(self, text: str) -> tuple[int, int]:
        groups = self.settings.target_groups
        if not groups:
            logger.warning("schetifer 尚未设置通知目标会话，通知内容：%s", text)
            return 0, 0
        sent = 0
        failed = 0
        for umo in groups:
            try:
                chain = MessageChain().message(text)
                matched = await self.context.send_message(umo, chain)
                if matched:
                    sent += 1
                else:
                    failed += 1
                    logger.warning("schetifer 找不到 UMO %s 对应的平台", umo)
            except Exception:
                failed += 1
                logger.exception("schetifer 发送通知到 %s 失败", umo)
        return sent, failed

    # ------------------------------------------------------------------
    # Plugin page Web API
    # ------------------------------------------------------------------
    def _register_web_apis(self) -> None:
        self.context.register_web_api(
            f"/{PLUGIN_NAME}/servers",
            self.api_get_snapshot,
            ["GET"],
            "获取服务器、运行状态与全局设置",
        )
        self.context.register_web_api(
            f"/{PLUGIN_NAME}/servers",
            self.api_save_servers,
            ["POST"],
            "保存服务器、计划范围、目标会话与全局模板",
        )
        self.context.register_web_api(
            f"/{PLUGIN_NAME}/sessions",
            self.api_get_sessions,
            ["GET"],
            "获取可选的广播目标会话",
        )
        self.context.register_web_api(
            f"/{PLUGIN_NAME}/sessions/refresh",
            self.api_refresh_sessions,
            ["POST"],
            "刷新广播目标会话列表",
        )
        self.context.register_web_api(
            f"/{PLUGIN_NAME}/probe",
            self.api_probe_server,
            ["POST"],
            "立即测试一台服务器的监控配置",
        )
        self.context.register_web_api(
            f"/{PLUGIN_NAME}/test-notification",
            self.api_test_notification,
            ["POST"],
            "发送测试通知到已设置的目标会话",
        )

    def _refresh_runtime_settings(self) -> None:
        """Apply config edits made from the plugin page to the live settings."""
        refreshed = Settings.from_config(self.config)
        for field_name in (
            "target_groups",
            "timezone_name",
            "timezone",
            "probe_interval",
            "probe_timeout",
            "failure_threshold",
            "notify_on_down",
            "notify_on_recovery",
            "down_message",
            "recovery_message",
        ):
            setattr(self.settings, field_name, getattr(refreshed, field_name))
        self.engine.settings = self.settings

    def _session_payload(self, sessions) -> dict[str, Any]:
        return {
            "sessions": [session.to_dict() for session in sessions],
            "platforms": sorted({session.platform for session in sessions}),
            "message_types": sorted({session.message_type for session in sessions}),
            "target_umos": list(self.settings.target_groups),
        }

    def _build_snapshot(self) -> dict[str, Any]:
        now = datetime.now(self.settings.timezone)
        states: dict[str, Any] = {}
        for server in self.engine.servers:
            state = self.engine.states.get(server.id) or ServerState()
            next_start = next_window_start(server, now)
            states[server.id] = {
                **state.to_dict(),
                "in_schedule": is_in_schedule(server, now),
                "active_range_ids": [item.id for item in active_ranges(server, now)],
                "next_start": next_start.isoformat() if next_start else None,
            }
        return {
            "servers": [server.to_dict() for server in self.engine.servers],
            "states": states,
            "settings": {
                "target_groups": list(self.settings.target_groups),
                "timezone": self.settings.timezone_name,
                "probe_interval": self.settings.probe_interval,
                "probe_timeout": self.settings.probe_timeout,
                "failure_threshold": self.settings.failure_threshold,
                "notify_on_down": self.settings.notify_on_down,
                "notify_on_recovery": self.settings.notify_on_recovery,
                "down_message": self.settings.down_message,
                "recovery_message": self.settings.recovery_message,
            },
            "meta": {
                "weekdays": [
                    {"value": index, "label": label} for index, label in enumerate(WEEKDAY_LABELS)
                ],
                "frequencies": [
                    {"value": value, "label": label} for value, label in FREQUENCY_LABELS.items()
                ],
                "modes": [
                    {"value": MODE_PING, "label": "Ping"},
                    {"value": MODE_GAMEDIG, "label": "GameDig"},
                ],
                "ping_protocols": [
                    {"value": PING_PROTOCOL_ICMP, "label": "ICMP Ping"},
                    {"value": PING_PROTOCOL_TCP, "label": "TCP 端口探测"},
                ],
                "placeholders": list(PLACEHOLDERS),
                "default_down_message": DEFAULT_DOWN_MESSAGE,
                "default_recovery_message": DEFAULT_RECOVERY_MESSAGE,
                "gamedig_suggestions": list(GAMEDIG_SUGGESTIONS),
                "supported_modes": list(MODES),
            },
            "now": now.isoformat(timespec="seconds"),
        }

    async def api_get_snapshot(self):
        return json_response(self._build_snapshot())

    async def api_save_servers(self):
        """Save servers together with page-managed targets and global templates."""
        try:
            payload = await request.json(default={})
            if not isinstance(payload, dict):
                return error_response("请求内容必须是 JSON 对象", status_code=400)
            servers, errors = validate_servers_payload(payload.get("servers"))
            if errors:
                return error_response("；".join(errors), status_code=400)

            target_values: list[str] | None = None
            if "target_umos" in payload:
                raw_targets = payload.get("target_umos")
                if not isinstance(raw_targets, list):
                    return error_response("target_umos 必须是数组", status_code=400)
                try:
                    target_values = parse_umo_list(raw_targets, "target_groups")
                except ValueError as exc:
                    return error_response(str(exc), status_code=400)

            down_value: str | None = None
            recovery_value: str | None = None
            templates = payload.get("templates")
            if templates is not None:
                if not isinstance(templates, dict):
                    return error_response("templates 必须是对象", status_code=400)
                if "down_message" in templates:
                    raw_down = templates.get("down_message")
                    if not isinstance(raw_down, str):
                        return error_response("down_message 必须是字符串", status_code=400)
                    down_value = raw_down.strip() or DEFAULT_DOWN_MESSAGE
                if "recovery_message" in templates:
                    raw_recovery = templates.get("recovery_message")
                    if not isinstance(raw_recovery, str):
                        return error_response("recovery_message 必须是字符串", status_code=400)
                    recovery_value = raw_recovery.strip() or DEFAULT_RECOVERY_MESSAGE

            config_changes: dict[str, Any] = {}
            if target_values is not None and target_values != self.settings.target_groups:
                config_changes["target_groups"] = target_values
            if down_value is not None and down_value != self.settings.down_message:
                config_changes["down_message"] = down_value
            if recovery_value is not None and recovery_value != self.settings.recovery_message:
                config_changes["recovery_message"] = recovery_value

            try:
                self.server_store.save(servers)
            except Exception as exc:
                logger.exception("schetifer 保存服务器设置失败")
                return error_response(f"保存服务器设置失败：{exc}", status_code=500)

            if config_changes:
                previous = {key: self.config.get(key) for key in config_changes}
                try:
                    for key, value in config_changes.items():
                        self.config[key] = value
                    save_config = getattr(self.config, "save_config", None)
                    if callable(save_config):
                        save_config()
                except Exception as exc:
                    for key, value in previous.items():
                        if value is None:
                            self.config.pop(key, None)
                        else:
                            self.config[key] = value
                    logger.exception("schetifer 保存全局设置失败")
                    return error_response(f"保存全局设置失败：{exc}", status_code=500)
                self._refresh_runtime_settings()

            async with self._state_lock:
                self.engine.set_servers(servers)
                self._save_state()
            return json_response(
                {
                    "saved": True,
                    "servers": [server.to_dict() for server in servers],
                    "snapshot": self._build_snapshot(),
                }
            )
        except Exception as exc:
            logger.exception("schetifer 保存设置时发生错误")
            return error_response(f"保存设置失败：{exc}", status_code=500)

    async def api_get_sessions(self):
        """Return sessions discovered from adapters, the database and caches."""
        try:
            sessions = await self.session_directory.collect(refresh=False)
            return json_response(self._session_payload(sessions))
        except Exception as exc:
            logger.exception("schetifer 获取会话列表失败")
            return error_response(f"获取会话列表失败：{exc}", status_code=500)

    async def api_refresh_sessions(self):
        """Re-discover sessions; optionally ask aiocqhttp for remote lists."""
        try:
            payload = await request.json(default={})
            refresh = True
            if isinstance(payload, dict) and "refresh" in payload:
                refresh = bool(payload.get("refresh"))
            sessions = await self.session_directory.collect(refresh=refresh)
            return json_response(self._session_payload(sessions))
        except Exception as exc:
            logger.exception("schetifer 刷新会话列表失败")
            return error_response(f"刷新会话列表失败：{exc}", status_code=500)

    async def api_probe_server(self):
        try:
            payload = await request.json(default={})
            if not isinstance(payload, dict):
                return error_response("请求内容必须是 JSON 对象", status_code=400)
            try:
                server = Server.from_dict(payload.get("server"))
            except ValidationError as exc:
                return error_response(str(exc), status_code=400)
            timeout = payload.get("timeout", self.settings.probe_timeout)
            try:
                timeout_value = max(1.0, min(120.0, float(timeout)))
            except (TypeError, ValueError):
                timeout_value = float(self.settings.probe_timeout)
            result = await probe(server, timeout_value)
            return json_response(
                {
                    "result": result.to_dict(),
                    "status": format_status(result),
                    "polled_at": datetime.now(self.settings.timezone).isoformat(timespec="seconds"),
                }
            )
        except Exception as exc:
            logger.exception("schetifer 测试探测时发生错误")
            return error_response(f"测试探测失败：{exc}", status_code=500)

    async def api_test_notification(self):
        try:
            payload = await request.json(default={})
            if not isinstance(payload, dict):
                return error_response("请求内容必须是 JSON 对象", status_code=400)
            if not self.settings.target_groups:
                return error_response(
                    "尚未选择通知目标会话，请先在插件页的「广播目标会话」中勾选，或在插件配置中设置。",
                    status_code=400,
                )
            server_id = payload.get("server_id")
            server = next(
                (item for item in self.engine.servers if item.id == server_id),
                None,
            )
            if server is None:
                return error_response("找不到指定的服务器，请先保存设置。", status_code=404)
            kind = str(payload.get("kind", EVENT_DOWN))
            if kind == EVENT_RECOVERY:
                result = MonitorResult(
                    state=STATE_ONLINE,
                    latency_ms=18.0,
                    players=3,
                    max_players=20,
                    map_name="world",
                )
                text = render_recovery_message(
                    server=server,
                    result=result,
                    now=datetime.now(self.settings.timezone),
                    active_range="测试通知",
                    default_template=self.settings.recovery_message,
                )
            else:
                result = MonitorResult(state=STATE_OFFLINE, error="测试通知")
                text = render_down_message(
                    server=server,
                    result=result,
                    now=datetime.now(self.settings.timezone),
                    active_range="测试通知",
                    default_template=self.settings.down_message,
                )
            sent, failed = await self._send_to_groups(text)
            return json_response(
                {
                    "text": text,
                    "sent": sent,
                    "failed": failed,
                    "groups": len(self.settings.target_groups),
                }
            )
        except Exception as exc:
            logger.exception("schetifer 发送测试通知时发生错误")
            return error_response(f"发送测试通知失败：{exc}", status_code=500)
