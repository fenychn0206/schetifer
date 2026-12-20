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
2. 網路請求一律使用非同步函式庫（`aiohttp`、`httpx` 等），**不要用 `requests`**。
3. 插件的持久化資料一律放在 AstrBot 的 plugin data 目錄
   （`data/plugin_data/astrbot_plugin_schetifer/`），不要寫進插件原始碼目錄。
4. 不要讓單一伺服器的錯誤拖垮整個監控循環；所有網路／查詢例外都要捕捉並記日誌。
5. 完成一個可獨立驗證的小部分就 `git commit` 一次，訊息使用 Conventional Commits
   （`feat:`、`fix:`、`test:`、`docs:`、`chore:`、`refactor:`）。
6. 提交前執行格式化與測試（見下方「開發指令」），不要提交未格式化或不通過測試的程式碼。
7. UI 與預設文案使用繁體中文；程式碼註解可用繁體中文或英文。

## 目錄結構

```text
.
├─ AGENTS.md
├─ LICENSE
├─ README.md                  # 暫時不要修改
├─ metadata.yaml              # AstrBot 插件元資料
├─ requirements.txt           # 第三方 Python 依賴
├─ pyproject.toml             # ruff / pytest 開發設定（不影響 AstrBot 加载）
├─ config.schema.json         # AstrBot WebUI 插件配置表單
├─ main.py                    # AstrBot 插件入口（Star 子類別）
├─ astrbot_plugin_schetifer/  # 可測試的核心邏輯（不依賴 AstrBot）
│  ├─ __init__.py
│  ├─ models.py
│  ├─ schedule.py
│  ├─ monitor.py
│  ├─ messages.py
│  └─ ...
├─ views/                     # 插件頁面（伺服器與計劃管理）
│  └─ servers/
│     ├─ index.html
│     ├─ app.js
│     └─ style.css
└─ tests/                     # pytest 測試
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

## 功能設計（目前版本）

### 設定來源

- **群組／會話**：AstrBot 插件配置表單（`config.schema.json` 的 `target_groups`，UMO 多選）。
- **全域設定**（時區、探測逾時、連續失敗門檻、通知文案模板等）：插件配置表單。
- **伺服器與計劃範圍**：插件頁面「伺服器與重啟計劃」管理，存於
  `data/plugin_data/astrbot_plugin_schetifer/servers.json`。

### 計劃範圍與頻率

- 每個伺服器可新增**多個計劃範圍**；每個範圍包含：
  - `start` / `end`：當日開始與結束時間（`HH:MM`）。`end <= start` 視為跨午夜，
    `end == start` 視為 24 小時。
  - `frequency`（頻率）：`daily`（每天）、`weekdays`（工作日，週一至週五）、
    `weekends`（週末）、`weekly`（每週，使用 `days` 勾選星期）。
- 只有在**任一啟用的計劃範圍生效中**時，才會因「伺服器離線」發送重啟通知。
- 探測間隔與連續失敗門檻是全域設定（`probe_interval` 秒、`failure_threshold` 次）。
  只有連續失敗達門檻才判定為離線，避免一次網路抖動就誤報。

### 通知時機與去重

- 計劃時段內，伺服器由「正常」轉為「離線」：發送「開始重啟」通知，每次宕機只發一次。
- 已發送過「開始重啟」的伺服器，即使計劃時段結束仍會繼續探測；一旦恢復上線，
  發送「恢復」通知並重置狀態。
- 由於要偵測恢復，**只發送過重啟通知的伺服器**才會在計劃時段外繼續探測。
- 狀態（連續失敗次數、是否已通知本次宕機）會保存到
  `data/plugin_data/astrbot_plugin_schetifer/state.json`，插件重載後不會重複通知。
- 如果在計劃時段開始前伺服器已經離線，連續失敗達門檻後仍會通知（此時視為本次宕機
  在計劃時段內被發現），文案為「開始重啟／維護」；這符合「處於計劃時間且宕機即通知」。

### 監控模式

- `ping`：對 `host` 做連通性探測。可選 `tcp`（連線 `host:port`）或 `icmp`（icmplib）。
- `gamedig`：使用 `gamedig`（Rust GameDig 的 Python 綁定）查詢遊戲伺服器，
  需要 `host`、`port` 與 `game`（GameDig game id，例如 `minecraft`、`tf2`）。

### 通知內容

- 發送到 `target_groups` 內所有已設定的 UMO。
- 通知文案可在配置表單自訂（支援 `{server}`、`{time}`、`{status}` 等佔位符）；
  也可在伺服器頁面為個別伺服器覆寫。

## 開發指令

使用專案虛擬環境或系統 Python（需 Python >= 3.12；本插件依賴 `gamedig`）：

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install ruff pytest pytest-asyncio
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
```

目前還沒有測試時，`pytest` 會以 exit code 5 結束；新增測試後應全數通過。

## 變更紀錄（給接手的 Agent）

- 2026-12-20：建立插件骨架、`AGENTS.md`、依賴與工具設定。
- 2026-12-20：確認需求語意：範圍＝每日起止時間；頻率＝每天／每週／工作日等重複規則；
  宕機時通知「開始重啟」，恢復時通知「恢復」，每次宕機只通知一次。
