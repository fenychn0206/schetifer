<p align="right">
  <b>English</b> · <a href="./README.md">简体中文</a> · <a href="./README.zh-TW.md">繁體中文</a>
</p>

<h1 align="center">shetifer</h1>
<p align="center">AstrBot message notification tool for scheduled server restart jobs</p>

## Features

- **Multiple schedule windows** — each window has its own start and end times and selected weekdays, and can span across midnight.
- **Two detection modes** — check connectivity with ICMP or TCP Ping, or query game server status with GameDig.
- **Both start and recovery covered** — inside a scheduled window, a notice is sent both when a restart starts and when the service recovers.
- **Quick target selection** — choose broadcast targets from AstrBot's platform caches and database, and refresh the session list from aiocqhttp.
- **Notification language** — set it globally or per server; placeholder content can be displayed in the selected language.
- **Your notices, your way** — customize notification templates with a rich set of placeholders.

## Install

You can install through the AstrBot WebUI or manually from the command line. Make sure the following requirements are met before installing.

| Component | Requirement | Notes |
| --- | --- | --- |
| AstrBot | >= 4.30.0 | Runtime |
| Python | >= 3.12 | Runtime |
| gamedig | >= 0.10.0 | Queries game servers in GameDig mode |
| icmplib | >= 3.0.4 | Performs ICMP Ping; may need host privileges—use TCP Ping or GameDig when it is unavailable |

The Python dependencies are declared in `requirements.txt` and installed by AstrBot.

### AstrBot WebUI

Open **Plugins → Installed**, click **Install plugin (+)**, choose **Install from link**, and paste:

```text
https://github.com/fenychn0206/schetifer
```

AstrBot reads `metadata.yaml` and installs the Python dependencies declared in `requirements.txt`.

### Manual

```sh
cd AstrBot/data/plugins
git clone https://github.com/fenychn0206/schetifer astrbot_plugin_schetifer
```

Then reload the plugin in the AstrBot WebUI.

## Usage

After installation, the AstrBot sidebar shows the **Server restart notification settings** tab. Open it to configure everything in one place.

### Notification targets

Choose the group and private-chat sessions that should receive notices in the **Broadcast target sessions** card on the plugin page. The card supports search, platform / session-type / selection filters, **Select all filtered**, **Clear selection**, and **Refresh sessions**.

Sessions are discovered from platform adapter caches, AstrBot's database (read-only), and, when you refresh, the aiocqhttp group and friend lists.

### Servers and schedule windows

Add a server on the plugin page. Each server has:

| Setting | Description |
| --- | --- |
| Name | Display name used in notifications. |
| Enabled | Whether this server is monitored. |
| Monitor mode | `Ping` or `GameDig`. |
| Host | Hostname or IP address. |
| Port | Required for GameDig and TCP Ping; unused by ICMP Ping. |
| Game type | GameDig game id, for example `minecraft`, `teamfortress2`, `csgo`, or `rust`. |
| Ping method | `ICMP` or `TCP` when the monitor mode is `Ping`. |
| Schedule ranges | One or more scheduled restart windows. |
| Message templates | Optional; leave empty to use the global templates. |
| Notification language | Display language for placeholder content; choose “Use global setting” to follow the global setting. |

Each schedule range has:

- **Start / end**: `HH:MM` in the configured timezone. The start is inclusive and the end is exclusive.
- **Frequency**: `daily`, `weekdays` (Monday–Friday), `weekends`, or `weekly` with selected weekdays.

> [!TIP]
> If the end time is earlier than the start time, the window crosses midnight; `end == start` means 24 hours. An overnight window belongs to the weekday on which it starts. If the range is not enabled, monitoring and notifications do not occur during that window.

### Global settings

These settings are edited in the **Global settings** section of the plugin page and stored, together with the other global settings, in `settings.json` in AstrBot's plugin data directory.

