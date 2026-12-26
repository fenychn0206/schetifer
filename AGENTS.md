# AGENTS.md

本文件说明本仓库的开发约定，供协作者与 AI Agent 快速上手。修改功能前请先读完本文件。

## 项目定位

`schetifer` 是一个 AstrBot 插件：在设置好的计划时段内监控服务器（Ping 或 GameDig），
服务器在那段时间内无法连接时，通过 AstrBot 向指定群组／会话发送可自定义内容的通知。

- 插件名称（`metadata.yaml` 的 `name`）：`astrbot_plugin_schetifer`
- 目标 AstrBot 版本：`>=4.30.0`（会使用 `astrbot.api.web` 与插件页面 Views）
- 开发分支：`dev`
- 参考文档：<https://docs.astrbot.app/dev/star/plugin-new.html>

## 硬性规则

1. **先不要修改 `README.md`**，除非需求方明确要求；文档进度请写在本文件。
2. 网络请求一律使用异步库（`aiohttp`、`httpx` 等），**不要用 `requests`**。
3. 插件的持久化数据一律放在 AstrBot 的 plugin data 目录
   （`data/plugin_data/astrbot_plugin_schetifer/`），不要写进插件源码目录。
4. 不要让单一服务器的错误拖垮整个监控循环；所有网络／查询异常都要捕获并记日志。
5. 完成一个可独立验证的小部分就 `git commit` 一次，提交信息使用 Conventional Commits
   （`feat:`、`fix:`、`test:`、`docs:`、`chore:`、`refactor:`）。
6. 提交前执行格式化与测试（见下方「开发指令」），不要提交未格式化或不通过测试的代码。
7. 默认文案（`metadata.yaml`、通知模板、后端消息、页面静态 fallback）
   使用简体中文；英文与繁体中文由 `.astrbot-plugin/i18n/` 提供。代码注释可用繁体中文或英文。

## 目录结构

```text
.
├─ AGENTS.md
├─ CODE_OF_CONDUCT.md         # 行为准则（简体中文＋英文）
├─ LICENSE
├─ README.md                  # 简体中文 README（默认）
├─ README.en.md               # 英文 README
├─ README.zh-TW.md            # 繁体中文 README
├─ metadata.yaml              # AstrBot 插件元数据
├─ requirements.txt           # 第三方 Python 依赖
├─ pyproject.toml             # ruff / pytest 开发设置（不影响 AstrBot 加载）
├─ logo.png                   # 插件市场／插件页 Logo（256×256）
├─ main.py                    # AstrBot 插件入口（Star 子类）
├─ .astrbot-plugin/i18n/      # zh-CN.json / zh-TW.json / en-US.json（metadata、views）
├─ astrbot_plugin_schetifer/  # 可测试的核心逻辑（不依赖 AstrBot）
│  ├─ __init__.py
│  ├─ models.py               # 服务器 / 计划范围数据模型与验证
│  ├─ settings.py             # 全局设置 → Settings
│  ├─ schedule.py             # 计划时段判断
│  ├─ monitor.py              # TCP / ICMP / GameDig 探测
│  ├─ engine.py               # 探测结果 → 通知事件（状态机）
│  ├─ messages.py             # 通知文案渲染与占位符
│  ├─ notification_i18n.py    # 通知占位符的多语言文本（复用 .astrbot-plugin/i18n）
│  ├─ session_directory.py    # 目标会话探索（平台缓存／AstrBot DB／aiocqhttp）
│  ├─ activity_log.py         # 活动日志记录、保留上限与 logs.json 持久化
│  └─ store.py                # JSON 读写／隔离与 servers.json / state.json / settings.json
├─ views/                     # 插件页面（全局设置、服务器、目标会话、通知模板与日志）
│  └─ servers/
│     ├─ index.html
│     ├─ app.js
│     ├─ style.css
│     └─ icon.svg
└─ tests/                     # pytest 测试（核心模块＋以 stub 测试 main.py）
```

## AstrBot 接口备忘

