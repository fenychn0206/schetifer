<p align="right">
  <a href="./README.en.md">English</a> · <a href="./README.md">简体中文</a> · <b>繁體中文</b>
</p>

<h1 align="center">shetifer</h1>
<p align="center">適用於伺服器的計劃重啟作業 AstrBot 訊息提示工具</p>

## 特性

- **支援多時段**：每一個時段均支援獨立設定起止時間和指定星期，支援跨日。
- **支援兩種檢測方式**：可使用 ICMP 或 TCP Ping 檢查連通性，也可使用 GameDig 模式查詢遊戲伺服器的狀態。
- **開始結束雨露均沾**：在設定的時段內，無論是開始重啟作業／服務恢復，都會發送通知。
- **快捷會話選擇**：可從 AstrBot 的平台快取與資料庫中選擇廣播目標，並可向 aiocqhttp 重新整理會話列表。
- **通知語言可切換**：可分別設定全域與個別伺服器的通知語言，佔位符內容支援按所選語言顯示。
- **你的通知，由你定義**：支援通知模板自訂，提供豐富的佔位符可供選擇。

## 安裝

支援使用 AstrBot WebUI 安裝或手動使用命令列安裝，安裝前請確保滿足以下要求。

| 項目 | 要求 | 說明 |
| --- | --- | --- |
| AstrBot | >= 4.30.0 | 執行環境 |
| Python | >= 3.12 | 執行環境 |
| gamedig | >= 0.10.0 | 用於 GameDig 模式查詢遊戲伺服器 |
| icmplib | >= 3.0.4 | 用於 ICMP Ping；可能需要主機權限，不可用時請改用 TCP Ping 或 GameDig |

Python 依賴已宣告於 `requirements.txt`，由 AstrBot 安裝。

### AstrBot WebUI

打開 **插件 → 已安裝**，點擊 **安裝插件（+）**，選擇 **從連結安裝**，填入：

```text
https://github.com/fenychn0206/schetifer
```

AstrBot 會讀取 `metadata.yaml`，並依 `requirements.txt` 安裝所需的 Python 套件。

### 手動安裝

```sh
cd AstrBot/data/plugins
git clone https://github.com/fenychn0206/schetifer astrbot_plugin_schetifer
```

然後在 AstrBot WebUI 中重新載入插件。

## 使用

安裝完成後，AstrBot 側邊欄會出現「伺服器重啟通知設定」分頁，開啟後即可一站式完成所有設定。

### 通知目標會話

在插件頁的「廣播目標會話」卡片中勾選要接收通知的群組或私人聊天會話，支援搜尋，依平台、會話類型與選取狀態篩選，並支援**全選目前篩選**、**清空選擇**與**重新整理會話列表**。

會話來源包括平台適配器快取、AstrBot 資料庫（唯讀），以及重新整理時向 aiocqhttp 查詢的群組／好友列表。

### 伺服器與計劃時段

在插件頁中新增伺服器。每台伺服器包含：

| 設定項 | 說明 |
| --- | --- |
| 名稱 | 通知中顯示的伺服器名稱。 |
| 啟用 | 是否監控這台伺服器。 |
| 監控模式 | `Ping` 或 `GameDig`。 |
| 主機位址 | 主機名稱或 IP 位址。 |
| 連接埠 | GameDig 與 TCP Ping 必填；ICMP Ping 不使用。 |
| 遊戲類型 | GameDig game id，例如 `minecraft`、`teamfortress2`、`csgo`、`rust`。 |
| Ping 方式 | 監控模式為 `Ping` 時可選 `ICMP` 或 `TCP`。 |
| 計劃範圍 | 一個或多個計劃重啟時段。 |
| 通知模板 | 可選，留空則使用全域模板。 |
| 通知語言 | 佔位符內容的顯示語言；選擇「跟隨全域設定」時使用全域設定。 |

每個計劃範圍包含：

- **開始／結束時間**：設定時區下的 `HH:MM`。包含開始時間，不包含結束時間。
- **頻率**：`daily`（每天）、`weekdays`（工作日，星期一至星期五）、`weekends`（週末），或使用 `weekly` 並選擇星期。

> [!TIP]
> 若結束時間早於開始時間，視為跨午夜；兩者相等（`end == start`）表示 24 小時。跨午夜的時段歸屬於開始的那一天。若該範圍設定沒有被啟用，則不會在該時段進行監測和通知。

### 全域設定

以下設定均在插件頁的「全域設定」區塊編輯，並與其他全域設定一起儲存在插件資料目錄的 `settings.json` 中。

