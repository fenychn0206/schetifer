<p align="right">
  <b>English</b> · <a href="./README.md">简体中文</a> · <a href="./README.zh-TW.md">繁體中文</a>
</p>

<h1 align="center">shetifer</h1>
<p align="center"><sup>scheduled server-restart notifications for AstrBot</sup></p>
<p align="center">An AstrBot plugin that monitors your servers during planned restart windows,<br />and tells selected groups or chats when one goes down — and when it comes back.</p>

- With **scheduled windows**, a server is only probed while at least one enabled window is active, so there is no traffic outside your restart plans.
- With **multiple windows per server**, each window pairs a daily start and end time with a daily, weekday, weekend, or selected-weekday recurrence; overnight and 24-hour windows are supported.
- With **Ping or GameDig**, check reachability with ICMP or TCP, or query a game server for players, map, and latency.
- With a **failure threshold**, a single dropped packet is not a restart; a server is treated as offline only after consecutive failed probes.
- With **one notice per outage**, the “restart started” message is sent once, however long the server stays down.
- With **recovery tracking**, probing continues after the window ends once a downtime has been announced, until the server answers again.
- **Reload-safe state** remembers failures and announced outages, so reloading the plugin does not send duplicate notices.
- **Target discovery** pulls selectable sessions from AstrBot's platform caches and database, and can refresh them from aiocqhttp.
- **Editable messages** allow global templates and per-server overrides, with the available placeholders listed in the plugin page.
- **Three UI languages** — Simplified Chinese, Traditional Chinese, and English — following AstrBot's locale by default.

> [!NOTE]
> shetifer is a notification tool, not a process manager. It never starts, stops, or restarts a server; it reports the state your restart job is expected to produce. Notices are sent only to the sessions you selected, and newly discovered sessions are never selected automatically.

## Install

**AstrBot WebUI**

Open **Plugins → Installed**, click **Install plugin (+)**, choose **Install from link**, and paste:

```text
https://github.com/mtrlps-community/schetifer
```

AstrBot reads `metadata.yaml` and installs the Python dependencies declared in `requirements.txt`.

**Manual**

Requires AstrBot 4.30.0 or later and Python 3.12 or later.

```sh
cd AstrBot/data/plugins
git clone https://github.com/mtrlps-community/schetifer astrbot_plugin_schetifer
```

Then reload the plugin in the AstrBot WebUI.

**Dependencies**

- `gamedig>=0.10.0` — queries game servers in GameDig mode.
- `icmplib>=3.0.4` — performs ICMP Ping. Depending on host permissions, ICMP Ping may need extra privileges; use TCP Ping or GameDig when it is unavailable.

Both are declared in `requirements.txt` and installed by AstrBot.

## Usage

There are two configuration surfaces: the **AstrBot plugin config** for global switches, and the **plugin page** (titled **Servers & restart schedules**) for servers, schedule windows, target sessions, and templates.

### Notification targets

Choose the group and private-chat sessions that should receive notices, either:

- in the plugin config, with the **Notification target sessions** UMO selector; or
- on the plugin page, in the **Broadcast target sessions** card, which supports search, platform / session-type / selection filters, **Select all filtered**, **Clear selection**, and **Refresh sessions**.

Sessions are discovered from platform adapter caches, AstrBot's database (read-only), and, when you refresh, the aiocqhttp group and friend lists. The `webchat` and `unknown` platforms are never offered. Newly discovered sessions are not selected automatically; saved UMOs that cannot currently be discovered are shown as **Saved, not discovered** so they can be unchecked. Targets are stored as full UMOs, and the plugin page and the plugin config write the same fields. If you later change AstrBot's session isolation (`unique_session`), select the targets again.

### Servers and schedule windows

Add a server on the plugin page. Each server has:

| Field | Description |
| --- | --- |
| Name | Display name used in notifications. |
| Enabled | Whether this server is monitored. |
| Monitor mode | `Ping` or `GameDig`. |
| Host | Hostname or IP address. |
| Port | Required for GameDig and TCP Ping; unused by ICMP Ping. |
| Game type | GameDig game id, for example `minecraft`, `teamfortress2`, `csgo`, or `rust`. |
| Ping method | `ICMP` or `TCP` when the monitor mode is `Ping`. |
| Schedule ranges | One or more restart windows. |
| Message templates | Optional per-server overrides; leave empty to use the global templates. |

Each schedule range has:

- **Start / end** — `HH:MM` in the configured timezone. The start is inclusive and the end is exclusive.
- **Frequency** — `daily`, `weekdays` (Monday–Friday), `weekends`, or `weekly` with selected weekdays.
- **Enabled** — disabled ranges are ignored.

If the end time is earlier than the start time, the window crosses midnight; `end == start` means 24 hours. An overnight window belongs to the weekday on which it starts. A server with no enabled range never triggers a notification.

### Global settings

