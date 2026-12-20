const bridge = window.AstrBotPluginView;

const FALLBACK_WEEKDAYS = [
  { value: 0, label: "週一" },
  { value: 1, label: "週二" },
  { value: 2, label: "週三" },
  { value: 3, label: "週四" },
  { value: 4, label: "週五" },
  { value: 5, label: "週六" },
  { value: 6, label: "週日" },
];

const FALLBACK_FREQUENCIES = [
  { value: "daily", label: "每天" },
  { value: "weekdays", label: "工作日" },
  { value: "weekends", label: "週末" },
  { value: "weekly", label: "每週" },
];

const FALLBACK_MODES = [
  { value: "ping", label: "Ping" },
  { value: "gamedig", label: "GameDig" },
];

const FALLBACK_PING_PROTOCOLS = [
  { value: "icmp", label: "ICMP Ping" },
  { value: "tcp", label: "TCP 端口探測" },
];

const FALLBACK_PLACEHOLDERS = [
  "server",
  "time",
  "date",
  "clock",
  "range",
  "mode",
  "host",
  "port",
  "status",
  "players",
  "max_players",
  "map",
  "latency",
  "error",
];

const FALLBACK_GAMES = [
  { value: "minecraft", label: "Minecraft (Java)" },
  { value: "minecraftbedrock", label: "Minecraft (Bedrock)" },
  { value: "teamfortress2", label: "Team Fortress 2" },
  { value: "csgo", label: "Counter-Strike: Global Offensive" },
  { value: "counterstrike2", label: "Counter-Strike 2" },
  { value: "rust", label: "Rust" },
  { value: "valheim", label: "Valheim" },
  { value: "projectzomboid", label: "Project Zomboid" },
];

const state = {
  servers: [],
  statuses: {},
  settings: {},
  meta: {},
  savedIds: new Set(),
  dirty: false,
  loading: true,
  saving: false,
  loadError: "",
};

let els = {};
let noticeTimer = null;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") {
      node.className = value;
      continue;
    }
    if (key === "text") {
      node.textContent = value;
      continue;
    }
    if (key === "dataset") {
      Object.assign(node.dataset, value);
      continue;
    }
    if (key === "value") {
      node.value = value;
      continue;
    }
    if (key === "checked" || key === "disabled" || key === "selected" || key === "hidden") {
      node[key] = Boolean(value);
      continue;
    }
    if (key.startsWith("on") && typeof value === "function") {
      node.addEventListener(key.slice(2).toLowerCase(), value);
      continue;
    }
    if (value === true) {
      node.setAttribute(key, "");
    } else {
      node.setAttribute(key, String(value));
    }
  }
  appendChildren(node, children);
  return node;
}

function appendChildren(node, children) {
  for (const child of children) {
    if (child === null || child === undefined || child === false) continue;
    if (Array.isArray(child)) {
      appendChildren(node, child);
      continue;
    }
    if (child instanceof Node) {
      node.appendChild(child);
    } else {
      node.appendChild(document.createTextNode(String(child)));
    }
  }
}

function makeId(prefix) {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

function errorMessage(error) {
  if (error instanceof Error) return error.message;
  if (error && typeof error === "object" && "message" in error) {
    return String(error.message);
  }
  return String(error);
}

function cacheElements() {
  els = {
    dirtyIndicator: document.getElementById("dirty-indicator"),
    reloadButton: document.getElementById("reload-button"),
    saveButton: document.getElementById("save-button"),
    notice: document.getElementById("notice"),
    settingsSummary: document.getElementById("settings-summary"),
    servers: document.getElementById("servers"),
    empty: document.getElementById("empty-state"),
    addServerButton: document.getElementById("add-server-button"),
    placeholderList: document.getElementById("placeholder-list"),
    gamedigGames: document.getElementById("gamedig-games"),
    confirmOverlay: document.getElementById("confirm-overlay"),
    confirmMessage: document.getElementById("confirm-message"),
    confirmOk: document.getElementById("confirm-ok"),
    confirmCancel: document.getElementById("confirm-cancel"),
  };
}

function confirmAction(message) {
  const overlay = els.confirmOverlay;
  if (!overlay || !overlay.hidden) {
    return Promise.resolve(false);
  }
  return new Promise((resolve) => {
    els.confirmMessage.textContent = message;
    overlay.hidden = false;
    const cleanup = (result) => {
      document.removeEventListener("keydown", onKeyDown);
      overlay.removeEventListener("click", onOverlayClick);
      els.confirmOk.removeEventListener("click", onOk);
      els.confirmCancel.removeEventListener("click", onCancel);
      overlay.hidden = true;
      resolve(result);
    };
    const onOk = () => cleanup(true);
    const onCancel = () => cleanup(false);
    const onKeyDown = (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        cleanup(false);
      }
    };
    const onOverlayClick = (event) => {
      if (event.target === overlay) cleanup(false);
    };
    els.confirmOk.addEventListener("click", onOk);
    els.confirmCancel.addEventListener("click", onCancel);
    overlay.addEventListener("click", onOverlayClick);
    document.addEventListener("keydown", onKeyDown);
    requestAnimationFrame(() => {
      if (els.confirmCancel) els.confirmCancel.focus();
    });
  });
}

