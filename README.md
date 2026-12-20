<p align="right">
  <a href="./README.en.md">English</a> · <b>简体中文</b> · <a href="./README.zh-TW.md">繁體中文</a>
</p>

<h1 align="center">shetifer</h1>
<p align="center"><sup>为 AstrBot 提供服务器定时重启通知</sup></p>
<p align="center">一个 AstrBot 插件：只在计划好的重启时段内监控服务器，<br />在服务器离线时通知选定的群组或会话，并在恢复上线时再次通知。</p>

- 借助**计划时段**，只有在至少一个启用的时段生效时才会探测服务器，计划之外没有多余流量。
- 每台服务器支持**多个时段**：每个时段将一个每日起止时间与每天、工作日、周末或指定星期的重复规则组合在一起，并支持跨午夜和 24 小时时段。
- 支持 **Ping 与 GameDig**：可用 ICMP 或 TCP 检查可达性，或用 GameDig 查询游戏服务器的玩家数、地图与延迟。
- 设置**连续失败门槛**后，单次掉包不会被当作服务器重启；只有连续探测失败达到门槛才判定离线。
- **每次离线只通知一次**：无论服务器离线多久，「开始重启」消息都不会重复发送。
- 发出重启通知后会**继续追踪恢复**：即使计划时段已经结束，也会继续探测，直到服务器重新响应。
- **状态可跨重载保存**：失败计数与已通知的离线状态会持久化，重载插件不会发送重复通知。
- **发现目标会话**：可从 AstrBot 的平台缓存与数据库中选择广播目标，并可向 aiocqhttp 刷新会话列表。
- **通知模板可编辑**：支持全局模板与单台服务器覆盖，插件页会列出可用占位符。
- 插件页提供**简体中文、繁體中文与 English** 界面，默认跟随 AstrBot 的界面语言。

> [!NOTE]
> shetifer 是通知工具，不是进程管理工具。它不会启动、停止或重启任何服务器，只负责报告「你的重启作业应该处于什么状态」。通知只会发送到已选择的会话，新发现的会话不会被自动选中。

## 安装

**AstrBot WebUI**

打开 **插件 → 已安装**，点击 **安装插件（+）**，选择 **从链接安装**，填入：

```text
https://github.com/mtrlps-community/schetifer
```

AstrBot 会读取 `metadata.yaml`，并按 `requirements.txt` 安装所需的 Python 依赖。

**手动安装**

需要 AstrBot 4.30.0 或更高版本、Python 3.12 或更高版本。

```sh
cd AstrBot/data/plugins
git clone https://github.com/mtrlps-community/schetifer astrbot_plugin_schetifer
```

然后在 AstrBot WebUI 中重载插件。

**依赖项**

- `gamedig>=0.10.0`——用于 GameDig 模式查询游戏服务器。
- `icmplib>=3.0.4`——用于 ICMP Ping。取决于主机权限，ICMP Ping 可能需要额外权限；不可用时请改用 TCP Ping 或 GameDig。

这些依赖已声明在 `requirements.txt` 中，由 AstrBot 安装。

## 使用

插件有两处配置入口：**AstrBot 插件配置**（全局开关）和标题为 **服务器与重启计划** 的**插件页**（服务器、计划时段、目标会话与模板）。

### 通知目标会话

选择接收通知的群组或私聊会话，有两种方式：

- 在 AstrBot 插件配置的「通知目标会话」UMO 选择器中设置；
- 在插件页的「广播目标会话」卡片中勾选，支持搜索，按平台、会话类型与选中状态筛选，并支持**全选当前筛选**、**清空选择**与**刷新会话列表**。

会话来源包括平台适配器缓存、AstrBot 数据库（只读），以及刷新时向 aiocqhttp 查询的群组／好友列表。`webchat` 与 `unknown` 平台不会出现在可选项中。**新发现的会话不会被自动勾选**；已保存但暂时探索不到的 UMO 会以「已保存但未发现」标记显示，便于取消勾选。保存的是完整 UMO，插件页与插件配置读写同一组字段。若之后更改 AstrBot 的会话隔离（`unique_session`）设置，请重新选择。

### 服务器与计划时段

在插件页中添加服务器。每台服务器包含：

| 字段 | 说明 |
| --- | --- |
| 名称 | 通知中显示的服务器名称。 |
| 启用 | 是否监控这台服务器。 |
| 监控模式 | `Ping` 或 `GameDig`。 |
| 主机地址 | 主机名或 IP 地址。 |
| 端口 | GameDig 与 TCP Ping 必填；ICMP Ping 不使用。 |
| 游戏类型 | GameDig game id，例如 `minecraft`、`teamfortress2`、`csgo`、`rust`。 |
| Ping 方式 | 监控模式为 `Ping` 时可选 `ICMP` 或 `TCP`。 |
| 计划范围 | 一个或多个重启时段。 |
| 通知模板 | 可选的单台服务器覆盖模板；留空则使用全局模板。 |

每个计划范围包含：

- **开始／结束时间**——配置时区下的 `HH:MM`。包含开始时间，不包含结束时间。
- **频率**——`daily`（每天）、`weekdays`（工作日，周一至周五）、`weekends`（周末），或使用 `weekly` 并选择星期。
- **启用**——未启用的范围会被忽略。

结束时间早于开始时间时视为跨午夜；两者相等（`end == start`）表示 24 小时。跨午夜的时段归属于开始的那一天。没有启用范围的服务器不会触发任何通知。

### 全局设置