- 插件入口：插件根目录的 `main.py`，加载时提供 `Star` 子类，构造函数接受
  `(context: Context, config: AstrBotConfig | None = None)`；没有插件配置时也能加载。
- 主动发送消息：`await self.context.send_message(unified_msg_origin, message_chain)`。
  目标是 `unified_msg_origin`（UMO），可由 `event.unified_msg_origin` 获取。
- 本插件不使用 AstrBot 插件配置页：仓库中没有 `config.schema.json`／`_conf_schema.json`，
  所有全局设置都在插件页编辑，保存于插件数据目录的 `settings.json`。
- 插件页面：`metadata.yaml` 的 `views` 声明、`views/<name>/index.html` 入口；
  前端用 `window.AstrBotPluginView` bridge 调用后端 Web API；后端用
  `context.register_web_api("/astrbot_plugin_schetifer/...", handler, ["GET"], "说明")` 注册。
  后端 handler 从 `astrbot.api.web` 获取 `request`、`json_response`、`error_response` 等。
- 数据目录：`from astrbot.api.util import get_astrbot_plugin_data_path`
  （v4.30.0 之前是 `astrbot.core.utils.astrbot_path`，本插件不支持旧路径）；插件数据保存在其下的
  `astrbot_plugin_schetifer/`（`servers.json`、`state.json`、`settings.json`、`logs.json`）。
- AstrBot 版本：`from astrbot.api.util import get_astrbot_version`。
- 目标会话探索：`SessionDirectory`（`astrbot_plugin_schetifer/session_directory.py`）会合并
  平台 adapter 的 `_session_scene` 缓存、AstrBot DB（`conversations_v3`／旧 `conversations`、
  `umo_senders`、`umo_aliases`）与（按下刷新时）aiocqhttp 的群组／好友列表；全程只读。
  `webchat` 与 `unknown` 平台不列入可选会话。
- 插件国际化：`.astrbot-plugin/i18n/<locale>.json`，结构为 `metadata`、`views`
  （`config` 段已随 AstrBot 插件配置表单移除）；
  插件页面用自己的 `t()` 读取 `bridge.ready()` 提供的 `context.i18n`，并提供页面内置语言选择器
  （简体中文／繁體中文／English），因此即使 AstrBot WebUI 目前没有繁体中文 locale，也能切换繁体中文。
  AstrBot WebUI 切换语言时，页面会跟随新的 locale（并清除页面内手动选择）。

## 功能设计（当前版本）

### 设置来源

- **广播目标会话**（`target_groups`）：在插件页的「广播目标会话」卡片勾选。页面按「保存更改」时
  会写入 `settings.json`，并立即更新内存中的 `Settings`。因为保存的是完整 UMO，若日后更改
  AstrBot 的会话隔离（`unique_session`）设置，需重新选择。
- **全局设置**（时区、通知语言、探测间隔、探测超时、连续失败门槛、通知开关）：插件页
  「全局设置」区块的「探测与通知」卡片，保存于 `settings.json`。
- **全局通知模板**（`down_message`、`recovery_message`）：插件页的「全局通知模板」卡片；
  留空会回退到默认模板。
- **服务器与计划范围**：插件页面「服务器重启通知配置」管理，保存于
  `data/plugin_data/astrbot_plugin_schetifer/servers.json`。
- **旧版配置迁移**：`settings.json` 不存在时，首次加载会读取旧版 AstrBot 插件配置
  （构造参数或 `data/config/astrbot_plugin_schetifer_config.json`）并保存为 `settings.json`；
  之后不再读写 AstrBot 插件配置。

### 广播目标会话

- 插件页的「广播目标会话」卡片列出可接收通知的会话，支持搜索（群名／会话 ID／UMO）、
  平台筛选、场景筛选（群聊／私聊）、状态筛选（全部／已选／未选）、全选当前筛选、清空选择
  与「刷新会话列表」。