function showNotice(message, kind = "info", autoHide = true) {
  if (!els.notice) return;
  if (noticeTimer) clearTimeout(noticeTimer);
  noticeTimer = null;
  els.notice.hidden = false;
  els.notice.className = `notice ${kind}`;
  els.notice.textContent = message;
  if (autoHide) {
    noticeTimer = setTimeout(() => {
      if (els.notice) els.notice.hidden = true;
    }, 6000);
  }
}

function updateSaveButton() {
  if (!els.saveButton) return;
  els.saveButton.disabled = state.saving || state.loading || !state.dirty;
  els.saveButton.textContent = state.saving ? "儲存中…" : "儲存變更";
  if (els.dirtyIndicator) els.dirtyIndicator.hidden = !state.dirty;
}

function markDirty() {
  if (!state.dirty) {
    state.dirty = true;
    updateSaveButton();
  }
}

function newRange() {
  return {
    id: makeId("range"),
    enabled: true,
    start: "04:00",
    end: "05:00",
    frequency: "daily",
    days: [],
  };
}

function newServer() {
  return {
    id: makeId("server"),
    enabled: true,
    name: "",
    mode: "ping",
    host: "",
    port: 25565,
    game: "minecraft",
    ping_protocol: "icmp",
    ranges: [newRange()],
    down_message: "",
    recovery_message: "",
  };
}

function normalizeRange(raw) {
  const source = raw && typeof raw === "object" ? raw : {};
  const days = Array.isArray(source.days)
    ? [...new Set(source.days.map(Number).filter((value) => Number.isInteger(value) && value >= 0 && value <= 6))].sort(
        (a, b) => a - b,
      )
    : [];
  return {
    id: typeof source.id === "string" && source.id ? source.id : makeId("range"),
    enabled: source.enabled !== false,
    start: typeof source.start === "string" ? source.start : "04:00",
    end: typeof source.end === "string" ? source.end : "05:00",
    frequency: typeof source.frequency === "string" ? source.frequency : "daily",
    days,
  };
}

function normalizeServer(raw) {
  const source = raw && typeof raw === "object" ? raw : {};
  let port = null;
  if (source.port !== null && source.port !== undefined && source.port !== "") {
    port = Number.isNaN(Number(source.port)) ? source.port : Number(source.port);
  }
  return {
    id: typeof source.id === "string" && source.id ? source.id : makeId("server"),
    enabled: source.enabled !== false,
    name: typeof source.name === "string" ? source.name : "",
    mode: typeof source.mode === "string" ? source.mode : "ping",
    host: typeof source.host === "string" ? source.host : "",
    port,
    game: typeof source.game === "string" ? source.game : "",
    ping_protocol: typeof source.ping_protocol === "string" ? source.ping_protocol : "icmp",
    ranges: Array.isArray(source.ranges) ? source.ranges.map(normalizeRange) : [],
    down_message: typeof source.down_message === "string" ? source.down_message : "",
    recovery_message: typeof source.recovery_message === "string" ? source.recovery_message : "",
  };
}

function serializeServer(server) {
  return {
    id: server.id,
    enabled: Boolean(server.enabled),
    name: String(server.name || "").trim(),
    mode: server.mode,
    host: String(server.host || "").trim(),
    port: server.port === "" || server.port === null || server.port === undefined ? null : server.port,
    game: String(server.game || "").trim(),
    ping_protocol: server.ping_protocol,
    ranges: (server.ranges || []).map((range) => ({
      id: range.id,
      enabled: Boolean(range.enabled),
      start: range.start,
      end: range.end,
      frequency: range.frequency,
      days: [...new Set(range.days || [])].sort((a, b) => a - b),
    })),
    down_message: server.down_message || "",
    recovery_message: server.recovery_message || "",
  };
}