| Setting | Default | Description |
| --- | --- | --- |
| `target_groups` | `[]` | Session UMOs that receive notices; set with the UMO selector in the plugin config or in “Broadcast target sessions” on the plugin page. |
| `timezone` | `Asia/Shanghai` | IANA timezone used to evaluate schedules and render message times, for example `Asia/Shanghai`, `Asia/Hong_Kong`, or `Asia/Taipei`. Leave empty to use the host timezone. |
| `probe_interval` | `10` | Seconds between probes while a schedule window is active. |
| `probe_timeout` | `5` | Timeout in seconds for a single probe. |
| `failure_threshold` | `1` | Consecutive failed probes required before a server is treated as offline. |
| `notify_on_down` | `true` | Send the “restart started” notice. When off, outages are not recorded or tracked, so no recovery notice is sent either. |
| `notify_on_recovery` | `true` | Send the recovery notice after a restart notice, when the server comes back. |
| `down_message` | built-in template | Global template for the “restart started” notice. |
| `recovery_message` | built-in template | Global template for the recovery notice. |

### Notification timing

1. Only while at least one enabled range is active does the plugin probe each enabled server, every `probe_interval` seconds.
2. A failed probe increments the server's consecutive failure count; a successful probe resets it. Probe errors do not affect the count.
3. When the count reaches `failure_threshold` inside an active window and the server is not already marked offline, the server is considered offline. If `notify_on_down` is enabled, one “restart started” notice is sent to every selected target session. Each outage is announced once.
4. After a restart notice is sent, the server keeps being probed even when its windows end. The next successful probe sends a recovery notice (if `notify_on_recovery` is enabled), clears the outage state, and returns to schedule-only probing.
5. A server that has not been announced is not probed outside its windows. If it is already down when a window begins, the first failed probes of that window count toward the threshold.
6. Probe errors — an unknown GameDig game id, a missing dependency, insufficient ICMP permissions, and similar configuration or environment problems — never send a notice and do not change the outage state.

### Notification templates

Templates can be edited in the **Global notification templates** card on the plugin page or in the plugin config. Each server can also define its own overrides. An empty server override falls back to the global template, and an empty global template falls back to the built-in default.

The built-in default templates and the text produced by placeholders such as `{status}`, `{mode}`, `{range}`, and `{error}` are in Simplified Chinese; customize the templates if you want notices in another language.

| Placeholder | Value |
| --- | --- |
| `{server}` | Server name, or the host if the server is unnamed. |
| `{time}` | Time in the configured timezone (`YYYY-MM-DD HH:MM:SS`). |
| `{date}` | Date (`YYYY-MM-DD`). |
| `{clock}` | Time of day (`HH:MM:SS`). |
| `{range}` | Description of the active schedule window(s). |
| `{mode}` | Monitoring mode, including the game id for GameDig. |
| `{host}` | Hostname or IP address. |
| `{port}` | Port, or empty if none is set. |
| `{status}` | Status line: the offline or error reason, or online details such as players, map, and latency. |
| `{players}`, `{max_players}` | Player counts, when reported by the probe. |
| `{map}` | Map name, when reported by the probe. |
| `{latency}` | Probe latency, when available. |
| `{error}` | Probe error text, when present. |

Unknown placeholders render as empty text. If a template cannot be formatted, the built-in default template for that event is used.

### Testing

- **Test probe** probes the server using the values currently in the form, without changing monitoring state.
- **Test restart notice** and **Test recovery notice** send a rendered notice to the selected target sessions. Save the server first, and select at least one target session.

## Plugin page

The plugin page (shown as **Servers & restart schedules** in the English UI) is used for day-to-day management:

- **Broadcast target sessions** — search, filter, select, and refresh target sessions.
- **Global notification templates** — edit the global restart and recovery templates.
- **Servers** — add, edit, delete, enable, or disable servers; edit schedule ranges; run a test probe; and send test notices.
- **Template placeholders** — reference list of supported placeholders.
- **Global settings** — read-only summary of the timezone, probe, threshold, and notification settings from the plugin config.

Changes are written only after you click **Save changes**. The page has its own language selector (简体中文 / 繁體中文 / English). It follows the AstrBot WebUI language until you pick one manually.

## Data and state

Data is stored in AstrBot's plugin data directory, not inside the plugin source directory:

- `data/plugin_data/astrbot_plugin_schetifer/servers.json` — servers and schedule ranges.
- `data/plugin_data/astrbot_plugin_schetifer/state.json` — consecutive failures, announced outages, and the last probe result.

The state file is what keeps a plugin reload from sending duplicate notices. Deleting `state.json` resets failure counts and outage tracking. If a data file cannot be parsed, it is moved aside as `.corrupt-<timestamp>` and the plugin starts with empty data for that file.

## Development

The core logic lives in `astrbot_plugin_schetifer/` and does not import AstrBot, so the tests run without an AstrBot instance. The front end has no build step.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install ruff pytest pytest-asyncio
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
node --check views/servers/app.js
```

See [AGENTS.md](AGENTS.md) for development conventions.

## Credits

- GameDig mode uses the `gamedig` Python package; ICMP Ping uses `icmplib`.
- Built as a plugin for [AstrBot](https://github.com/AstrBotDevs/AstrBot).

> Made with ❤️ by [**Let's Play Community Team**](https://github.com/mtrlps-community) | [Website](https://www.lpsguide.cn/) · [Status](https://status.lpsguide.cn/)
> <br>Licensed under [MIT LICENSE](LICENSE).