- 会话来源（参考 `astrbot_plugin_broadcast`，MIT，TonyV2Intl）：
  1. 平台 adapter 内存中的 `_session_scene`（群聊／私聊缓存）；
  2. AstrBot DB 中已知 UMO（`conversations_v3`、旧 `conversations`、`umo_senders`、
     `umo_aliases`；`umo_aliases` 提供显示名称）；
  3. 按下「刷新会话列表」时，额外向 aiocqhttp 查询 `get_group_list`／`get_friend_list`。
- **新发现的会话不会自动勾选**（与参考插件不同，避免在未确认的情况下把通知发到新群组）；
  用户需自行勾选并按页面右下角的保存按钮。
- 已保存但目前探索不到的 UMO 会以虚线列、黄色「已保存但未发现」标记显示在最上方，可取消勾选。
- 后端端点：`GET /astrbot_plugin_schetifer/sessions`（不远程查询）与
  `POST /astrbot_plugin_schetifer/sessions/refresh`（可选 `{"refresh": true}`）。
- 页面保存端点仍是 `POST /astrbot_plugin_schetifer/servers`；请求包含 `servers` 与 `settings`
  对象（`target_groups`、`timezone`、`probe_interval`、`probe_timeout`、`failure_threshold`、
  `notify_on_down`、`notify_on_recovery`、`down_message`、`recovery_message`、
  `notification_language`）。设置会写入 `settings.json`，并立即应用到运行中的设置。

### 语言与 UI

- `metadata.yaml` 的默认文案为简体中文；英文与繁体中文由 `.astrbot-plugin/i18n/` 的
  `metadata` 与 `views` 提供。
- 页面所有固定文案、按钮、错误提示与状态标签都走 i18n；后端 Probe 错误以稳定 `error_code`
  返回，页面再按当前语言显示，避免英文界面出现中文错误消息。后端仍保留简体 `error` 文本供
  通知模板与后端日志使用。
- 前端布局以 AstrBot 管理面板的「系统设置」为基准：940px 宽页面、36px 顶部留白、
  1.72rem／780 的页标题、左侧 126px 分区导航（全局设置／通知目标／通知模板／服务器／日志）、
  34px 栏间距与右侧 744px 内容区；分区使用 `settings-section`（标题 1.34rem／780、
  下边距 22px），配置表单使用 `system-config-group` 把组标题放在卡片外，
  卡片为 `settings-list-card`（1px 细边框、`--astrbot-radius-card` fallback 20px）。
  设置项沿用 AstrBot 的 `config-row`（`minmax(0, 1fr) minmax(180px, 34%)`、18px gap、
  12px 16px padding、底部分隔线）排列。
  导航项使用 15px 图标、0.84rem／680 文字与 BEM 式激活状态，日志分区前有分隔线；
  页面标题右侧保留语言选择与「重新载入」操作。
  日志分区改以 AstrBot「数据与日志」的日志页为基准：灰色圆角工作区、可由按钮展开的
  终端上方筛选板块、顶部搜索与导出操作、深色等宽终端与按级别着色的日志行（详见「活动日志」）。
  表单控件使用 `--astrbot-radius-control` fallback 12px 的 outlined compact 样式（38% 边框、
  聚焦 2px），开关为 AstrBot 的 inset switch，按钮采用 Vuetify tonal／text 风格；保存按钮为
  右下角 52px 偏移的 darkprimary 浮动按钮（58px、`--astrbot-radius-control` fallback 12px
  圆角，与 AstrBot 4.30.5 配置文件页的 x-large icon button 一致；行动版同样偏移，避免与
  未保存 pill 重叠），未保存提示为左下角带 alert 图标的浮动 pill；日志等不涉及设置的分区
  不显示保存按钮与未保存提示。
  目标会话采用 AstrBot 风格的内嵌卡片，计划范围沿用嵌套容器样式；确认弹窗采用
  `--astrbot-radius-dialog` fallback 28px 与 pill 按钮。继续使用 AstrBot bridge 注入的颜色
  token（`--primary`、`--astrbot-color-error` 等），并从 bridge context 的
  `themeColors.darkprimary` 同步保存按钮颜色；保留原生星期 checkbox 与 inline SVG 图标，
  深色模式以 `html[data-theme="dark"]` 调整状态色。