function applySnapshot(snapshot) {
  const data = snapshot && typeof snapshot === "object" ? snapshot : {};
  state.servers = Array.isArray(data.servers) ? data.servers.map(normalizeServer) : [];
  state.statuses = data.states && typeof data.states === "object" ? data.states : {};
  state.settings = data.settings && typeof data.settings === "object" ? data.settings : {};
  state.meta = data.meta && typeof data.meta === "object" ? data.meta : {};
  state.savedIds = new Set(state.servers.map((server) => server.id));
  state.loading = false;
  state.loadError = "";
  state.dirty = false;
  renderAll();
}

function labelFor(options, value, fallback) {
  const found = (options || []).find((item) => item && item.value === value);
  return found && found.label ? found.label : fallback ?? String(value);
}

function frequencyLabel(frequency) {
  return labelFor(state.meta.frequencies || FALLBACK_FREQUENCIES, frequency, frequency);
}

function weekdayLabel(day) {
  return labelFor(state.meta.weekdays || FALLBACK_WEEKDAYS, day, String(day));
}

function describeRange(range) {
  let frequencyText = frequencyLabel(range.frequency);
  if (range.frequency === "weekly") {
    const dayText = (range.days || []).map(weekdayLabel).join("、") || "—";
    frequencyText = `每週（${dayText}）`;
  }
  let windowText = `${range.start || "--:--"}–${range.end || "--:--"}`;
  if (range.start && range.end) {
    if (range.start === range.end) {
      windowText += "（24 小時）";
    } else if (range.end < range.start) {
      windowText += "（跨午夜）";
    }
  }
  return `${frequencyText} ${windowText}`;
}

function formatTime(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  try {
    return new Intl.DateTimeFormat("zh-Hant", {
      timeZone: state.settings.timezone || undefined,
      dateStyle: "medium",
      timeStyle: "medium",
    }).format(date);
  } catch (error) {
    return date.toLocaleString("zh-Hant");
  }
}

function statusInfo(status) {
  if (!status) return { label: "尚未探測", cls: "muted" };
  if (status.outage) return { label: "重啟／離線中", cls: "danger" };
  if (status.last_result === "online") return { label: "線上", cls: "ok" };
  if (status.last_result === "offline") return { label: "離線", cls: "danger" };
  if (status.last_result === "error") return { label: "探測錯誤", cls: "warn" };
  return { label: "尚未探測", cls: "muted" };
}

function renderServerStatus(container, server) {
  container.replaceChildren();
  const status = state.statuses ? state.statuses[server.id] : null;
  const info = statusInfo(status);
  const scheduleBadge =
    status && status.in_schedule
      ? el("span", { class: "badge info", text: "計劃時段中" })
      : el("span", { class: "badge muted", text: "不在計劃時段" });
  container.appendChild(
    el(
      "div",
      { class: "status-line" },
      el("span", { class: `badge ${info.cls}`, text: info.label }),
      scheduleBadge,
    ),
  );
  if (!status) {
    container.appendChild(el("div", { class: "field-hint", text: "尚未有探測紀錄。" }));
    return;
  }
  const details = [];
  if (status.outage) {
    details.push(`已發送重啟通知，等待恢復（自 ${formatTime(status.outage_started_at)}）`);
  }
  if (status.failures) details.push(`連續失敗 ${status.failures} 次`);
  if (status.last_probe_at) details.push(`最後探測：${formatTime(status.last_probe_at)}`);
  if (status.next_start) details.push(`下次計劃開始：${formatTime(status.next_start)}`);
  if (status.last_error) details.push(`訊息：${status.last_error}`);
  if (details.length) {
    container.appendChild(
      el(
        "div",
        { class: "status-details" },
        details.map((text) => el("div", { text })),
      ),
    );
  }
}

function summaryCard(title, value, detail) {
  return el(
    "div",
    { class: "summary-card" },
    el("div", { class: "summary-title", text: title }),
    el("div", { class: "summary-value", text: value }),
    detail ? el("div", { class: "summary-detail", text: detail }) : null,
  );
}

