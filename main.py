"""AstrBot entry point for the schetifer scheduled restart notifier."""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import MessageChain
from astrbot.api.star import Context, Star
from astrbot.api.util import get_astrbot_data_path, get_astrbot_plugin_data_path
from astrbot.api.web import error_response, json_response, request

from .astrbot_plugin_schetifer import activity_log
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
from .astrbot_plugin_schetifer.notification_i18n import (
    get_text,
    parse_notification_language,
    resolve_notification_language,
)
from .astrbot_plugin_schetifer.schedule import (
    active_ranges,
    is_in_schedule,
    next_window_start,
)
from .astrbot_plugin_schetifer.session_directory import SessionDirectory, parse_umo_list
from .astrbot_plugin_schetifer.settings import Settings, is_valid_timezone
from .astrbot_plugin_schetifer.store import (
    ServerState,
    ServerStore,
    SettingsStore,
    StateStore,
)

PLUGIN_NAME = "astrbot_plugin_schetifer"
TICK_SECONDS = 1.0
SETTINGS_KEYS = (
    "target_groups",
    "timezone",
    "probe_interval",
    "probe_timeout",
    "failure_threshold",
    "notify_on_down",
    "notify_on_recovery",
    "down_message",
    "recovery_message",
    "notification_language",
)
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
        self.settings_store = SettingsStore(data_dir / "settings.json")
        self.activity_log = activity_log.ActivityLog(data_dir / "logs.json")

        self.settings = self._load_settings()
        servers = self.server_store.load()
        states = self.state_store.load()
        self.engine = MonitorEngine(self.settings, servers, states)
        self.session_directory = SessionDirectory(self.context)

        self._state_lock = asyncio.Lock()
        self._loop_task: asyncio.Task[None] | None = None
        self._probe_tasks: dict[str, asyncio.Task[None]] = {}
        self._tick_seconds = TICK_SECONDS
        self._register_web_apis()

    def _load_settings(self) -> Settings:
        stored = self.settings_store.load()
        if stored is not None:
            return Settings.from_config(stored)
        migrated = Settings.from_config(self._legacy_settings())
        try:
            self.settings_store.save(migrated.to_dict())
        except Exception:
            logger.exception("schetifer 迁移全局设置失败，本次将使用内存中的设置")
        return migrated

    @staticmethod
    def _legacy_config_paths() -> list[Path]:
        config_dir = Path(get_astrbot_data_path()) / "config"
        names = [PLUGIN_NAME]
        folder_name = Path(__file__).resolve().parent.name
        if folder_name not in names:
            names.append(folder_name)
        return [config_dir / f"{name}_config.json" for name in names]

    def _legacy_settings(self) -> dict[str, Any]:
        """Read old AstrBot plugin config values when settings.json is absent."""
        data: dict[str, Any] = {}
        for path in self._legacy_config_paths():
            try:
                if not path.is_file():
                    continue
                raw = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                logger.exception("schetifer 读取旧版插件配置失败：%s", path)
                continue
            if isinstance(raw, dict):
                data = {key: raw[key] for key in SETTINGS_KEYS if key in raw}
                break

        config = self.config
        try:
            for key in SETTINGS_KEYS:
                if key in config:
                    data[key] = config.get(key)
        except Exception:
            logger.exception("schetifer 读取旧版插件配置对象失败")
        return data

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
                self._record_log(
                    activity_log.LOG_LEVEL_INFO,
                    activity_log.LOG_EVENT_PLUGIN_STARTED,
                    params={
                        "servers": len(self.engine.servers),
                        "targets": len(self.settings.target_groups),
                    },
                )
            else:
                logger.warning(
                    "schetifer 已启动，但尚未选择通知目标会话；服务器仍会被监控，但通知不会发送。"
                )
                self._record_log(
                    activity_log.LOG_LEVEL_WARNING,
                    activity_log.LOG_EVENT_PLUGIN_STARTED_WITHOUT_TARGETS,
                    params={"servers": len(self.engine.servers)},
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
        self._record_log(
            activity_log.LOG_LEVEL_INFO,
            activity_log.LOG_EVENT_PLUGIN_STOPPED,
        )

    def _record_log(
        self,
        level: str,
        event: str,
        *,
        server: Server | None = None,
        target_umo: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> None:
        """Write an activity log entry without letting logging break monitoring."""
        try:
            self.activity_log.record(
                level,
                event,
                server_id=server.id if server is not None else None,
                server_name=server.label if server is not None else None,
                target_umo=target_umo,
                params=params,
            )
        except Exception:
            logger.exception("schetifer 写入活动日志失败")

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
            except Exception as exc:
                logger.exception("schetifer 监控循环发生错误，5 秒后重试")
                self._record_log(
                    activity_log.LOG_LEVEL_ERROR,
                    activity_log.LOG_EVENT_MONITOR_LOOP_ERROR,
                    params={"error": str(exc)},
                )
                await asyncio.sleep(5)

    async def _run_probe(self, server: Server) -> None:
        try:
            result = await probe(server, float(self.settings.probe_timeout))
            transition: tuple[Server, str] | None = None
            async with self._state_lock:
                current = next(
                    (item for item in self.engine.servers if item.id == server.id),
                    None,
                )
                if current is None or not current.enabled:
                    return
                state = self.engine.state_for(current)
                previous = state.last_result
                now = datetime.now(self.settings.timezone)
                events = self.engine.process_result(current, result, now)
                self.engine.mark_probed(current.id, time.monotonic())
                self._save_state()
                if previous != result.state:
                    transition = (current, result.state)
            if transition is not None:
                current, current_state = transition
                self._log_probe_transition(current, result, current_state)
            for event in events:
                try:
                    await self._dispatch(event)
                except Exception as exc:
                    logger.exception("schetifer 发送通知时发生错误")
                    self._record_log(
                        activity_log.LOG_LEVEL_ERROR,
                        activity_log.LOG_EVENT_NOTIFICATION_DISPATCH_FAILED,
                        server=event.server,
                        params={"error": str(exc)},
                    )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("schetifer 探测服务器 %s 时发生错误", server.label)
            self._record_log(
                activity_log.LOG_LEVEL_ERROR,
                activity_log.LOG_EVENT_PROBE_EXCEPTION,
                server=server,
                params={"error": str(exc)},
            )

    def _log_probe_transition(
        self,
        server: Server,
        result: MonitorResult,
        state: str,
    ) -> None:
        """Record a probe state change, but not every repeated probe result."""
        if state == STATE_ONLINE:
            self._record_log(
                activity_log.LOG_LEVEL_INFO,
                activity_log.LOG_EVENT_SERVER_ONLINE,
                server=server,
            )
        elif state == STATE_OFFLINE:
            self._record_log(
                activity_log.LOG_LEVEL_WARNING,
                activity_log.LOG_EVENT_SERVER_OFFLINE,
                server=server,
                params={
                    "error": result.error or "",
                    "error_code": result.error_code or "",
                },
            )
        else:
            self._record_log(
                activity_log.LOG_LEVEL_ERROR,
                activity_log.LOG_EVENT_SERVER_ERROR,
                server=server,
                params={
                    "error": result.error or "",
                    "error_code": result.error_code or "",
                },
            )

    def _save_state(self) -> None:
        try:
            self.state_store.save(self.engine.states)
        except Exception as exc:
            logger.exception("schetifer 保存运行状态失败")
            self._record_log(
                activity_log.LOG_LEVEL_ERROR,
                activity_log.LOG_EVENT_STATE_SAVE_ERROR,
                params={"error": str(exc)},
            )

    async def _dispatch(self, event: NotificationEvent) -> None:
        language = resolve_notification_language(
            self.settings.notification_language,
            event.server.notification_language,
        )
        if event.kind == EVENT_DOWN:
            text = render_down_message(
                server=event.server,
                result=event.result,
                now=event.occurred_at,
                active_range=event.active_range,
                default_template=self.settings.down_message,
                language=language,
            )
        elif event.kind == EVENT_RECOVERY:
            text = render_recovery_message(
                server=event.server,
                result=event.result,
                now=event.occurred_at,
                active_range=event.active_range,
                default_template=self.settings.recovery_message,
                language=language,
            )
        else:  # pragma: no cover - only known event kinds are produced
            return
        sent, failed = await self._send_to_groups(
            text,
            server=event.server,
            kind=event.kind,
        )
        logger.info(
            "schetifer 已处理服务器 %s 的 %s 通知：成功 %s，失败 %s",
            event.server.label,
            event.kind,
            sent,
            failed,
        )

    async def _send_to_groups(
        self,
        text: str,
        *,
        server: Server | None = None,
        kind: str = EVENT_DOWN,
    ) -> tuple[int, int]:
        groups = self.settings.target_groups
        if not groups:
            logger.warning("schetifer 尚未设置通知目标会话，通知内容：%s", text)
            if server is not None:
                self._record_log(
                    activity_log.LOG_LEVEL_WARNING,
                    activity_log.LOG_EVENT_NOTIFICATION_NO_TARGETS,
                    server=server,
                    params={"kind": kind},
                )
            return 0, 0
        sent = 0
        failed = 0
        for umo in groups:
            try:
                chain = MessageChain().message(text)
                matched = await self.context.send_message(umo, chain)
                if matched:
                    sent += 1
                    if server is not None:
                        self._record_log(
                            activity_log.LOG_LEVEL_INFO,
                            activity_log.LOG_EVENT_NOTIFICATION_SENT,
                            server=server,
                            target_umo=umo,
                            params={"kind": kind},
                        )
                else:
                    failed += 1
                    logger.warning("schetifer 找不到 UMO %s 对应的平台", umo)
                    if server is not None:
                        self._record_log(
                            activity_log.LOG_LEVEL_WARNING,
                            activity_log.LOG_EVENT_NOTIFICATION_TARGET_MISSING,
                            server=server,
                            target_umo=umo,
                            params={"kind": kind},
                        )
            except Exception as exc:
                failed += 1
                logger.exception("schetifer 发送通知到 %s 失败", umo)
                if server is not None:
                    self._record_log(
                        activity_log.LOG_LEVEL_ERROR,
                        activity_log.LOG_EVENT_NOTIFICATION_FAILED,
                        server=server,
                        target_umo=umo,
                        params={"kind": kind, "error": str(exc)},
                    )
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
            f"/{PLUGIN_NAME}/logs",
            self.api_get_logs,
            ["GET"],
            "获取插件活动日志",
        )
        self.context.register_web_api(
            f"/{PLUGIN_NAME}/servers",
            self.api_save_servers,
            ["POST"],
            "保存服务器、计划范围与全局设置",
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
                "notification_language": self.settings.notification_language,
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

    def _build_logs_payload(self) -> dict[str, Any]:
        entries = self.activity_log.entries()
        return {
            "entries": [entry.to_dict() for entry in reversed(entries)],
            "total": len(entries),
            "max_entries": self.activity_log.max_entries,
        }

    async def api_get_logs(self):
        return json_response(self._build_logs_payload())

    async def api_save_servers(self):
        """Save servers together with the plugin page's global settings."""
        try:
            payload = await request.json(default={})
            if not isinstance(payload, dict):
                return error_response("请求内容必须是 JSON 对象", status_code=400)
            servers, errors = validate_servers_payload(payload.get("servers"))
            if errors:
                return error_response("；".join(errors), status_code=400)

            new_settings: Settings | None = None
            raw_settings = payload.get("settings")
            if raw_settings is not None:
                if not isinstance(raw_settings, dict):
                    return error_response("settings 必须是对象", status_code=400)
                candidate = self.settings.to_dict()
                if "target_groups" in raw_settings:
                    raw_targets = raw_settings.get("target_groups")
                    if not isinstance(raw_targets, list):
                        return error_response("target_groups 必须是数组", status_code=400)
                    try:
                        candidate["target_groups"] = parse_umo_list(raw_targets, "target_groups")
                    except ValueError as exc:
                        return error_response(str(exc), status_code=400)
                for key in SETTINGS_KEYS:
                    if key != "target_groups" and key in raw_settings:
                        candidate[key] = raw_settings[key]
                if "notification_language" in raw_settings:
                    parsed_language = parse_notification_language(
                        raw_settings.get("notification_language")
                    )
                    if parsed_language is None:
                        return error_response(
                            "notification_language 必须是 zh-CN、zh-TW 或 en-US",
                            status_code=400,
                        )
                    candidate["notification_language"] = parsed_language
                raw_timezone = candidate.get("timezone")
                if (
                    isinstance(raw_timezone, str)
                    and raw_timezone.strip()
                    and not is_valid_timezone(raw_timezone.strip())
                ):
                    return error_response(
                        f"无效的时区设置：{raw_timezone.strip()}", status_code=400
                    )
                new_settings = Settings.from_config(candidate)

            try:
                self.server_store.save(servers)
            except Exception as exc:
                logger.exception("schetifer 保存服务器设置失败")
                return error_response(f"保存服务器设置失败：{exc}", status_code=500)

            if new_settings is not None:
                try:
                    self.settings_store.save(new_settings.to_dict())
                except Exception as exc:
                    logger.exception("schetifer 保存全局设置失败")
                    return error_response(f"保存全局设置失败：{exc}", status_code=500)
                self.settings = new_settings
                self.engine.settings = self.settings

            async with self._state_lock:
                self.engine.set_servers(servers)
                self._save_state()
            self._record_log(
                activity_log.LOG_LEVEL_INFO,
                activity_log.LOG_EVENT_CONFIG_SAVED,
                params={
                    "servers": len(servers),
                    "targets": len(self.settings.target_groups),
                },
            )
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
                    "尚未选择通知目标会话，请先在插件页的「广播目标会话」中勾选。",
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
            language = resolve_notification_language(
                self.settings.notification_language,
                server.notification_language,
            )
            test_range = get_text(
                language,
                "views.servers.tests.testNotificationRange",
                "测试通知",
            )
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
                    active_range=test_range,
                    default_template=self.settings.recovery_message,
                    language=language,
                )
            else:
                result = MonitorResult(state=STATE_OFFLINE, error=test_range)
                text = render_down_message(
                    server=server,
                    result=result,
                    now=datetime.now(self.settings.timezone),
                    active_range=test_range,
                    default_template=self.settings.down_message,
                    language=language,
                )
            sent, failed = await self._send_to_groups(
                text,
                server=server,
                kind="test",
            )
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