- 行动版（`<=720px`）导航按 AstrBot Settings 的方式自动换行，标题缩小为 1.36rem，
  设置项改为单列并把控件铺满，通知目标的状态标签栏铺满为 40px 高分段控件；按钮、输入框与
  确认弹窗跟随容器宽度。
- 字体直接采用 AstrBot 面板的同一套设置：页面载入相同的 Google Fonts 样式表
  （Outfit／Noto Sans），`font-family` 使用 AstrBot 的 CJK fallback，不再声明页面专属字体；
  模板编辑器使用与字段一致的 AstrBot 正文字体，UMO 等标识文本沿用 monospace fallback。
- 主题色统一由 `--primary: var(--astrbot-color-primary, #3c96ca)` 提供（fallback 与默认
  AstrBot PurpleTheme、插件 Logo 一致）；`--info` 也由 `--primary` 派生，不再使用额外的蓝色。
  成功／警告／危险等语义状态色保持独立。
- 导航图标 15px、按钮图标 18px、保存按钮 24px，与 AstrBot 的图标比例一致；中性按钮图标
  使用主题色，primary／danger 按钮沿用各自文字色，保存按钮用 `on-primary`。
  测试探测／测试重启通知／全选改用 wifi／bell／done_all 图标。

### 计划范围与频率

- 每个服务器可新增**多个计划范围**；每个范围包含：
  - `start` / `end`：当日开始与结束时间（`HH:MM`）。`end <= start` 视为跨午夜，
    `end == start` 视为 24 小时。
  - `frequency`（频率）：`daily`（每天）、`weekdays`（工作日，周一至周五）、
    `weekends`（周末）、`weekly`（每周，使用 `days` 勾选星期）。
- 只有在**任一启用的计划范围生效中**时，才会因「服务器离线」发送重启通知。
- 探测间隔与连续失败门槛是全局设置（`probe_interval` 秒、`failure_threshold` 次）。
  只有连续失败达到门槛才判定为离线，避免一次网络抖动就误报。

### 通知时机与去重

- 计划时段内，连续探测失败达到门槛后判定为离线：发送「开始重启」通知，每次宕机只发一次。
- 已发送过「开始重启」的服务器，即使计划时段结束仍会继续探测；一旦恢复上线，
  发送「恢复」通知并重置状态。
- 由于要检测恢复，**只发送过重启通知的服务器**才会在计划时段外继续探测。
- 状态（连续失败次数、是否已通知本次宕机）会保存到
  `data/plugin_data/astrbot_plugin_schetifer/state.json`，插件重载后不会重复通知。
- 由于计划时段外不探测（除非正在等待恢复），若服务器在计划时段开始前就离线，
  会在时段开始后第一次判定离线时发送通知；这符合「处于计划时间且宕机即通知」。
- 计划时段外不会对正常服务器做任何网络探测。

### 监控模式

- `ping`：对 `host` 做连通性探测。可选 `tcp`（连接 `host:port`）或 `icmp`（icmplib）。
- `gamedig`：使用 `gamedig`（Rust GameDig 的 Python 绑定）查询游戏服务器，
  需要 `host`、`port` 与 `game`（GameDig game id，例如 `minecraft`、`teamfortress2`、
  `csgo`、`rust`）。查询失败视为离线；未知 game id 等配置错误视为 `error`，不会发送通知。
  注意：Python 绑定的 `address` 必须是 IP 地址，`monitor.py` 会先用异步 DNS
  （通过线程调用 `socket.getaddrinfo`）解析主机名再查询。

### 通知内容

- 发送到 `target_groups` 内所有已配置的 UMO（群组或私聊会话）。
- 全局通知文案可在插件页的「全局通知模板」自定义（支持 `{server}`、`{time}`、
  `{status}` 等占位符）；也可在服务器页面为个别服务器覆盖。