function renderSettingsSummary() {
  const container = els.settingsSummary;
  container.replaceChildren();
  if (state.loading) {
    container.appendChild(el("div", { class: "empty-inline", text: "正在載入全域設定…" }));
    return;
  }
  const settings = state.settings || {};
  const groups = Array.isArray(settings.target_groups) ? settings.target_groups : [];
  const cards = [
    summaryCard(
      "通知群組",
      groups.length ? `${groups.length} 個` : "尚未設定",
      groups.length
        ? groups.join("\n")
        : "請到 AstrBot 的插件配置中選擇要接收通知的群組。",
    ),
    summaryCard(
      "時區與探測",
      settings.timezone || "—",
      `探測間隔 ${settings.probe_interval ?? "—"} 秒；單次逾時 ${settings.probe_timeout ?? "—"} 秒；失敗門檻 ${settings.failure_threshold ?? "—"} 次`,
    ),
    summaryCard(
      "通知開關",
      `開始重啟：${settings.notify_on_down ? "開" : "關"}`,
      `恢復上線：${settings.notify_on_recovery ? "開" : "關"}`,
    ),
  ];
  cards.push(
    el(
      "div",
      { class: "summary-card" },
      el("div", { class: "summary-title", text: "通知模板" }),
      el("div", { class: "summary-value", text: "全域模板（可被個別伺服器覆寫）" }),
      el(
        "details",
        {},
        el("summary", { text: "查看目前模板" }),
        el("pre", {
          class: "template-preview",
          text: `【開始重啟】\n${settings.down_message || "—"}\n\n【恢復上線】\n${settings.recovery_message || "—"}`,
        }),
      ),
    ),
  );
  for (const card of cards) container.appendChild(card);
}

function renderPlaceholders() {
  const placeholders = Array.isArray(state.meta.placeholders)
    ? state.meta.placeholders
    : FALLBACK_PLACEHOLDERS;
  els.placeholderList.replaceChildren(
    ...placeholders.map((name) => el("code", { text: `{${name}}` })),
  );
}

function renderGamedigDatalist() {
  const suggestions = Array.isArray(state.meta.gamedig_suggestions)
    ? state.meta.gamedig_suggestions
    : FALLBACK_GAMES;
  els.gamedigGames.replaceChildren(
    ...suggestions.map((item) => el("option", { value: item.value, label: item.label })),
  );
}

function field(name, labelText, control, hint) {
  const attrs = { class: "field" };
  if (name) attrs.dataset = { field: name };
  return el(
    "label",
    attrs,
    el("span", { class: "field-label", text: labelText }),
    control,
    hint ? el("span", { class: "field-hint", text: hint }) : null,
  );
}

function checkboxField(name, labelText, input) {
  const attrs = { class: "field checkbox-field" };
  if (name) attrs.dataset = { field: name };
  return el("label", attrs, input, el("span", { class: "field-label", text: labelText }));
}

function renderRanges(container, server) {
  container.replaceChildren();
  if (!Array.isArray(server.ranges) || server.ranges.length === 0) {
    container.appendChild(
      el("div", {
        class: "empty-inline",
        text: "尚未新增計劃範圍；這個伺服器不會觸發通知。",
      }),
    );
    return;
  }
  server.ranges.forEach((range, index) => {
    container.appendChild(createRangeRow(range, index, server, container));
  });
}

