# AGENTS.md

本檔說明本倉庫的開發約定，供協作者與 AI Agent 快速上手。修改功能前請先讀完本檔。

## 專案定位

`schetifer` 是一個 AstrBot 插件：在設定好的計劃時段內監控伺服器（Ping 或 GameDig），
伺服器在那段時間內無法連線時，透過 AstrBot 向指定群組／會話發送可自訂內容的通知。

- 插件名稱（`metadata.yaml` 的 `name`）：`astrbot_plugin_schetifer`
- 目標 AstrBot 版本：`>=4.30.0`（會使用 `astrbot.api.web` 與插件頁面 Views）
- 開發分支：`dev`
- 參考文件：<https://docs.astrbot.app/dev/star/plugin-new.html>

## 硬性規則

1. **先不要修改 `README.md`**，除非需求方明確要求；文件進度請寫在本檔。
2. 網絡請求一律使用非同步程式庫（`aiohttp`、`httpx` 等），**不要用 `requests`**。
3. 插件的持久化資料一律放在 AstrBot 的 plugin data 目錄
   （`data/plugin_data/astrbot_plugin_schetifer/`），不要寫進插件原始碼目錄。
4. 不要讓單一伺服器的錯誤拖垮整個監控循環；所有網絡／查詢例外都要捕捉並記日誌。
5. 完成一個可獨立驗證的小部分就 `git commit` 一次，訊息使用 Conventional Commits
   （`feat:`、`fix:`、`test:`、`docs:`、`chore:`、`refactor:`）。
6. 提交前執行格式化與測試（見下方「開發指令」），不要提交未格式化或不通過測試的程式碼。
7. 預設文案（`metadata.yaml`、`config.schema.json`、通知模板、後端訊息、頁面靜態 fallback）
   使用簡體中文；英文與繁體中文由 `.astrbot-plugin/i18n/` 提供。程式碼註解可用繁體中文或英文。

## 目錄結構

```text
.
├─ AGENTS.md
├─ LICENSE
├─ README.md                  # 簡體中文 README（預設）
├─ README.en.md               # 英文 README
├─ README.zh-TW.md            # 繁體中文 README
├─ metadata.yaml              # AstrBot 插件元資料
├─ requirements.txt           # 第三方 Python 依賴
├─ pyproject.toml             # ruff / pytest 開發設定（不影響 AstrBot 加载）
├─ config.schema.json         # AstrBot WebUI 插件配置表單
├─ logo.png                   # 插件市場／插件頁 Logo（256×256）
├─ main.py                    # AstrBot 插件入口（Star 子類別）
├─ .astrbot-plugin/i18n/      # zh-CN.json / zh-TW.json / en-US.json（metadata、config、views）
├─ astrbot_plugin_schetifer/  # 可測試的核心邏輯（不依賴 AstrBot）
│  ├─ __init__.py
│  ├─ models.py               # 伺服器 / 計劃範圍資料模型與驗證
│  ├─ settings.py             # 插件配置表單 → Settings
│  ├─ schedule.py             # 計劃時段判斷
│  ├─ monitor.py              # TCP / ICMP / GameDig 探測
│  ├─ engine.py               # 探測結果 → 通知事件（狀態機）
│  ├─ messages.py             # 通知文案渲染與佔位符
│  ├─ session_directory.py    # 目標會話探索（平台快取／AstrBot DB／aiocqhttp）
│  └─ store.py                # servers.json / state.json 持久化
├─ views/                     # 插件頁面（伺服器、目標會話與全局模板管理）
│  └─ servers/
│     ├─ index.html
│     ├─ app.js
│     ├─ style.css
│     └─ icon.svg
└─ tests/                     # pytest 測試（核心模組＋以 stub 測試 main.py）
```

## AstrBot 介面備忘

- 插件進入點：插件根目錄的 `main.py`，載入時提供 `Star` 子類別，建構子接受
  `(context: Context, config: AstrBotConfig)`。
- 主動發送訊息：`await self.context.send_message(unified_msg_origin, message_chain)`。
  目標是 `unified_msg_origin`（UMO），可由 `event.unified_msg_origin` 取得。
- 配置表單：`config.schema.json`；`_special: "umo"` 的 `list` 欄位會渲染 AstrBot 內建的會話／群組選擇器，
  儲存完整的 UMO 列表。
- 插件頁面：`metadata.yaml` 的 `views` 宣告、`views/<name>/index.html` 進入點；
  前端用 `window.AstrBotPluginView` bridge 呼叫後端 Web API；後端用
  `context.register_web_api("/astrbot_plugin_schetifer/...", handler, ["GET"], "說明")` 註冊。
  後端 handler 從 `astrbot.api.web` 取得 `request`、`json_response`、`error_response` 等。