- 单台服务器的「开始重启／恢复上线通知（覆盖）」直接显示在服务器卡片中，不再使用
  `<details>` 折叠块；标题为「自定义通知文案（可选，留空使用全局模板）」，下方保留占位符提示。
  服务器卡片底部保留 16px 内边距，使自定义模板区域与卡片边框之间保持与顶部一致的留白。

### 通知语言

- 全局设置 `notification_language` 支持 `zh-CN`、`zh-TW`、`en-US`，默认 `zh-CN`；
  服务器上的同名字段可为空（跟随全局）或指定语言。
- 通知渲染通过 `resolve_notification_language` 解析服务器实际语言；`{status}`、`{mode}`、
  `{range}`、`{error}` 等占位符内容（包括测试通知）会按该语言生成；自定义模板正文与内置默认
  模板正文不翻译。
- 占位符文本复用 `.astrbot-plugin/i18n/<locale>.json` 的 `views.servers.probe.*`、
  `frequencies`、`weekdays`、`ranges` 等 key，实现位于
  `astrbot_plugin_schetifer/notification_i18n.py`。
- 插件页面：全局「探测与通知」卡片有「通知语言」选择器；单台服务器的服务器表单有
  「通知语言」选择器（可选择「跟随全局设置」）。

### 活动日志

- 插件数据目录保存 `logs.json`，最多保留最近 500 条；每条记录包含 UTC 时间、级别
  （`info`／`warning`／`error`）、稳定事件代码、可选的服务器 ID／名称、可选的通知目标 UMO，
  以及少量参数。记录中不落盘翻译后的文案，页面按当前语言用
  `views.servers.logs.events.*` 渲染，历史记录会随语言切换重新显示。
- `ActivityLog`（`astrbot_plugin_schetifer/activity_log.py`）负责追加、按上限裁剪、原子写入
  与损坏文件隔离；持久化失败不会影响监控循环。事件包括：插件启动／停止、设置保存、监控
  循环／状态保存异常、服务器探测状态变化（在线／离线／错误，只在状态变化时记录，避免每次
  探测刷屏）、探测异常、每个目标会话的通知成功／失败（含测试通知），以及未设置目标、
  找不到目标平台等失败情况。
- 后端端点：`GET /astrbot_plugin_schetifer/logs`，返回最新在前的记录、总数与保留上限。
  页面在打开「日志」分区时拉取，并提供「刷新日志」按钮；读取日志不会修改
  `servers.json`／`settings.json`。
- 左侧「日志」分区（选项卡）采用 AstrBot 4.30.5「数据与日志 → 日志」的 console 样式
  （参考 `dashboard/src/views/ConsolePage.vue` 与
  `dashboard/src/components/shared/ConsoleDisplayer.vue`）：灰色圆角工作区、顶部「过滤器」
  按钮与搜索、导出、刷新操作、终端上方的筛选板块、`#17191c` 深色等宽终端。日志按时间正序
  显示（最新在底部），打开／刷新时若已在底部则贴底；级别以 AstrBot 的 INFO／WARNING／ERROR
  色值着色，搜索关键词以黄色高亮，行动版筛选板块在终端上方换行、日志行改为单列。
- 筛选板块位于终端上方，默认收起，由顶部「过滤器」按钮展开／收起；按钮在面板展开或范围／
  级别条件生效时使用 tonal 样式，蓝点表示范围或级别条件生效（关键词搜索不计入）。面板包含
  级别多选（带级别色点）、范围单选（插件日志／服务器／群组／会话）、服务器／群组下拉与
  重置；范围选中服务器／群组时才显示对应下拉。关闭面板不会清除筛选条件；重置清除级别与
  范围，不清除搜索词。筛选与搜索都在浏览器端完成，单台服务器／单个群组视图分别按记录中的
  `server_id`／`target_umo` 过滤。服务器与群组选项由当前配置和日志中出现过的 ID 合并，
  因此已删除服务器的历史记录仍可查看；群组名称优先使用会话探索结果，找不到时回退 UMO。