function createRangeRow(range, index, server, listContainer) {
  const startInput = el("input", { type: "time", class: "input", value: range.start || "" });
  const endInput = el("input", { type: "time", class: "input", value: range.end || "" });
  const enabledInput = el("input", { type: "checkbox", checked: range.enabled });
  const frequencyOptions = state.meta.frequencies || FALLBACK_FREQUENCIES;
  const freqSelect = el(
    "select",
    { class: "input" },
    frequencyOptions.map((option) =>
      el("option", {
        value: option.value,
        selected: (range.frequency || "daily") === option.value,
        text: option.label,
      }),
    ),
  );
  const summary = el("span", { class: "range-summary" });
  const removeButton = el("button", { class: "btn small danger", type: "button", text: "刪除範圍" });

  const updateSummary = () => {
    summary.textContent = `範圍 ${index + 1}：${describeRange(range)}`;
  };
  updateSummary();

  let dayInputs = [];
  let dayHint = null;
  const dayGroup = el("div", { class: "range-days" });
  if (range.frequency === "weekly") {
    const weekdays = state.meta.weekdays || FALLBACK_WEEKDAYS;
    dayGroup.appendChild(el("span", { class: "field-label", text: "星期" }));
    for (const day of weekdays) {
      const checkbox = el("input", {
        type: "checkbox",
        checked: (range.days || []).includes(day.value),
      });
      dayInputs.push({ day, checkbox });
      dayGroup.appendChild(
        el("label", { class: "checkbox-label" }, checkbox, el("span", { text: day.label })),
      );
    }
    dayHint = el("span", {
      class: "field-hint error",
      text: "至少選擇一天",
      hidden: (range.days || []).length > 0,
    });
    dayGroup.appendChild(dayHint);
  }

  const row = el(
    "div",
    { class: "range-row" },
    el(
      "div",
      { class: "range-grid" },
      field(null, "開始時間", startInput),
      field(null, "結束時間", endInput),
      field(null, "頻率", freqSelect),
      checkboxField(null, "啟用", enabledInput),
    ),
    dayGroup,
    el("div", { class: "range-tail" }, summary, removeButton),
  );

  startInput.addEventListener("input", () => {
    range.start = startInput.value;
    updateSummary();
    markDirty();
  });
  endInput.addEventListener("input", () => {
    range.end = endInput.value;
    updateSummary();
    markDirty();
  });
  enabledInput.addEventListener("change", () => {
    range.enabled = enabledInput.checked;
    markDirty();
  });
  freqSelect.addEventListener("change", () => {
    range.frequency = freqSelect.value;
    if (range.frequency === "weekly" && (!range.days || range.days.length === 0)) {
      range.days = [0];
    }
    markDirty();
    renderRanges(listContainer, server);
  });
  for (const { day, checkbox } of dayInputs) {
    checkbox.addEventListener("change", () => {
      const days = new Set(range.days || []);
      if (checkbox.checked) days.add(day.value);
      else days.delete(day.value);
      range.days = [...days].sort((a, b) => a - b);
      if (dayHint) dayHint.hidden = range.days.length > 0;
      updateSummary();
      markDirty();
    });
  }
  removeButton.addEventListener("click", async () => {
    const currentIndex = server.ranges.indexOf(range);
    const confirmed = await confirmAction(
      `確定要刪除「${server.name || "未命名伺服器"}」的範圍 ${currentIndex + 1} 嗎？`,
    );
    if (!confirmed) return;
    const position = server.ranges.indexOf(range);
    if (position >= 0) server.ranges.splice(position, 1);
    markDirty();
    renderRanges(listContainer, server);
  });

  return row;
}

function setFieldHidden(card, name, hidden) {
  const fieldEl = card.querySelector(`[data-field="${name}"]`);
  if (fieldEl) fieldEl.hidden = hidden;
}

function refreshConditionalFields(card, server) {
  const isGamedig = server.mode === "gamedig";
  const portVisible = isGamedig || (server.mode === "ping" && server.ping_protocol === "tcp");
  setFieldHidden(card, "port", !portVisible);
  setFieldHidden(card, "game", !isGamedig);
  setFieldHidden(card, "ping_protocol", isGamedig);
}

function setCardTestResult(card, message, kind = "info") {
  const box = card.querySelector(".test-result");
  if (!box) return;
  box.hidden = false;
  box.className = `test-result ${kind}`;
  box.textContent = message;
}

async function testProbe(server, card) {
  setCardTestResult(card, "正在探測伺服器…", "info");
  try {
    const response = await bridge.apiPost("probe", {
      server: serializeServer(server),
      timeout: state.settings.probe_timeout,
    });
    const result = response && response.result ? response.result : {};
    const kind = result.state === "online" ? "success" : result.state === "offline" ? "error" : "warning";
    setCardTestResult(card, `探測結果：${response.status || result.state || "未知"}`, kind);
  } catch (error) {
    setCardTestResult(card, `探測失敗：${errorMessage(error)}`, "error");
  }
}

async function testNotification(server, card, kind) {
  if (!state.savedIds.has(server.id)) {
    setCardTestResult(card, "請先儲存伺服器設定，再測試通知。", "warning");
    return;
  }
  setCardTestResult(card, "正在發送測試通知…", "info");
  try {
    const response = await bridge.apiPost("test-notification", {
      server_id: server.id,
      kind,
    });
    const summary = `測試通知已送出：成功 ${response.sent} 個，失敗 ${response.failed} 個（共 ${response.groups} 個群組）。`;
    setCardTestResult(
      card,
      `${summary}\n\n${response.text || ""}`,
      response.failed > 0 ? "warning" : "success",
    );
  } catch (error) {
    setCardTestResult(card, `發送測試通知失敗：${errorMessage(error)}`, "error");
  }
}