- 資料目錄：`from astrbot.api.util import get_astrbot_plugin_data_path`
  （v4.30.0 之前是 `astrbot.core.utils.astrbot_path`，本插件不支援舊路徑）。
- AstrBot 版本：`from astrbot.api.util import get_astrbot_version`。
- 目標會話探索：`SessionDirectory`（`astrbot_plugin_schetifer/session_directory.py`）會合併
  平台 adapter 的 `_session_scene` 快取、AstrBot DB（`conversations_v3`／舊 `conversations`、
  `umo_senders`、`umo_aliases`）與（按下刷新時）aiocqhttp 的群組／好友列表；全程唯讀。
  `webchat` 與 `unknown` 平台不列入可選會話。
- 插件國際化：`.astrbot-plugin/i18n/<locale>.json`，結構為 `metadata`、`config`、`views`；
  插件頁面用自己的 `t()` 讀取 `bridge.ready()` 提供的 `context.i18n`，並提供頁面內建語言選擇器
  （簡體中文／繁體中文／English），因此即使 AstrBot WebUI 目前沒有繁體中文 locale，也能切換繁體中文。
  AstrBot WebUI 切換語言時，頁面會跟隨新的 locale（並清除頁面內手動選擇）。

## 功能設計（目前版本）

### 設定來源

- **廣播目標會話**（`target_groups`）：可在插件頁的「廣播目標會話」卡片勾選，也可在
  AstrBot 插件配置表單的 UMO 選擇器設定；兩者讀寫同一個配置欄位。頁面按「保存更改」時
  會呼叫 `AstrBotConfig.save_config()` 寫回配置，並立即更新記憶體中的 `Settings`。
  因為儲存的是完整 UMO，若日後更改 AstrBot 的會話隔離（`unique_session`）設定，需重新選擇。
- **全域設定**（時區、探測逾時、連續失敗門檻、通知開關）：插件配置表單。
- **全局通知模板**（`down_message`、`recovery_message`）：可在插件頁的「全局通知模板」卡片編輯，
  也可在插件配置表單編輯；留空會回退到預設模板。
- **伺服器與計劃範圍**：插件頁面「伺服器重啟通知設定」管理，存於
  `data/plugin_data/astrbot_plugin_schetifer/servers.json`。

### 廣播目標會話

- 插件頁的「廣播目標會話」卡片列出可接收通知的會話，支援搜尋（群名／會話 ID／UMO）、
  平台篩選、場景篩選（群組聊天／私人聊天）、狀態篩選（全部／已選／未選）、全選目前篩選、清空選擇
  與「刷新會話列表」。
- 會話來源（參考 `astrbot_plugin_broadcast`，MIT，TonyV2Intl）：
  1. 平台 adapter 記憶體中的 `_session_scene`（群組聊天／私人聊天快取）；
  2. AstrBot DB 中已知 UMO（`conversations_v3`、舊 `conversations`、`umo_senders`、
     `umo_aliases`；`umo_aliases` 提供顯示名稱）；
  3. 按下「刷新會話列表」時，額外向 aiocqhttp 查詢 `get_group_list`／`get_friend_list`。
- **新發現的會話不會自動勾選**（與參考插件不同，避免在未確認的情況下把通知發到新群組）；
  用戶需自行勾選並按頁面頂部的「保存更改」。
- 已保存但目前探索不到的 UMO 會以虛線列、黃色「已保存但未發現」標籤顯示在最上方，可取消勾選。
- 後端端點：`GET /astrbot_plugin_schetifer/sessions`（不遠端查詢）與
  `POST /astrbot_plugin_schetifer/sessions/refresh`（可選 `{"refresh": true}`）。
- 頁面保存端點仍是 `POST /astrbot_plugin_schetifer/servers`，但請求可一併帶上
  `target_umos` 與 `templates`（`down_message`、`recovery_message`）；只有變更的欄位才會寫入配置。

### 語言與 UI

- `metadata.yaml`、`config.schema.json` 的預設文案為簡體中文；`zh-TW`、`en-US` 由 i18n 覆蓋。
- 頁面所有固定文案、按鈕、錯誤提示與狀態標籤都走 i18n；後端 Probe 錯誤以穩定 `error_code`
  傳回，頁面再依目前語言顯示，避免英文介面出現中文錯誤訊息。後端仍保留簡體 `error` 文字供
  通知模板與日誌使用。
