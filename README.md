<p align="right">
  <a href="./README.en.md">English</a> · <b>简体中文</b> · <a href="./README.zh-TW.md">繁體中文</a>
</p>

<h1 align="center">shetifer</h1>
<p align="center">适用于服务器的计划重启作业 Astrbot 消息提示工具</p>

## 特性

- **支持多时段**：每一个时段均支持独立设置起止时间和指定星期，支持跨日。
- **支持两种检测方式**：可使用 ICMP 或 TCP Ping 检查连通性，也可使用 GameDig 模式查询游戏服务器的状态。
- **开始结束雨露均沾**：在设定的时段当中，无论是开始重启作业/服务恢复都会发送通知。
- **快捷会话选择**：可从 AstrBot 的平台缓存与数据库中选择广播目标，并可向 aiocqhttp 刷新会话列表。
- **你的通知，你来定义**：支持通知模板自定义，丰富占位符可供选择。

## 安装

| 项目 | 要求 | 说明 |
| --- | --- | --- |
| AstrBot | >= 4.30.0 | 运行环境 |
| Python | >= 3.12 | 运行环境 |
| gamedig | >= 0.10.0 | 用于 GameDig 模式查询游戏服务器 |
| icmplib | >= 3.0.4 | 用于 ICMP Ping；可能需要主机权限，不可用时请改用 TCP Ping 或 GameDig |

Python 依赖已声明在 `requirements.txt` 中，由 AstrBot 安装。

**AstrBot WebUI**

打开 **插件 → 已安装**，点击 **安装插件（+）**，选择 **从链接安装**，填入：

```text
https://github.com/fenychn0206/schetifer
```

AstrBot 会读取 `metadata.yaml`，并按 `requirements.txt` 安装所需的 Python 依赖。

**手动安装**

```sh
cd AstrBot/data/plugins
git clone https://github.com/fenychn0206/schetifer astrbot_plugin_schetifer
```

然后在 AstrBot WebUI 中重载插件。

## 使用

安装完成后 Astrbot 侧边栏将出现「服务器重启通知配置」选项卡，点击打开配置面板，所有配置均可一站式完成。

### 通知目标会话

在插件页的「广播目标会话」卡片中勾选要接收通知的群组或私聊会话，支持搜索，按平台、会话类型与选中状态筛选，并支持**全选当前筛选**、**清空选择**与**刷新会话列表**。

会话来源包括平台适配器缓存、AstrBot 数据库（只读），以及刷新时向 aiocqhttp 查询的群组／好友列表。`webchat` 与 `unknown` 平台不会出现在可选项中。**新发现的会话不会被自动勾选**；已保存但暂时探索不到的 UMO 会以「已保存但未发现」标记显示，便于取消勾选。保存的是完整 UMO。若之后更改 AstrBot 的会话隔离（`unique_session`）设置，请重新选择。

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

以下设置均在插件页的「全局设置」区块编辑，并与其他全局设置一起保存在插件数据目录的 `settings.json` 中。

| 设置 | 默认值 | 说明 |
| --- | --- | --- |
| `target_groups` | `[]` | 接收通知的会话 UMO 列表；在插件页的「广播目标会话」中设置。 |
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

通知模板可在插件页的「全局通知模板」卡片中修改；单台服务器可以在服务器区块中填写自己的覆盖模板。单台服务器的覆盖模板留空时会使用全局模板，全局模板留空时则使用内置默认模板。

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

插件页用于日常管理：

- **广播目标会话**——搜索、筛选、勾选并刷新目标会话。
- **全局通知模板**——编辑全局的「开始重启」与「恢复上线」模板。
- **服务器**——新增、编辑、删除、启用或停用服务器，编辑计划范围，测试探测，并发送测试通知。
- **通知模板占位符**——支持的占位符参考。
- **全局设置**——编辑时区、探测间隔、探测超时、连续失败门槛与通知开关。

修改后需点击 **保存更改** 才会写入。页面自带语言选择器（简体中文／繁體中文／English）；在手动选择之前，它会跟随 AstrBot WebUI 的语言。

## 数据与状态

数据保存在 AstrBot 插件数据目录，而不是插件源码目录：

- `data/plugin_data/astrbot_plugin_schetifer/servers.json`——服务器与计划范围。
- `data/plugin_data/astrbot_plugin_schetifer/state.json`——连续失败次数、已通知的离线与最近探测结果。
- `data/plugin_data/astrbot_plugin_schetifer/settings.json`——全局设置（目标会话、时区、探测与通知开关、全局通知模板）。

状态文件是重载插件不重复通知的关键。删除 `state.json` 会清空失败计数与离线状态。如果数据文件无法解析，插件会将其改名为 `.corrupt-<timestamp>` 备份后，以空数据启动。

从旧版本升级时，原先保存在 AstrBot 插件配置中的全局设置会在首次启动时自动迁移到 `settings.json`；之后所有全局设置都在插件页编辑。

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

> Made with ❤️ by **Frederick Chen** ([@fenychn0206](https://github.com/fenychn0206)) | [Blog](https://www.ooowl.net) · [Portfolio](https://im.ooowl.net) · [Twitter](https://x.com/fenychn0206) · [Sponsor(Afdian)](https://afdian.com/a/fenychn0206)
> <br>Licensed under [MIT LICENSE](LICENSE).