| Setting | Default | Description |
| --- | --- | --- |
| Broadcast target sessions | N/A | Sessions that receive notices; select them on the plugin page in “Broadcast target sessions”. |
| Timezone | `Asia/Shanghai` | IANA timezone used to evaluate schedules and broadcast times, for example `Asia/Shanghai`, `Asia/Hong_Kong`, or `Asia/Taipei`. Leave empty to use the host timezone. |
| Notification language | 简体中文 | Display language for placeholder content in notification templates (status, mode, schedule range, errors, etc.); the template text itself is not translated. |
| Probe interval (seconds) | `10` | Interval between two probes while a schedule window is active. |
| Probe timeout (seconds) | `5` | Maximum time to wait for a single probe. |
| Consecutive failures before marking offline | `1` | Consecutive failed probes required before a server is treated as offline. |
| Send "restart started" notifications | On | Whether to send the “restart started” notice. When off, outages are not recorded or tracked, so no recovery notice is sent either. |
| Send "server recovered" notifications | On | Whether to send a recovery notice after a restart notice, when the server comes back online. |
| "Restart started" message template | See the control panel | Global template for the “restart started” notice. |
| "Server recovered" message template | See the control panel | Global template for the recovery notice. |

### Notification logic

1. Only while at least one enabled range is active does the plugin probe enabled servers according to the settings.
2. A failed probe increments the server's consecutive failure count; a successful probe resets it. Probe errors do not affect the count.
3. When the count reaches the value set in **Consecutive failures before marking offline** inside an active window and the server is not already marked offline, the server is considered offline (that is, the restart job has started). If **Send "restart started" notifications** is enabled, one “restart started” notice is sent to every selected target session.
4. After a restart notice is sent, the server keeps being probed even when its windows end. The next successful probe sends a recovery notice (if **Send "server recovered" notifications** is enabled), clears the outage state, and returns to schedule-only probing.
5. A server that has not been announced is not probed outside its windows. If it is already down when a window begins, the first failed probes of that window count toward the threshold.
6. Probe errors caused by non-server factors — such as an unknown GameDig game id, a missing dependency, insufficient ICMP permissions, and similar configuration or environment problems — never send a notice and do not change the outage state.

### Notification templates

Templates can be edited in the **Global notification templates** card on the plugin page. Each server can also define its own overrides in its section. An empty server override falls back to the global template, and an empty global template falls back to the built-in default.

The built-in default template text remains in Simplified Chinese; the content produced by placeholders such as `{status}`, `{mode}`, `{range}`, and `{error}` follows the notification language setting (global or per-server). Customize the template text if you want notices in another language.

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

- **Test probe**: probes the server using the values currently in the form, without changing monitoring state.
- **Test restart notice**/**Test recovery notice**: send a rendered notice to the selected target sessions. Save the server first, and select at least one target session.

## Data and state

Data is stored in AstrBot's plugin data directory, not inside the plugin source directory:

- `data/plugin_data/astrbot_plugin_schetifer/servers.json` — servers and schedule ranges.
- `data/plugin_data/astrbot_plugin_schetifer/state.json` — latest probe data.
- `data/plugin_data/astrbot_plugin_schetifer/settings.json` — global settings.

The state file is what keeps a plugin reload from sending duplicate notices. Deleting `state.json` resets failure counts and outage tracking. If a data file cannot be parsed, it is moved aside as `.corrupt-<timestamp>` and the plugin starts with empty data for that file.

## Development

The plugin's core logic lives in `astrbot_plugin_schetifer/` and does not need to import AstrBot, so the tests run without an AstrBot instance. The front end has no build step.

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

> Made with ❤️ by **Frederick Chen** ([@fenychn0206](https://github.com/fenychn0206)) | [Blog](https://www.ooowl.net) · [Portfolio](https://im.ooowl.net) · [Twitter](https://x.com/fenychn0206) · [Sponsor(Afdian)](https://afdian.com/a/fenychn0206)
> <br>Licensed under [MIT LICENSE](LICENSE).