- 視覺風格採用 Material 改版前的自訂樣式（已依需求還原）：使用 AstrBot bridge 注入的顏色
  token、細邊框、8–10px 控制項／卡片圓角、14px 面板圓角、舊版按鈕與輸入框、原生 checkbox
  切換與星期勾選，以及 inline SVG 圖示。新增的「廣播目標會話」與「全局通知模板」沿用同一
  套視覺語言；深色模式以 `html[data-theme="dark"]` 調整狀態色。
- 主題色統一由 `--primary: var(--astrbot-color-primary, #3c96ca)` 提供（fallback 與預設
  AstrBot PurpleTheme、插件 Logo 一致）；`--info` 也由 `--primary` 派生，不再使用額外的藍色。
  成功／警告／危險等語意狀態色保持獨立。
- 圖示統一 16px、與按鈕文字間距一致；中性按鈕圖示使用主題色，主要按鈕用 `on-primary`，
  危險按鈕用危險色。測試探測／測試重啟通知／全選改用 wifi／bell／done_all 圖示。

### 計劃範圍與頻率

- 每個伺服器可新增**多個計劃範圍**；每個範圍包含：
  - `start` / `end`：當日開始與結束時間（`HH:MM`）。`end <= start` 視為跨午夜，
    `end == start` 視為 24 小時。
  - `frequency`（頻率）：`daily`（每天）、`weekdays`（工作日，星期一至星期五）、
    `weekends`（週末）、`weekly`（每星期，使用 `days` 勾選星期）。
- 只有在**任一啟用的計劃範圍生效中**時，才會因「伺服器離線」發送重啟通知。
- 探測間隔與連續失敗門檻是全域設定（`probe_interval` 秒、`failure_threshold` 次）。
  只有連續失敗達門檻才判定為離線，避免一次網絡抖動就誤報。

### 通知時機與去重

- 計劃時段內，連續探測失敗達門檻後判定為離線：發送「開始重啟」通知，每次宕機只發一次。
- 已發送過「開始重啟」的伺服器，即使計劃時段結束仍會繼續探測；一旦恢復上線，
  發送「恢復」通知並重置狀態。
- 由於要偵測恢復，**只發送過重啟通知的伺服器**才會在計劃時段外繼續探測。
- 狀態（連續失敗次數、是否已通知本次宕機）會保存到
  `data/plugin_data/astrbot_plugin_schetifer/state.json`，插件重載後不會重複通知。
- 由於計劃時段外不探測（除非正在等待恢復），若伺服器在計劃時段開始前就離線，
  會在時段開始後第一次判定離線時發送通知；這符合「處於計劃時間且宕機即通知」。
- 計劃時段外不會對正常伺服器做任何網絡探測。

### 監控模式

- `ping`：對 `host` 做連通性探測。可選 `tcp`（連線 `host:port`）或 `icmp`（icmplib）。
- `gamedig`：使用 `gamedig`（Rust GameDig 的 Python 綁定）查詢遊戲伺服器，
  需要 `host`、`port` 與 `game`（GameDig game id，例如 `minecraft`、`teamfortress2`、
  `csgo`、`rust`）。查詢失敗視為離線；未知 game id 等設定錯誤視為 `error`，不會發送通知。
  注意：Python 綁定的 `address` 必須是 IP 位址，`monitor.py` 會先用非同步 DNS
  （透過執行緒呼叫 `socket.getaddrinfo`）解析主機名稱再查詢。

### 通知內容

- 發送到 `target_groups` 內所有已設定的 UMO（群組或私人聊天會話）。
- 全域通知文案可在插件頁的「全局通知模板」或配置表單自訂（支援 `{server}`、`{time}`、
  `{status}` 等佔位符）；也可在伺服器頁面為個別伺服器覆寫。

## 開發指令