- 顶部「导出」按钮把当前筛选结果（含搜索词）按时间正序导出为 UTF-8 文本文件
  `schetifer-logs-YYYYMMDD-HHmmss.txt`，文件头记录导出时间、范围、级别、搜索词与条数，
  正文为本地化后的时间／级别／消息；导出由浏览器端 Blob + 下载链接完成，没有可见日志时
  显示警告，失败时显示错误。导出不会修改持久化日志或设置。

## 开发指令

使用项目虚拟环境或系统 Python（需 Python >= 3.12；本插件依赖 `gamedig`）：

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install ruff pytest pytest-asyncio
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
node --check views/servers/app.js   # 前端语法检查（需要 Node.js）
```

- 目前测试覆盖：数据模型／验证、计划时段（含跨午夜）、探测结果分类（TCP / ICMP /
  GameDig 以 monkeypatch 模拟）、通知文案与占位符多语言、状态机、持久化（含全局设置）、
  目标会话探索（adapter 缓存、DB、aiocqhttp 刷新）、活动日志（持久化／上限／参数清理／
  Web API／事件记录／日志页搜索、筛选与导出结构）、i18n 文件的 key／placeholder 一致性与页面
  使用到的 i18n key，以及用 stub 替代 AstrBot 的 `main.py` 集成测试（含后台监控循环、
  全局设置／服务器保存、旧版配置迁移与 Web API）。
- 前端不依赖构建工具；修改 `views/servers/app.js` 后请至少执行 `node --check`。
- 提交前请确认 `git status` 没有意外修改 `README.md`。
- 已用 AstrBot 4.30.5 的 `PluginManager` 实际加载与重载插件（无插件配置表单、Views 解析、
  Web API 注册、旧实例 terminate）；另以真实 AstrBot DB 验证目标会话探索（`conversations_v3`、
  `umo_senders`、`umo_aliases`）、aiocqhttp 刷新与页面保存全局设置会写入 `settings.json`。
  核心与页面逻辑另有自动化测试。
- 插件页面的确认窗口使用自制 overlay，不依赖 `window.confirm`／`<dialog>.showModal`，
  因为插件 iframe 的 sandbox 没有 `allow-modals`。

## 变更记录（给接手的 Agent）

- 2026-12-20：创建插件骨架、`AGENTS.md`、依赖与工具设置。
- 2026-12-20：确认需求语义：范围＝每日起止时间；频率＝每天／每周／工作日等重复规则；
  宕机时通知「开始重启」，恢复时通知「恢复」，每次宕机只通知一次。
- 2026-12-20：完成核心监控／通知逻辑、AstrBot 入口与插件配置表单。
- 2026-12-20：完成插件页面「服务器与重启计划」（每台服务器一个区块、可新增多个范围、
  Ping/GameDig 模式切换、测试探测与测试通知）。
- 2026-12-20：补齐 pytest 测试；README.md 仍未修改。
- 2026-12-20：修正 GameDig 主机名解析、GameDig 重试次数、系统时区空值与非整数端口校验；
  插件页面改为 sandbox-safe 确认窗口。
- 2026-12-20：新增简体中文（默认）／繁体中文／英文 i18n；页面加入语言选择器与完整翻译。
- 2026-12-20：后端探测错误加入 error_code 并在页面本地化；UI 改为 Material Design／AstrBot 风格。
- 2026-12-20：Logo 改为白底无边框、蓝色铃铛＋右下角时钟徽章（纯色前景，`logo.png` 与 `views/servers/icon.svg`）。
- 2026-12-20：插件页新增「广播目标会话」与可编辑的「全局通知模板」；新增目标会话探索与
  `/sessions`、`/sessions/refresh` API，保存时同步写回 AstrBot 插件配置。
- 2026-12-20：插件页 UI 还原为 Material 改版前的自定义样式（细边框、旧版按钮与原生 checkbox），
  新功能区块沿用同一视觉语言；深色模式仍以 AstrBot tokens 搭配状态色覆盖。
- 2026-12-20：统一页面主题色（全部蓝色强调改用 `--primary`，与 AstrBot 主题色及 Logo 一致）；
  整理图标（统一尺寸与颜色、语言图标整合进选择器、改用 wifi／bell／done_all 等语义图标）。
- 2026-12-20：新增简体中文（默认）、英文与繁体中文 README（参考 hikyaku README 格式）。
- 2026-12-20：仓库迁移至 <https://github.com/fenychn0206/schetifer>，同步更新 git remote、
  `metadata.yaml` 的 `author`／`repo` 与三语 README 的安装、clone 链接及页脚致谢。
- 2026-12-20：下拉菜单改用统一自定义箭头，并移除语言选择器旁可见的「语言」文本。
- 2026-12-20：插件页／侧边栏标题改为「服务器重启通知配置」（Server restart notification settings），
  三语 README 同步。
- 2026-12-20：三语 README 移除「致谢」／Credits 章节。
- 2026-12-20：README 默认语言改为英文：`README.md` 改为英文，原简体中文内容移至
  `README.zh-CN.md`，移除 `README.en.md`，三语 README 的语言切换链接同步更新。
- 2026-12-21：README 默认语言改回简体中文：`README.md` 还原为简体中文，恢复
  `README.en.md`，移除 `README.zh-CN.md`，三语 README 的语言切换链接同步更新。
- 2026-12-21：繁体中文文件与界面（`README.zh-TW.md`、`.astrbot-plugin/i18n/zh-TW.json`、
  本文件）改用港式繁体中文用语（例如网络、用户、星期一、每星期、群组聊天／私人聊天、传回）；
  locale key 维持 `zh-TW` 以兼容 AstrBot。
- 2026-12-21：三语 README 底部作者信息更新为 Frederick Chen，并加入 Blog、Portfolio、
  Twitter 与 Sponsor（Afdian）链接。
- 2026-12-21：`AGENTS.md` 改用简体中文；`CODE_OF_CONDUCT.md` 改为简体中文在前、英文在后的双语版本。
- 2026-12-21：`CODE_OF_CONDUCT.md` 更新为贡献者公约 3.0 双语版本，简体中文翻译参考官方 3.0
  中文版，举报方式设为 me@ooowl.net，并修正链接末尾句号的格式。
- 2026-12-21：全局配置统一到插件页：移除 `config.schema.json`（不再使用 AstrBot 插件配置页），
  插件数据目录新增 `settings.json` 保存全局设置；旧版 AstrBot 插件配置在首次加载时迁移；
  插件页新增可编辑的时区、探测间隔／超时、连续失败门槛与通知开关；i18n 移除 `config` 段。
- 2026-12-21：三语 README 同步：特性区块改用新的文案，使用说明改为插件页一站式配置，
  补充 `settings.json` 与旧版配置迁移说明。
- 2026-12-21：三语 README 在「安装」标题下新增安装要求表格（AstrBot、Python、gamedig、
  icmplib），并移除重复的依赖说明。
- 2026-12-21：三语 README 同步最新修改（安装步骤改为三级标题、计划范围说明改为提示块、
  精简目标会话说明）；全局设置表格与通知时机改用界面显示名称，不再使用内部字段代号。
- 2026-12-22：三语 README 同步最新修改（安装说明、全局设置默认值与时间说明、通知逻辑、
  测试与数据说明）；移除 README 中的插件页管理章节。
- 2026-12-22：新增全局与单台服务器的通知语言设置（`notification_language`），占位符内容
  （状态、模式、计划范围、错误等）按所选语言显示；新增 `notification_i18n.py` 复用
  `.astrbot-plugin/i18n` 的文本。
- 2026-12-22：三语 README 补充通知语言设置、占位符语言说明与相关表格行。
- 2026-12-22：三语 README 调整特性列表顺序，将通知语言条目前置并改述为支持按所选语言显示
  占位符内容。
- 2026-12-22：前端 UI 参考 AstrBot 管理面板「配置文件」界面重构：新增左侧分区导航
  （全局设置／通知目标／通知模板／服务器）、配置卡片与 `config-row` 标签／控件布局、
  右下角浮动保存按钮和未保存提示 pill；保存位置相关文案同步更新。
- 2026-12-22：修正配置页顶部工具栏与左侧导航／内容区的左边界对齐；页面字体改用
  AstrBot 面板的 Outfit／Noto Sans 字体栈并载入相同字体样式表。
- 2026-12-22：进一步按 AstrBot「配置文件」与「系统设置」细节调整：卡片／控件圆角、
  Settings 式设置项栅格与分隔线、outlined compact 输入框、inset switch、tonal／text 按钮、
  darkprimary 保存按钮、未保存提示图标、目标会话卡片与嵌套范围容器；行动版导航换行、
  设置项单列铺满，危险色改用 bridge 的 `error` token。
- 2026-12-22：同步三语 README 特性列表：按简体 README 的调整，将通知语言并入
  「你的通知，你来定义」条目，并更新英文与港繁版本。
- 2026-12-25：同步 `astrbot_plugin_schetifer/__init__.py` 与 `pyproject.toml` 的版本号为
  `metadata.yaml` 的 `0.1.1-alpha`，修复版本一致性测试。
- 2026-12-25：新增活动日志功能：`activity_log.py` 在插件数据目录维护 `logs.json`，
  记录启动／停止、设置保存、探测状态变化、通知逐目标结果与异常；新增
  `GET /astrbot_plugin_schetifer/logs` API 与插件页独立的「日志」分区，支持插件整体、
  单台服务器、单个群组／会话及级别筛选，事件文案复用三语 i18n。
- 2026-12-25：控制面板前端改以 AstrBot「系统设置」为布局基准：移除配置文件式顶部工具栏与
  分隔线，改用 940px Settings 页面、1.72rem 页标题、126px／34px 导航与 744px 内容区、
  导航图标与分组分隔线、外置的 section／system-config-group 标题以及
  `settings-list-card` 卡片；语言选择与「重新载入」保留在页标题右侧，行动版控件同一行排列。
- 2026-12-25：日志分区样式对齐 AstrBot「数据与日志」日志页：灰色工作区、可折叠筛选侧栏
  （级别多选、范围单选、服务器／群组下拉、重置）、顶部「过滤器」按钮与搜索、深色等宽终端、
  按级别着色、关键词高亮、时间正序并在底部跟随；行动版侧栏改为覆盖、日志行改为单列。
- 2026-12-26：日志筛选板块移至终端上方并常驻显示；顶部操作区改为搜索、导出与刷新。新增
  导出功能：将当前筛选结果按时间正序导出为 UTF-8 文本文件，包含导出时间、范围、级别、
  搜索词、条数与本地化日志正文。
- 2026-12-26：筛选板块改为默认收起，通过顶部「过滤器」按钮展开／收起；按钮在面板打开或
  范围／级别条件生效时显示 tonal 样式与蓝点，关闭面板保留筛选条件。
- 2026-12-26：单台服务器的自定义通知文案改为始终显示，移除 `<details>` 折叠块；服务器卡片
  增加 16px 底部内边距，修复自定义模板区域下方的留白。
- 2026-12-26：修复保存按钮外观与可见范围：保存 FAB 改为 AstrBot 的 58px、12px 圆角图标
  按钮（移除移动端 16px 偏移，保持 52px，与未保存 pill 分离）；日志等非设置分区隐藏保存
  按钮与未保存提示。通知目标状态标签栏在桌面为 36px 高分段控件、移动端为铺满的 40px 高
  Material segmented control。
- 2026-12-26：发布 `0.1.2-alpha`：将 `metadata.yaml`、`pyproject.toml` 与
  `astrbot_plugin_schetifer/__init__.py` 的版本号同步提升至 `0.1.2-alpha`，并整理中英对照
  更新日志。
