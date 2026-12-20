<p align="right">
  <a href="./README.en.md">English</a> · <a href="./README.md">简体中文</a> · <b>繁體中文</b>
</p>

<h1 align="center">shetifer</h1>
<p align="center"><sup>為 AstrBot 提供伺服器定時重啟通知</sup></p>
<p align="center">一個 AstrBot 插件：只在計劃好的重啟時段內監控伺服器，<br />在伺服器離線時通知選定的群組或會話，並在恢復上線時再次通知。</p>

- 透過**計劃時段**，只有在至少一個啟用的時段生效時才會探測伺服器，計劃之外沒有多餘流量。
- 每台伺服器支援**多個時段**：每個時段將每日起止時間與每天、工作日、週末或指定星期的重複規則組合在一起，並支援跨午夜和 24 小時時段。
- 支援 **Ping 與 GameDig**：可用 ICMP 或 TCP 檢查可達性，或用 GameDig 查詢遊戲伺服器的玩家數、地圖與延遲。
- 設定**連續失敗門檻**後，單次封包遺失不會被當作伺服器重啟；只有連續探測失敗達到門檻才判定離線。
- **每次離線只通知一次**：無論伺服器離線多久，「開始重啟」訊息都不會重複發送。
- 發出重啟通知後會**繼續追蹤恢復**：即使計劃時段已經結束，也會繼續探測，直到伺服器重新回應。
- **狀態可跨重新載入儲存**：失敗計數與已通知的離線狀態會持久化，重新載入插件不會發送重複通知。
- **發現目標會話**：可從 AstrBot 的平台快取與資料庫中選擇廣播目標，並可向 aiocqhttp 重新整理會話列表。
- **訊息模板可編輯**：支援全域模板與個別伺服器覆寫，插件頁會列出可用佔位符。
- 插件頁提供**简体中文、繁體中文與 English** 介面，預設跟隨 AstrBot 的介面語言。

> [!NOTE]
> shetifer 是通知工具，不是行程管理工具。它不會啟動、停止或重啟任何伺服器，只負責報告「你的重啟作業應該處於什麼狀態」。通知只會發送到已選擇的會話，新發現的會話不會被自動選取。

## 安裝

**AstrBot WebUI**

打開 **插件 → 已安裝**，點擊 **安裝插件（+）**，選擇 **從連結安裝**，填入：

```text
https://github.com/mtrlps-community/schetifer
```

AstrBot 會讀取 `metadata.yaml`，並依 `requirements.txt` 安裝所需的 Python 套件。

**手動安裝**

需要 AstrBot 4.30.0 或更新版本、Python 3.12 或更新版本。

```sh
cd AstrBot/data/plugins
git clone https://github.com/mtrlps-community/schetifer astrbot_plugin_schetifer
```

然後在 AstrBot WebUI 中重新載入插件。

**依賴套件**

- `gamedig>=0.10.0`——用於 GameDig 模式查詢遊戲伺服器。
- `icmplib>=3.0.4`——用於 ICMP Ping。依主機權限而定，ICMP Ping 可能需要額外權限；不可使用時請改用 TCP Ping 或 GameDig。

這些依賴已宣告於 `requirements.txt`，由 AstrBot 安裝。

## 使用

插件有兩處設定入口：**AstrBot 插件配置**（全域開關）和標題為 **伺服器與重啟計劃** 的**插件頁**（伺服器、計劃時段、目標會話與模板）。

### 通知目標會話

選擇接收通知的群組或私聊會話，有兩種方式：

- 在 AstrBot 插件配置的「通知目標會話」UMO 選擇器中設定；
- 在插件頁的「廣播目標會話」卡片中勾選，支援搜尋，依平台、會話類型與選取狀態篩選，並支援**全選目前篩選**、**清空選擇**與**重新整理會話列表**。

會話來源包括平台適配器快取、AstrBot 資料庫（唯讀），以及重新整理時向 aiocqhttp 查詢的群組／好友列表。`webchat` 與 `unknown` 平台不會出現在可選項中。**新發現的會話不會被自動勾選**；已儲存但暫時探索不到的 UMO 會以「已儲存但未發現」標籤顯示，便於取消勾選。儲存的是完整 UMO，插件頁與插件配置讀寫同一組欄位。若之後變更 AstrBot 的會話隔離（`unique_session`）設定，請重新選擇。

### 伺服器與計劃時段

在插件頁中新增伺服器。每台伺服器包含：

| 欄位 | 說明 |
| --- | --- |
| 名稱 | 通知中顯示的伺服器名稱。 |
| 啟用 | 是否監控這台伺服器。 |
| 監控模式 | `Ping` 或 `GameDig`。 |
| 主機位址 | 主機名稱或 IP 位址。 |
| 連接埠 | GameDig 與 TCP Ping 必填；ICMP Ping 不使用。 |
| 遊戲類型 | GameDig game id，例如 `minecraft`、`teamfortress2`、`csgo`、`rust`。 |
| Ping 方式 | 監控模式為 `Ping` 時可選 `ICMP` 或 `TCP`。 |
| 計劃範圍 | 一個或多個重啟時段。 |
| 通知模板 | 可選的個別伺服器覆寫模板；留空則使用全域模板。 |

每個計劃範圍包含：

- **開始／結束時間**——設定時區下的 `HH:MM`。包含開始時間，不包含結束時間。
- **頻率**——`daily`（每天）、`weekdays`（工作日，週一至週五）、`weekends`（週末），或使用 `weekly` 並選擇星期。
- **啟用**——未啟用的範圍會被忽略。