使用專案虛擬環境或系統 Python（需 Python >= 3.12；本插件依賴 `gamedig`）：

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install ruff pytest pytest-asyncio
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
node --check views/servers/app.js   # 前端語法檢查（需要 Node.js）
```

- 目前測試涵蓋：資料模型／驗證、計劃時段（含跨午夜）、探測結果分類（TCP / ICMP /
  GameDig 以 monkeypatch 模擬）、通知文案、狀態機、持久化、目標會話探索（adapter 快取、DB、
  aiocqhttp 刷新）、i18n 檔案的 key／placeholder 一致性與頁面使用到的 i18n key，以及用 stub
  取代 AstrBot 的 `main.py` 整合測試（含背景監控迴圈、全域模板／目標會話保存與 Web API）。
- 前端不依賴建置工具；修改 `views/servers/app.js` 後請至少執行 `node --check`。
- 提交前請確認 `git status` 沒有意外修改 `README.md`。
- 已用 AstrBot 4.30.5 的 `PluginManager` 實際載入與重載插件（設定表單預設值、Views 解析、
  Web API 註冊、舊實例 terminate）；另以真實 AstrBot DB 驗證目標會話探索（`conversations_v3`、
  `umo_senders`、`umo_aliases`）、aiocqhttp 刷新與頁面保存 `target_groups`／模板會寫入配置檔。
  核心與頁面邏輯另有自動化測試。
- 插件頁面的確認視窗使用自製 overlay，不依賴 `window.confirm`／`<dialog>.showModal`，
  因為插件 iframe 的 sandbox 沒有 `allow-modals`。

## 變更紀錄（給接手的 Agent）

- 2026-12-20：建立插件骨架、`AGENTS.md`、依賴與工具設定。
- 2026-12-20：確認需求語意：範圍＝每日起止時間；頻率＝每天／每星期／工作日等重複規則；
  宕機時通知「開始重啟」，恢復時通知「恢復」，每次宕機只通知一次。
- 2026-12-20：完成核心監控／通知邏輯、AstrBot 入口與插件配置表單。
- 2026-12-20：完成插件頁面「伺服器與重啟計劃」（每個伺服器一區、可新增多個範圍、
  Ping/GameDig 模式切換、測試探測與測試通知）。
- 2026-12-20：補齊 pytest 測試；README.md 仍未修改。
- 2026-12-20：修正 GameDig 主機名稱解析、GameDig 重試次數、系統時區空值與
  非整數連接埠驗證；插件頁面改為 sandbox-safe 確認視窗。
- 2026-12-20：新增簡體中文（預設）／繁體中文／英文 i18n；頁面加入語言選擇器與完整翻譯。
- 2026-12-20：後端探測錯誤加入 error_code 並在頁面本地化；UI 改為 Material Design／AstrBot 風格。
- 2026-12-20：Logo 改為白底無邊框、藍色鈴鐺＋右下角時鐘徽章（純色前景，`logo.png` 與 `views/servers/icon.svg`）。
- 2026-12-20：插件頁新增「廣播目標會話」與可編輯的「全局通知模板」；新增目標會話探索與
  `/sessions`、`/sessions/refresh` API，保存時同步寫回 AstrBot 插件配置。
- 2026-12-20：插件頁 UI 還原為 Material 改版前的自訂樣式（細邊框、舊版按鈕與原生 checkbox），
  新功能區塊沿用同一視覺語言；深色模式仍以 AstrBot tokens 搭配狀態色覆寫。
- 2026-12-20：統一頁面主題色（全部藍色強調改用 `--primary`，與 AstrBot 主題色及 Logo 一致）；
  整理圖示（統一尺寸與顏色、語言圖示整合進選擇器、改用 wifi／bell／done_all 等語意圖示）。
- 2026-12-20：新增簡體中文（預設）、英文與繁體中文 README（參考 hikyaku README 格式）。
- 2026-12-20：倉庫轉移至 <https://github.com/fenychn0206/schetifer>，同步更新 git remote、
  `metadata.yaml` 的 `author`／`repo` 與三語 README 的安裝、clone 連結及頁尾致謝。
- 2026-12-20：下拉選單改用統一自訂箭頭，並移除語言選擇器旁的可見「語言」文字。
- 2026-12-20：插件頁／側邊欄標題改為「伺服器重啟通知設定」（服务器重启通知配置／
  Server restart notification settings），三語 README 同步。
- 2026-12-20：三語 README 移除「致謝」／Credits 章節。
- 2026-12-20：README 預設語言改為英文：`README.md` 改為英文，原簡體中文內容移至
  `README.zh-CN.md`，移除 `README.en.md`，三語 README 的語言切換連結同步更新。
- 2026-12-21：README 預設語言改回簡體中文：`README.md` 還原為簡體中文，恢復
  `README.en.md`，移除 `README.zh-CN.md`，三語 README 的語言切換連結同步更新。
- 2026-12-21：繁體中文文件與介面（`README.zh-TW.md`、`.astrbot-plugin/i18n/zh-TW.json`、
  本檔）改用港式繁體中文用語（例如網絡、用戶、星期一、每星期、群組聊天／私人聊天、傳回）；
  locale key 維持 `zh-TW` 以相容 AstrBot。
- 2026-12-21：三語 README 底部作者資訊更新為 Frederick Chen，並加入 Blog、Portfolio、
  Twitter 與 Sponsor（Afdian）連結。
