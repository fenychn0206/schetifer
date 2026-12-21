"""State machine that turns probe results into notification events."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .models import Server
from .monitor import STATE_ERROR, STATE_OFFLINE, STATE_ONLINE, MonitorResult
from .notification_i18n import resolve_notification_language
from .schedule import describe_active_ranges, is_in_schedule
from .settings import Settings
from .store import ServerState

EVENT_DOWN = "down"
EVENT_RECOVERY = "recovery"


@dataclass(slots=True)
class NotificationEvent:
    """A notification that should be sent to the configured target sessions."""

    kind: str
    server: Server
    result: MonitorResult
    occurred_at: datetime
    active_range: str = ""


class MonitorEngine:
    """Pure scheduling and notification state logic (no I/O)."""

    def __init__(
        self,
        settings: Settings,
        servers: list[Server] | None = None,
        states: dict[str, ServerState] | None = None,
    ) -> None:
        self.settings = settings
        self.servers: list[Server] = list(servers or [])
        self.states: dict[str, ServerState] = states if states is not None else {}
        self._last_probe: dict[str, float] = {}

    def set_servers(self, servers: list[Server]) -> None:
        """Replace the server list and drop state for removed servers."""
        self.servers = list(servers)
        valid_ids = {server.id for server in self.servers}
        for key in list(self.states):
            if key not in valid_ids:
                del self.states[key]
        for key in list(self._last_probe):
            if key not in valid_ids:
                del self._last_probe[key]

    def state_for(self, server: Server) -> ServerState:
        state = self.states.get(server.id)
        if state is None:
            state = ServerState()
            self.states[server.id] = state
        return state

    def is_probe_due(
        self,
        server: Server,
        now: datetime,
        monotonic: float,
        *,
        force: bool = False,
    ) -> bool:
        """Return whether ``server`` should be probed at this tick."""
        if not server.enabled:
            return False
        state = self.states.get(server.id)
        in_schedule = is_in_schedule(server, now)
        if not in_schedule and not (state and state.outage):
            return False
        last = self._last_probe.get(server.id)
        if force or last is None:
            return True
        return monotonic - last >= self.settings.probe_interval

    def mark_probed(self, server_id: str, monotonic: float) -> None:
        self._last_probe[server_id] = monotonic

    def process_result(
        self,
        server: Server,
        result: MonitorResult,
        now: datetime,
    ) -> list[NotificationEvent]:
        """Update state from a probe result and return notifications to send."""
        state = self.state_for(server)
        state.last_probe_at = now.isoformat(timespec="seconds")
        state.last_result = result.state
        state.last_error = result.error
        state.last_error_code = result.error_code
        events: list[NotificationEvent] = []

        if result.state == STATE_ERROR:
            # A broken probe configuration / missing permission says nothing
            # about the server, so leave the outage state untouched.
            return events

        language = resolve_notification_language(
            self.settings.notification_language, server.notification_language
        )
        active_range = describe_active_ranges(server, now, language)

        if result.state == STATE_ONLINE:
            state.failures = 0
            if state.outage:
                if self.settings.notify_on_recovery:
                    state.recovery_notified_at = now.isoformat(timespec="seconds")
                    events.append(
                        NotificationEvent(
                            kind=EVENT_RECOVERY,
                            server=server,
                            result=result,
                            occurred_at=now,
                            active_range=active_range,
                        )
                    )
                state.reset_outage()
            return events

        if result.state != STATE_OFFLINE:
            return events

        # Never accumulate failures outside a scheduled window unless we are
        # already tracking an announced outage.
        if not active_range and not state.outage:
            return events

        state.failures += 1
        if state.outage:
            return events
        if state.failures < self.settings.failure_threshold:
            return events
        if not self.settings.notify_on_down:
            return events
        if not active_range:
            return events

        state.outage = True
        state.outage_started_at = now.isoformat(timespec="seconds")
        events.append(
            NotificationEvent(
                kind=EVENT_DOWN,
                server=server,
                result=result,
                occurred_at=now,
                active_range=active_range,
            )
        )
        return events