結束時間早於開始時間時視為跨午夜；兩者相等（`end == start`）表示 24 小時。跨午夜的時段歸屬於開始的那一天。沒有啟用範圍的伺服器不會觸發任何通知。

### 全域設定

| 設定 | 預設值 | 說明 |
| --- | --- | --- |
| `target_groups` | `[]` | 接收通知的會話 UMO 列表；可在插件配置的 UMO 選擇器或插件頁的「廣播目標會話」中設定。 |
| `timezone` | `Asia/Shanghai` | 用於判斷計劃時段與產生訊息時間的 IANA 時區，例如 `Asia/Shanghai`、`Asia/Hong_Kong`、`Asia/Taipei`。留空則使用主機時區。 |
| `probe_interval` | `10` | 計劃時段生效時，兩次探測之間的間隔（秒）。 |
| `probe_timeout` | `5` | 單次探測的逾時時間（秒）。 |
| `failure_threshold` | `1` | 判定離線所需的連續失敗次數。 |
| `notify_on_down` | `true` | 是否發送「開始重啟」通知。關閉後不會記錄或追蹤離線，因此也不會發送恢復通知。 |
| `notify_on_recovery` | `true` | 在已發送重啟通知後，伺服器恢復上線時是否發送恢復通知。 |
| `down_message` | 內建模板 | 全域「開始重啟」通知模板。 |
| `recovery_message` | 內建模板 | 全域「恢復上線」通知模板。 |

### 通知時機

1. 只有在至少一個啟用的計劃範圍生效時，插件才會每隔 `probe_interval` 秒探測啟用的伺服器。
2. 每次探測失敗會增加該伺服器的連續失敗計數；探測成功會將其歸零。探測錯誤不會影響計數。
3. 在生效的時段內，當連續失敗次數達到 `failure_threshold`，且伺服器尚未被標記為離線時，伺服器即被判定為離線；如果啟用了 `notify_on_down`，會向每個已選目標會話發送一則「開始重啟」通知。每次離線只通知一次。
4. 發出重啟通知後，即使計劃時段結束，插件也會繼續探測該伺服器。下一次探測成功時會發送恢復通知（如果啟用了 `notify_on_recovery`），重設離線狀態，並恢復為只在計劃時段內探測。
5. 尚未發出通知的伺服器不會在計劃時段外被探測。如果伺服器在時段開始前就已經離線，時段開始後的首次失敗探測會正常計入門檻。
6. 探測錯誤——例如未知的 GameDig game id、缺少依賴、ICMP 權限不足等設定或環境問題——不會發送通知，也不會改變離線狀態。

### 通知模板

通知模板可在插件頁的「全域通知模板」卡片或插件配置中修改；個別伺服器可以在伺服器區塊中填寫自己的覆寫模板。個別伺服器的覆寫模板留空時會使用全域模板，全域模板留空時則使用內建預設模板。

內建預設模板，以及 `{status}`、`{mode}`、`{range}`、`{error}` 等佔位符產生的文字目前為簡體中文；如需其他語言，請自訂模板。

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

- **測試探測**使用表單中目前的伺服器值進行探測，不會改變監控狀態。
- **測試重啟通知**／**測試恢復通知**會向已選目標會話發送渲染後的通知。使用前請先儲存伺服器，並且至少選擇一個目標會話。

## 插件頁

插件頁（英文介面中顯示為 **Servers & restart schedules**）用於日常管理：

- **廣播目標會話**——搜尋、篩選、勾選並重新整理目標會話。
- **全域通知模板**——編輯全域的「開始重啟」與「恢復上線」模板。
- **伺服器**——新增、編輯、刪除、啟用或停用伺服器，編輯計劃範圍，測試探測，並發送測試通知。
- **通知模板佔位符**——支援的佔位符參考。
- **全域設定**——唯讀顯示插件配置中的時區、探測、門檻與通知設定。

修改後需點擊 **儲存變更** 才會寫入。頁面自帶語言選擇器（简体中文／繁體中文／English）；在手動選擇之前，它會跟隨 AstrBot WebUI 的語言。

## 資料與狀態

資料保存在 AstrBot 插件資料目錄，而不是插件原始碼目錄：

- `data/plugin_data/astrbot_plugin_schetifer/servers.json`——伺服器與計劃範圍。
- `data/plugin_data/astrbot_plugin_schetifer/state.json`——連續失敗次數、已通知的離線與最近探測結果。

狀態檔案是重新載入插件不重複通知的關鍵。刪除 `state.json` 會清空失敗計數與離線狀態。如果資料檔案無法解析，插件會將其改名為 `.corrupt-<timestamp>` 備份後，以空資料啟動。

## 開發

核心邏輯位於 `astrbot_plugin_schetifer/`，不匯入 AstrBot，因此測試無需啟動 AstrBot 實例。前端沒有建置步驟。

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

## 致謝

- GameDig 模式使用 `gamedig` Python 套件；ICMP Ping 使用 `icmplib`。
- 本專案是為 [AstrBot](https://github.com/AstrBotDevs/AstrBot) 開發的插件。

> Made with ❤️ by [**Let's Play Community Team**](https://github.com/mtrlps-community) | [Website](https://www.lpsguide.cn/) · [Status](https://status.lpsguide.cn/)
> <br>Licensed under [MIT LICENSE](LICENSE).