async function withBusy(button, action) {
  if (!button || button.disabled) return;
  const original = button.textContent;
  button.disabled = true;
  button.textContent = "處理中…";
  try {
    await action();
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

function createServerCard(server, index) {
  const title = el("strong", { text: server.name || "未命名伺服器" });
  const enabledInput = el("input", { type: "checkbox", checked: server.enabled });
  const probeButton = el("button", { class: "btn small", type: "button", text: "測試探測" });
  const saved = state.savedIds.has(server.id);
  const testDownButton = el("button", {
    class: "btn small",
    type: "button",
    text: "測試重啟通知",
    disabled: !saved,
    title: saved ? "" : "請先儲存伺服器設定",
  });
  const testRecoveryButton = el("button", {
    class: "btn small",
    type: "button",
    text: "測試恢復通知",
    disabled: !saved,
    title: saved ? "" : "請先儲存伺服器設定",
  });
  const deleteButton = el("button", { class: "btn small danger", type: "button", text: "刪除" });

  const head = el(
    "div",
    { class: "card-head" },
    el(
      "div",
      { class: "card-title" },
      el("span", { class: "badge muted", text: `#${index + 1}` }),
      title,
    ),
    el(
      "div",
      { class: "card-actions" },
      el("label", { class: "checkbox-label" }, enabledInput, el("span", { text: "啟用" })),
      probeButton,
      testDownButton,
      testRecoveryButton,
      deleteButton,
    ),
  );

  const nameInput = el("input", {
    type: "text",
    class: "input",
    value: server.name || "",
    placeholder: "例如：生存服",
    autocomplete: "off",
    dataset: { role: "name" },
  });
  const hostInput = el("input", {
    type: "text",
    class: "input",
    value: server.host || "",
    placeholder: "例如：mc.example.com 或 192.168.1.10",
    autocomplete: "off",
    spellcheck: "false",
  });
  const portInput = el("input", {
    type: "number",
    class: "input",
    value: server.port === null || server.port === undefined ? "" : String(server.port),
    min: "1",
    max: "65535",
    step: "1",
    inputmode: "numeric",
    placeholder: "25565",
  });
  const modeSelect = el(
    "select",
    { class: "input" },
    (state.meta.modes || FALLBACK_MODES).map((option) =>
      el("option", {
        value: option.value,
        selected: (server.mode || "ping") === option.value,
        text: option.label,
      }),
    ),
  );
  const pingSelect = el(
    "select",
    { class: "input" },
    (state.meta.ping_protocols || FALLBACK_PING_PROTOCOLS).map((option) =>
      el("option", {
        value: option.value,
        selected: (server.ping_protocol || "icmp") === option.value,
        text: option.label,
      }),
    ),
  );
  const gameInput = el("input", {
    type: "text",
    class: "input",
    value: server.game || "",
    placeholder: "minecraft",
    list: "gamedig-games",
    autocomplete: "off",
    spellcheck: "false",
  });

  const form = el(
    "div",
    { class: "form-grid" },
    field(null, "伺服器名稱", nameInput),
    field(null, "主機位址", hostInput),
    field("mode", "監控模式", modeSelect),
    field("port", "連接埠", portInput, "GameDig 與 TCP Ping 需要；ICMP Ping 不需要。"),
    field(
      "game",
      "遊戲類型（GameDig game id）",
      gameInput,
      "例如 minecraft、teamfortress2、csgo、rust；可從清單選擇或直接輸入。",
    ),
    field("ping_protocol", "Ping 方式", pingSelect),
  );

  const statusBox = el("div", { class: "server-status" });
  renderServerStatus(statusBox, server);

  const rangesList = el("div", { class: "range-list" });
  const addRangeButton = el("button", {
    class: "btn small",
    type: "button",
    text: "＋ 新增範圍",
  });
  const rangesSection = el(
    "div",
    { class: "ranges-section" },
    el("div", { class: "ranges-head" }, el("h3", { text: "重啟計劃範圍" }), addRangeButton),
    el("div", {
      class: "field-hint",
      text: "頻率可用每天／工作日／週末，或每週並勾選星期。結束時間早於或等於開始時間會視為跨午夜／24 小時。",
    }),
    rangesList,
  );
  renderRanges(rangesList, server);

  const placeholderHint = `可用佔位符：${(state.meta.placeholders || FALLBACK_PLACEHOLDERS)
    .map((name) => `{${name}}`)
    .join(" ")}`;
  const downTextArea = el("textarea", {
    class: "input",
    placeholder: state.settings.down_message || "",
    value: server.down_message || "",
  });
  const recoveryTextArea = el("textarea", {
    class: "input",
    placeholder: state.settings.recovery_message || "",
    value: server.recovery_message || "",
  });
  const customDetails = el(
    "details",
    { class: "card-extra" },
    el("summary", { text: "自訂通知文案（選用，留空使用全域模板）" }),
    el(
      "div",
      { class: "form-grid" },
      el(
        "div",
        { class: "field wide" },
        el("span", { class: "field-label", text: "開始重啟通知（覆寫）" }),
        downTextArea,
      ),
      el(
        "div",
        { class: "field wide" },
        el("span", { class: "field-label", text: "恢復上線通知（覆寫）" }),
        recoveryTextArea,
      ),
    ),
    el("div", { class: "field-hint", text: placeholderHint }),
  );

  const testResult = el("div", { class: "test-result", hidden: true });

  const card = el(
    "article",
    {
      class: `server-card${server.enabled ? "" : " disabled"}`,
      dataset: { serverId: server.id },
    },
    head,
    form,
    statusBox,
    rangesSection,
    customDetails,
    testResult,
  );

  enabledInput.addEventListener("change", () => {
    server.enabled = enabledInput.checked;
    card.classList.toggle("disabled", !server.enabled);
    markDirty();
  });
  nameInput.addEventListener("input", () => {
    server.name = nameInput.value;
    title.textContent = server.name || "未命名伺服器";
    markDirty();
  });
  hostInput.addEventListener("input", () => {
    server.host = hostInput.value;
    markDirty();
  });
  portInput.addEventListener("input", () => {
    server.port = portInput.value === "" ? null : Number(portInput.value);
    markDirty();
  });
  modeSelect.addEventListener("change", () => {
    server.mode = modeSelect.value;
    refreshConditionalFields(card, server);
    markDirty();
  });
  pingSelect.addEventListener("change", () => {
    server.ping_protocol = pingSelect.value;
    refreshConditionalFields(card, server);
    markDirty();
  });
  gameInput.addEventListener("input", () => {
    server.game = gameInput.value;
    markDirty();
  });
  downTextArea.addEventListener("input", () => {
    server.down_message = downTextArea.value;
    markDirty();
  });
  recoveryTextArea.addEventListener("input", () => {
    server.recovery_message = recoveryTextArea.value;
    markDirty();
  });
  addRangeButton.addEventListener("click", () => {
    server.ranges.push(newRange());
    markDirty();
    renderRanges(rangesList, server);
  });
  probeButton.addEventListener("click", () => {
    withBusy(probeButton, () => testProbe(server, card));
  });
  testDownButton.addEventListener("click", () => {
    withBusy(testDownButton, () => testNotification(server, card, "down"));
  });
  testRecoveryButton.addEventListener("click", () => {
    withBusy(testRecoveryButton, () => testNotification(server, card, "recovery"));
  });
  deleteButton.addEventListener("click", async () => {
    const confirmed = await confirmAction(
      `確定要刪除伺服器「${server.name || "未命名伺服器"}」及其所有計劃範圍嗎？`,
    );
    if (!confirmed) return;
    const position = state.servers.indexOf(server);
    if (position >= 0) state.servers.splice(position, 1);
    delete state.statuses[server.id];
    markDirty();
    renderServers();
  });

  refreshConditionalFields(card, server);
  return card;
}

function renderServers() {
  els.servers.replaceChildren();
  const servers = state.servers || [];
  if (servers.length === 0) {
    els.empty.hidden = false;
    if (state.loading) {
      els.empty.textContent = "正在載入伺服器設定…";
    } else if (state.loadError) {
      els.empty.textContent = `載入失敗：${state.loadError}`;
    } else {
      els.empty.textContent = "尚未新增伺服器。點擊「新增伺服器」開始設定。";
    }
  } else {
    els.empty.hidden = true;
  }
  servers.forEach((server, index) => {
    els.servers.appendChild(createServerCard(server, index));
  });
}

function renderAll() {
  renderSettingsSummary();
  renderPlaceholders();
  renderGamedigDatalist();
  renderServers();
  updateSaveButton();
}

function validateBeforeSave() {
  const errors = [];
  state.servers.forEach((server, serverIndex) => {
    const name = `第 ${serverIndex + 1} 個伺服器`;
    if (!String(server.name || "").trim()) errors.push(`${name}：名稱不能為空`);
    if (!String(server.host || "").trim()) errors.push(`${name}：主機位址不能為空`);
    const port = server.port;
    if (server.mode === "gamedig" || (server.mode === "ping" && server.ping_protocol === "tcp")) {
      if (
        port === null ||
        port === "" ||
        !Number.isInteger(Number(port)) ||
        Number(port) < 1 ||
        Number(port) > 65535
      ) {
        errors.push(`${name}：需要 1–65535 的連接埠`);
      }
    }
    if (server.mode === "gamedig" && !String(server.game || "").trim()) {
      errors.push(`${name}：GameDig 模式需要遊戲類型`);
    }
    (server.ranges || []).forEach((range, rangeIndex) => {
      const rangeName = `${name} 的範圍 ${rangeIndex + 1}`;
      if (!range.start || !range.end) errors.push(`${rangeName}：需要開始與結束時間`);
      if (range.frequency === "weekly" && (!range.days || range.days.length === 0)) {
        errors.push(`${rangeName}：每週模式至少需要選擇一天`);
      }
    });
  });
  if (errors.length) {
    showNotice(errors.join("\n"), "error", false);
    return false;
  }
  return true;
}

async function saveServers() {
  if (state.saving || state.loading) return;
  if (!validateBeforeSave()) return;
  state.saving = true;
  updateSaveButton();
  try {
    const result = await bridge.apiPost("servers", {
      servers: state.servers.map(serializeServer),
    });
    if (result && result.snapshot) {
      applySnapshot(result.snapshot);
    } else {
      await loadSnapshot();
    }
    showNotice("已儲存伺服器設定。", "success");
  } catch (error) {
    showNotice(`儲存失敗：${errorMessage(error)}`, "error", false);
  } finally {
    state.saving = false;
    updateSaveButton();
  }
}

async function loadSnapshot() {
  try {
    const snapshot = await bridge.apiGet("servers");
    applySnapshot(snapshot);
    return true;
  } catch (error) {
    state.loading = false;
    state.loadError = errorMessage(error);
    renderAll();
    showNotice(`載入伺服器設定失敗：${state.loadError}`, "error", false);
    return false;
  }
}

function bindStaticHandlers() {
  els.addServerButton.addEventListener("click", () => {
    if (state.loading) return;
    state.servers.push(newServer());
    markDirty();
    renderServers();
    requestAnimationFrame(() => {
      const cards = els.servers.querySelectorAll(".server-card");
      const last = cards[cards.length - 1];
      if (!last) return;
      last.scrollIntoView({ behavior: "smooth", block: "nearest" });
      const input = last.querySelector('[data-role="name"]');
      if (input) input.focus();
    });
  });
  els.saveButton.addEventListener("click", () => {
    saveServers();
  });
  els.reloadButton.addEventListener("click", async () => {
    if (state.saving) return;
    if (state.dirty) {
      const confirmed = await confirmAction(
        "目前有未儲存的變更，重新載入會丟棄這些變更。確定要繼續嗎？",
      );
      if (!confirmed) return;
    }
    await loadSnapshot();
  });
  window.addEventListener("beforeunload", (event) => {
    if (!state.dirty) return;
    event.preventDefault();
    event.returnValue = "";
  });
}

async function init() {
  cacheElements();
  if (!bridge) {
    state.loading = false;
    state.loadError = "找不到 AstrBotPluginView Bridge";
    renderAll();
    showNotice("無法連線到 AstrBot 插件頁面 Bridge。請從 AstrBot WebUI 的插件頁面開啟此頁。", "error", false);
    return;
  }
  try {
    await bridge.ready();
    try {
      const title = bridge.t("views.servers.title", "伺服器與重啟計劃");
      if (title) document.title = title;
    } catch (error) {
      // 缺少視圖翻譯時沿用預設標題。
    }
    bindStaticHandlers();
    renderAll();
    await loadSnapshot();
  } catch (error) {
    state.loading = false;
    state.loadError = errorMessage(error);
    renderAll();
    showNotice(`無法初始化插件頁面：${state.loadError}`, "error", false);
  }
}

init();
