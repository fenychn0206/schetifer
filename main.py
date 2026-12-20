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
    """Notify configured groups when a server goes down inside a schedule."""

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
                "schetifer 已啟動：%s 個伺服器，通知 %s 個群組",
                len(self.engine.servers),
                len(self.settings.target_groups),
            )
        else:
            logger.warning(
                "schetifer 已啟動，但尚未在插件配置中選擇通知群組；"
                "伺服器仍會被監控，但通知不會送出。"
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
                logger.exception("schetifer 監控迴圈發生錯誤，5 秒後重試")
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
                    logger.exception("schetifer 發送通知時發生錯誤")
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("schetifer 探測伺服器 %s 時發生錯誤", server.label)

    def _save_state(self) -> None:
        try:
            self.state_store.save(self.engine.states)
        except Exception:
            logger.exception("schetifer 儲存執行狀態失敗")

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
            "schetifer 已處理伺服器 %s 的 %s 通知：成功 %s，失敗 %s",
            event.server.label,
            event.kind,
            sent,
            failed,
        )

    async def _send_to_groups(self, text: str) -> tuple[int, int]:
        groups = self.settings.target_groups
        if not groups:
            logger.warning("schetifer 尚未設定通知群組，通知內容：%s", text)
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
                    logger.warning("schetifer 找不到 UMO %s 對應的平台", umo)
            except Exception:
                failed += 1
                logger.exception("schetifer 發送通知到 %s 失敗", umo)
        return sent, failed

    # ------------------------------------------------------------------
    # Plugin page Web API
    # ------------------------------------------------------------------
    def _register_web_apis(self) -> None:
        self.context.register_web_api(
            f"/{PLUGIN_NAME}/servers",
            self.api_get_snapshot,
            ["GET"],
            "取得伺服器、執行狀態與全域設定",
        )
        self.context.register_web_api(
            f"/{PLUGIN_NAME}/servers",
            self.api_save_servers,
            ["POST"],
            "儲存伺服器與計劃範圍",
        )
        self.context.register_web_api(
            f"/{PLUGIN_NAME}/probe",
            self.api_probe_server,
            ["POST"],
            "立即測試一台伺服器的監控設定",
        )
        self.context.register_web_api(
            f"/{PLUGIN_NAME}/test-notification",
            self.api_test_notification,
            ["POST"],
            "發送測試通知到已設定的群組",
        )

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
                    {"value": PING_PROTOCOL_TCP, "label": "TCP 端口探測"},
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
        try:
            payload = await request.json(default={})
            if not isinstance(payload, dict):
                return error_response("請求內容必須是 JSON 物件", status_code=400)
            servers, errors = validate_servers_payload(payload.get("servers"))
            if errors:
                return error_response("；".join(errors), status_code=400)
            try:
                self.server_store.save(servers)
            except Exception as exc:
                logger.exception("schetifer 儲存伺服器設定失敗")
                return error_response(f"儲存伺服器設定失敗：{exc}", status_code=500)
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
            logger.exception("schetifer 儲存伺服器設定時發生錯誤")
            return error_response(f"儲存伺服器設定失敗：{exc}", status_code=500)

    async def api_probe_server(self):
        try:
            payload = await request.json(default={})
            if not isinstance(payload, dict):
                return error_response("請求內容必須是 JSON 物件", status_code=400)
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
            logger.exception("schetifer 測試探測時發生錯誤")
            return error_response(f"測試探測失敗：{exc}", status_code=500)

    async def api_test_notification(self):
        try:
            payload = await request.json(default={})
            if not isinstance(payload, dict):
                return error_response("請求內容必須是 JSON 物件", status_code=400)
            if not self.settings.target_groups:
                return error_response(
                    "尚未在插件配置中選擇通知群組，請先設定後再測試。",
                    status_code=400,
                )
            server_id = payload.get("server_id")
            server = next(
                (item for item in self.engine.servers if item.id == server_id),
                None,
            )
            if server is None:
                return error_response("找不到指定的伺服器，請先儲存設定。", status_code=404)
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
                    active_range="測試通知",
                    default_template=self.settings.recovery_message,
                )
            else:
                result = MonitorResult(state=STATE_OFFLINE, error="測試通知")
                text = render_down_message(
                    server=server,
                    result=result,
                    now=datetime.now(self.settings.timezone),
                    active_range="測試通知",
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
            logger.exception("schetifer 發送測試通知時發生錯誤")
            return error_response(f"發送測試通知失敗：{exc}", status_code=500)