| 設定項 | 預設值 | 說明 |
| --- | --- | --- |
| 廣播目標會話 | N/A | 接收通知的會話；在插件頁的「廣播目標會話」中設定。 |
| 時區 | `Asia/Shanghai` | 用於判斷計劃時段與廣播時間的 IANA 時區，例如 `Asia/Shanghai`、`Asia/Hong_Kong`、`Asia/Taipei`。留空則使用主機時區。 |
| 通知語言 | 简体中文 | 通知模板中佔位符內容（狀態、模式、計劃範圍、錯誤等）的顯示語言；模板文字本身不會被翻譯。 |
| 探測間隔（秒） | `10` | 計劃時段生效時，兩次探測之間的間隔。 |
| 單次探測逾時（秒） | `5` | 單次探測最多等待的時間。 |
| 連續失敗幾次才判定離線 | `1` | 判定離線所需的連續失敗次數。 |
| 發送「開始重啟」通知 | 開啟 | 是否發送「開始重啟」通知。關閉後不會記錄或追蹤離線，因此也不會發送恢復通知。 |
| 發送「恢復上線」通知 | 開啟 | 在已發送重啟通知後，伺服器恢復上線時是否發送恢復通知。 |
| 「開始重啟」通知模板 | 詳見控制面板 | 全域「開始重啟」通知模板。 |
| 「恢復上線」通知模板 | 詳見控制面板 | 全域「恢復上線」通知模板。 |

### 通知邏輯

1. 只有在至少一個啟用的計劃範圍生效時，插件才會按照設定探測啟用的伺服器。
2. 每次探測失敗會增加該伺服器的連續失敗計數；探測成功會將其歸零。探測錯誤不會影響計數。
3. 在生效的時段內，當連續失敗次數達到**連續失敗幾次才判定離線**的設定，且伺服器尚未被標記為離線時，伺服器即被判定為離線（即重啟作業開始）；如果啟用了**發送「開始重啟」通知**，會向每個已選目標會話發送一則「開始重啟」通知。
4. 發出重啟通知後，即使計劃時段結束，插件也會繼續探測該伺服器。下一次探測成功時會發送恢復通知（如果啟用了**發送「恢復上線」通知**），重設離線狀態，並恢復為只在計劃時段內探測。
5. 尚未發出通知的伺服器不會在計劃時段外被探測。如果伺服器在時段開始前就已經離線，時段開始後的首次失敗探測會正常計入門檻。
6. 由於非伺服器因素導致的探測錯誤（例如未知的 GameDig game id、缺少依賴、ICMP 權限不足等設定或環境問題）不會發送通知，也不會改變離線狀態。

### 通知模板

通知模板可在插件頁的「全域通知模板」卡片中修改；個別伺服器可以在伺服器區塊中填寫自己的覆寫模板。個別伺服器的覆寫模板留空時會使用全域模板，全域模板留空時則使用內建預設模板。

內建預設模板的正文仍為簡體中文；`{status}`、`{mode}`、`{range}`、`{error}` 等佔位符產生的內容會按通知語言設定顯示（全域或個別伺服器）。如需其他語言的模板正文，請自訂模板。

| 佔位符 | 值 |
| --- | --- |
| `{server}` | 伺服器名稱；未命名時使用主機位址。 |
| `{time}` | 設定時區下的時間（`YYYY-MM-DD HH:MM:SS`）。 |
| `{date}` | 日期（`YYYY-MM-DD`）。 |
| `{clock}` | 時間（`HH:MM:SS`）。 |
| `{range}` | 目前生效的計劃範圍描述。 |
| `{mode}` | 監控模式；GameDig 模式包含遊戲類型。 |
| `{host}` | 主機名稱或 IP 位址。 |
| `{port}` | 連接埠；未設定時為空。 |
| `{status}` | 狀態列：離線或錯誤原因，或在線時的玩家數、地圖與延遲等資訊。 |
| `{players}`、`{max_players}` | 玩家數，探測返回時可用。 |
| `{map}` | 地圖名稱，探測返回時可用。 |
| `{latency}` | 探測延遲，可用時顯示。 |
| `{error}` | 探測錯誤文字，存在時顯示。 |

未知佔位符會渲染為空字串。模板格式有誤時，會回退到對應事件的內建預設模板。

### 測試

- **測試探測**：使用表單中目前的伺服器值進行探測，不會改變監控狀態。
- **測試重啟通知**/**測試恢復通知**：會向已選目標會話發送渲染後的通知。使用前請先儲存伺服器，並且至少選擇一個目標會話。

## 資料與狀態

資料保存在 AstrBot 插件資料目錄，而不是插件原始碼目錄：

- `data/plugin_data/astrbot_plugin_schetifer/servers.json`——伺服器與計劃範圍。
- `data/plugin_data/astrbot_plugin_schetifer/state.json`——最近探測資料。
- `data/plugin_data/astrbot_plugin_schetifer/settings.json`——全域設定。

狀態檔案是重新載入插件不重複通知的關鍵。刪除 `state.json` 會清空失敗計數與離線狀態。如果資料檔案無法解析，插件會將其改名為 `.corrupt-<timestamp>` 備份後，以空資料啟動。

## 開發

插件核心邏輯位於 `astrbot_plugin_schetifer/`，不需匯入 AstrBot，因此測試無需啟動 AstrBot 實例。前端沒有建置步驟。

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install ruff pytest pytest-asyncio
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
node --check views/servers/app.js
```

更多開發約定見 [AGENTS.md](AGENTS.md)。

> Made with ❤️ by **Frederick Chen** ([@fenychn0206](https://github.com/fenychn0206)) | [Blog](https://www.ooowl.net) · [Portfolio](https://im.ooowl.net) · [Twitter](https://x.com/fenychn0206) · [Sponsor(Afdian)](https://afdian.com/a/fenychn0206)
> <br>Licensed under [MIT LICENSE](LICENSE).