| 设置 | 默认值 | 说明 |
| --- | --- | --- |
| `target_groups` | `[]` | 接收通知的会话 UMO 列表；可在插件配置的 UMO 选择器或插件页的「广播目标会话」中设置。 |
| `timezone` | `Asia/Shanghai` | 用于判断计划时段与生成消息时间的 IANA 时区，例如 `Asia/Shanghai`、`Asia/Hong_Kong`、`Asia/Taipei`。留空则使用主机时区。 |
| `probe_interval` | `10` | 计划时段生效时，两次探测之间的间隔（秒）。 |
| `probe_timeout` | `5` | 单次探测的超时时间（秒）。 |
| `failure_threshold` | `1` | 判定离线所需的连续失败次数。 |
| `notify_on_down` | `true` | 是否发送「开始重启」通知。关闭后不会记录或追踪离线，因此也不会发送恢复通知。 |
| `notify_on_recovery` | `true` | 在已经发送重启通知后，服务器恢复上线时是否发送恢复通知。 |
| `down_message` | 内置模板 | 全局「开始重启」通知模板。 |
| `recovery_message` | 内置模板 | 全局「恢复上线」通知模板。 |

### 通知时机

1. 只有在至少一个启用的计划范围生效时，插件才会每隔 `probe_interval` 秒探测启用的服务器。
2. 每次探测失败会增加该服务器的连续失败计数；探测成功会将其清零。探测错误不会影响计数。
3. 在生效的时段内，当连续失败次数达到 `failure_threshold`，且服务器尚未被标记为离线时，服务器即被判定为离线；如果启用了 `notify_on_down`，会向每个已选目标会话发送一条「开始重启」通知。每次离线只通知一次。
4. 发出重启通知后，即使计划时段结束，插件也会继续探测该服务器。下一次探测成功时会发送恢复通知（如果启用了 `notify_on_recovery`），重置离线状态，并恢复为只在计划时段内探测。
5. 尚未发出通知的服务器不会在计划时段外被探测。如果服务器在时段开始前就已经离线，时段开始后的首次失败探测会正常计入门槛。
6. 探测错误——例如未知的 GameDig game id、缺少依赖、ICMP 权限不足等配置或环境问题——不会发送通知，也不会改变离线状态。

### 通知模板

通知模板可在插件页的「全局通知模板」卡片或插件配置中修改；单台服务器可以在服务器区块中填写自己的覆盖模板。单台服务器的覆盖模板留空时会使用全局模板，全局模板留空时则使用内置默认模板。

内置默认模板，以及 `{status}`、`{mode}`、`{range}`、`{error}` 等占位符生成的文本目前为简体中文；如需其他语言，请自定义模板。

| 占位符 | 值 |
| --- | --- |
| `{server}` | 服务器名称；未命名时使用主机地址。 |
| `{time}` | 配置时区下的时间（`YYYY-MM-DD HH:MM:SS`）。 |
| `{date}` | 日期（`YYYY-MM-DD`）。 |
| `{clock}` | 时间（`HH:MM:SS`）。 |
| `{range}` | 当前生效的计划范围描述。 |
| `{mode}` | 监控模式；GameDig 模式包含游戏类型。 |
| `{host}` | 主机名或 IP 地址。 |
| `{port}` | 端口；未设置时为空。 |
| `{status}` | 状态行：离线或错误原因，或在线时的玩家数、地图与延迟等信息。 |
| `{players}`、`{max_players}` | 玩家数，探测返回时可用。 |
| `{map}` | 地图名称，探测返回时可用。 |
| `{latency}` | 探测延迟，可用时显示。 |
| `{error}` | 探测错误文本，存在时显示。 |

未知占位符会渲染为空字符串。模板格式有误时，会回退到对应事件的内置默认模板。

### 测试

- **测试探测**使用表单中当前的服务器值进行探测，不会改变监控状态。
- **测试重启通知**／**测试恢复通知**会向已选目标会话发送渲染后的通知。使用前请先保存服务器，并且至少选择一个目标会话。

## 插件页

插件页（英文界面中显示为 **Servers & restart schedules**）用于日常管理：

- **广播目标会话**——搜索、筛选、勾选并刷新目标会话。
- **全局通知模板**——编辑全局的「开始重启」与「恢复上线」模板。
- **服务器**——新增、编辑、删除、启用或停用服务器，编辑计划范围，测试探测，并发送测试通知。
- **通知模板占位符**——支持的占位符参考。
- **全局设置**——只读展示插件配置中的时区、探测、门槛与通知设置。

修改后需点击 **保存更改** 才会写入。页面自带语言选择器（简体中文／繁體中文／English）；在手动选择之前，它会跟随 AstrBot WebUI 的语言。

## 数据与状态

数据保存在 AstrBot 插件数据目录，而不是插件源码目录：

- `data/plugin_data/astrbot_plugin_schetifer/servers.json`——服务器与计划范围。
- `data/plugin_data/astrbot_plugin_schetifer/state.json`——连续失败次数、已通知的离线与最近探测结果。

状态文件是重载插件不重复通知的关键。删除 `state.json` 会清空失败计数与离线状态。如果数据文件无法解析，插件会将其改名为 `.corrupt-<timestamp>` 备份后，以空数据启动。

## 开发

核心逻辑位于 `astrbot_plugin_schetifer/`，不导入 AstrBot，因此测试无需启动 AstrBot 实例。前端没有构建步骤。

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install ruff pytest pytest-asyncio
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
node --check views/servers/app.js
```

更多开发约定见 [AGENTS.md](AGENTS.md)。

## 致谢

- GameDig 模式使用 `gamedig` Python 包；ICMP Ping 使用 `icmplib`。
- 本项目是为 [AstrBot](https://github.com/AstrBotDevs/AstrBot) 开发的插件。

> Made with ❤️ by [**Let's Play Community Team**](https://github.com/mtrlps-community) | [Website](https://www.lpsguide.cn/) · [Status](https://status.lpsguide.cn/)
> <br>Licensed under [MIT LICENSE](LICENSE).
