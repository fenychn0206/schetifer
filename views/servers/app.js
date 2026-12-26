const bridge = window.AstrBotPluginView;

const SUPPORTED_LOCALES = ["zh-CN", "zh-TW", "en-US"];
const DEFAULT_LOCALE = "zh-CN";
const WEEKDAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const FREQUENCY_VALUES = ["daily", "weekdays", "weekends", "weekly"];
const MODE_VALUES = ["ping", "gamedig"];
const PING_PROTOCOL_VALUES = ["icmp", "tcp"];
const LOG_LEVEL_VALUES = ["info", "warning", "error"];
const SAVE_SECTIONS = new Set(["global", "targets", "templates", "servers"]);
const NOTIFICATION_LANGUAGE_OPTIONS = [
  { value: "zh-CN", label: "简体中文" },
  { value: "zh-TW", label: "繁體中文" },
  { value: "en-US", label: "English" },
];
const MAX_SESSION_ROWS = 200;
const SVG_NS = "http://www.w3.org/2000/svg";
const DEFAULT_SETTINGS = {
  timezone: "Asia/Shanghai",
  notification_language: "zh-CN",
  probe_interval: 10,
  probe_timeout: 5,
  failure_threshold: 1,
  notify_on_down: true,
  notify_on_recovery: true,
};
const NUMERIC_SETTING_FIELDS = [
  {
    key: "probe_interval",
    min: 1,
    max: 300,
    labelKey: "views.servers.settings.probeIntervalLabel",
  },
  {
    key: "probe_timeout",
    min: 1,
    max: 30,
    labelKey: "views.servers.settings.probeTimeoutLabel",
  },
  {
    key: "failure_threshold",
    min: 1,
    max: 10,
    labelKey: "views.servers.settings.failureThresholdLabel",
  },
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

const ICON_PATHS = {
  refresh:
    "M17.65 6.35A7.95 7.95 0 0 0 12 4a8 8 0 1 0 7.73 10h-2.08A6 6 0 1 1 12 6c1.66 0 3.14.69 4.22 1.78L13 11h7V4l-2.35 2.35z",
  search:
    "M15.5 14h-.79l-.28-.27A6.471 6.471 0 0 0 16 9.5 6.5 6.5 0 1 0 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z",
  filter:
    "M4.25 5.61C6.27 8.2 10 13 10 13v6c0 .55.45 1 1 1h2c.55 0 1-.45 1-1v-6s3.72-4.8 5.74-7.39A.998.998 0 0 0 18.95 4H5.04c-.83 0-1.3.95-.79 1.61z",
  download: "M5 20h14v-2H5v2zM19 9h-4V3H9v6H5l7 7 7-7z",
  save: "M17 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V7l-4-4zm-5 16a3 3 0 1 1 0-6 3 3 0 0 1 0 6zm3-10H5V5h10v4z",
  plus: "M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z",
  delete:
    "M6 19a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V7H6v12zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z",
  wifi: "M1 9l2 2c4.97-4.97 13.03-4.97 18 0l2-2C16.93 2.93 7.08 2.93 1 9zm8 8l3 3 3-3c-1.65-1.66-4.34-1.66-6 0zm-4-4l2 2c2.76-2.76 7.24-2.76 10 0l2-2C15.14 9.14 8.87 9.14 5 13z",
  bell: "M12 22c1.1 0 2-.9 2-2h-4c0 1.1.9 2 2 2zm6-6v-5c0-3.07-1.63-5.64-4.5-6.32V4c0-.83-.67-1.5-1.5-1.5S10.5 3.17 10.5 4v.68C7.64 5.36 6 7.93 6 11v5l-2 2v1h16v-1l-2-2z",
  check: "M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z",
  done_all:
    "M18 7l-1.41-1.41-6.34 6.34 1.41 1.41L18 7zm4.24-1.41L11.66 16.17 7.48 12l-1.42 1.42L11.66 19l12-12-1.42-1.41zM.41 13.41L6 19l1.41-1.41L1.83 12 .41 13.41z",
  close:
    "M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z",
  tune: "M3 17v2h6v-2H3zM3 5v2h10V5H3zm10 16v-2h8v-2h-8v-2h-2v6h2zM7 9v2H3v2h4v2h2V9H7zm14 4v-2H11v2h10zm-6-4h2V7h4V5h-4V3h-2v6z",
  groups:
    "M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z",
  article:
    "M14 2H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.89 2 1.99 2H18c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z",
  history:
    "M13 3a9 9 0 0 0-9 9H1l3.89 3.89.07.14L9 12H6c0-3.87 3.13-7 7-7s7 3.13 7 7-3.13 7-7 7c-1.93 0-3.68-.79-4.94-2.06l-1.42 1.42A8.954 8.954 0 0 0 13 21a9 9 0 0 0 0-18zm-1 5v5l4.28 2.54.72-1.21-3.5-2.08V8H12z",
  dns: "M20 13H4c-.55 0-1 .45-1 1v6c0 .55.45 1 1 1h16c.55 0 1-.45 1-1v-6c0-.55-.45-1-1-1zM7 19c-1.1 0-2-.9-2-2s.9-2 2-2 2 .9 2 2-.9 2-2 2zM20 3H4c-.55 0-1 .45-1 1v6c0 .55.45 1 1 1h16c.55 0 1-.45 1-1V4c0-.55-.45-1-1-1zM7 9c-1.1 0-2-.9-2-2s.9-2 2-2 2 .9 2 2-.9 2-2 2z",
  "alert-circle-outline":
    "M11 15h2v2h-2zm0-8h2v6h-2zm.99-5C6.47 2 2 6.48 2 12s4.47 10 9.99 10C17.52 22 22 17.52 22 12S17.52 2 11.99 2zM12 20c-4.42 0-8-3.58-8-8s3.58-8 8-8 8 3.58 8 8-3.58 8-8 8z",
  translate:
    "M12.87 15.07l-2.54-2.51.03-.03A17.52 17.52 0 0 0 14.07 6H17V4h-7V2H8v2H1v2h11.17C11.5 7.92 10.44 9.75 9 11.35 8.07 10.32 7.3 9.19 6.69 8h-2c.73 1.63 1.73 3.17 2.98 4.56l-5.09 5.02L4 19l5-5 3.11 3.11.76-2.04zM18.5 10h-2L12 22h2l1.12-3h4.75L21 22h2l-4.5-12zm-2.62 7l1.62-4.33L19.12 17h-3.24z",
};

const state = {
  servers: [],
  statuses: {},
  settings: {},
  meta: {},
  targets: new Set(),
  templates: { down_message: "", recovery_message: "" },
  sessions: [],
  sessionFilters: { query: "", platform: "", type: "", status: "all" },
  sessionsLoaded: false,
  sessionsError: "",
  sessionsRefreshCount: null,
  logs: [],
  logsLoaded: false,
  logsLoading: false,
  logsError: "",
  logsTotal: 0,
  logsMax: 500,
  logFilters: {
    scope: "all",
    serverId: "",
    groupUmo: "",
    levels: [...LOG_LEVEL_VALUES],
    query: "",
    filtersOpen: false,
  },
  savedIds: new Set(),
  dirty: false,
  loading: true,
  saving: false,
  loadError: "",
  activeSection: "global",
  language: DEFAULT_LOCALE,
  i18n: {},
  i18nSignature: "",
  contextLocale: "",
  manualLanguage: null,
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

/* ------------------------------------------------------------------ */
/* I18n                                                                */
/* ------------------------------------------------------------------ */

function normalizeLocale(locale) {
  if (!locale) return null;
  const lower = String(locale).toLowerCase();
  if (
    lower === "zh-tw" ||
    lower === "zh-hk" ||
    lower === "zh-mo" ||
    lower.startsWith("zh-hant")
  ) {
    return "zh-TW";
  }
  if (
    lower === "zh-cn" ||
    lower === "zh-sg" ||
    lower === "zh" ||
    lower.startsWith("zh-hans")
  ) {
    return "zh-CN";
  }
  if (lower === "en" || lower.startsWith("en-")) return "en-US";
  return null;
}

function resolveFromResources(locale, key) {
  let current = state.i18n ? state.i18n[locale] : undefined;
  if (!current) return undefined;
  for (const part of String(key).split(".")) {
    if (!current || typeof current !== "object" || !(part in current)) {
      return undefined;
    }
    current = current[part];
  }
  return current;
}

function formatMessage(template, vars) {
  return String(template).replace(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g, (match, name) =>
    Object.prototype.hasOwnProperty.call(vars || {}, name)
      ? String(vars[name] ?? "")
      : match,
  );
}

function hasPageTranslations() {
  return SUPPORTED_LOCALES.some((locale) => {
    const views = state.i18n && state.i18n[locale] && state.i18n[locale].views;
    const servers = views && views.servers;
    return Boolean(servers && typeof servers === "object" && Object.keys(servers).length > 0);
  });
}

function t(key, vars = {}, fallback = "") {
  for (const locale of [state.language, "zh-CN", "en-US"]) {
    const value = resolveFromResources(locale, key);
    if (typeof value === "string") return formatMessage(value, vars);
  }
  if (bridge && typeof bridge.t === "function") {
    try {
      const value = bridge.t(key, "");
      if (value) return formatMessage(value, vars);
    } catch (error) {
      // Fall through to the fallback below.
    }
  }
  return fallback || key;
}

function renderStaticI18n() {
  if (!hasPageTranslations()) return;
  document.documentElement.lang = state.language;
  document.title = t("views.servers.title");
  document.querySelectorAll("[data-i18n]").forEach((node) => {
    const key = node.getAttribute("data-i18n");
    if (key) node.textContent = t(key);
  });
  document.querySelectorAll("[data-i18n-aria-label]").forEach((node) => {
    const key = node.getAttribute("data-i18n-aria-label");
    if (key) node.setAttribute("aria-label", t(key));
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((node) => {
    const key = node.getAttribute("data-i18n-placeholder");
    if (key) node.setAttribute("placeholder", t(key));
  });
}

function renderLanguageSelector() {
  if (!els.languageSelect) return;
  if (SUPPORTED_LOCALES.includes(state.language)) {
    els.languageSelect.value = state.language;
  }
  els.languageSelect.setAttribute(
    "aria-label",
    t("views.servers.language.label", {}, "语言"),
  );
}

function setPageLanguage(locale, manual = false) {
  if (!SUPPORTED_LOCALES.includes(locale)) return;
  if (manual) state.manualLanguage = locale;
  if (state.language === locale) {
    renderLanguageSelector();
    return;
  }
  state.language = locale;
  renderLanguageSelector();
  renderAll();
}

function applyBridgeContext(context, { force = false } = {}) {
  if (!context) return;
  const themeColors =
    context.themeColors && typeof context.themeColors === "object"
      ? context.themeColors
      : null;
  if (themeColors && typeof themeColors.darkprimary === "string" && themeColors.darkprimary) {
    document.documentElement.style.setProperty(
      "--astrbot-color-darkprimary",
      themeColors.darkprimary,
    );
  } else {
    document.documentElement.style.removeProperty("--astrbot-color-darkprimary");
  }
  const rawI18n = context.i18n && typeof context.i18n === "object" ? context.i18n : {};
  const pageTranslations = {};
  for (const locale of SUPPORTED_LOCALES) {
    const views = rawI18n[locale] && rawI18n[locale].views;
    pageTranslations[locale] = (views && views.servers) || {};
  }
  const signature = `${context.locale || ""}|${JSON.stringify(pageTranslations)}`;
  if (!force && signature === state.i18nSignature) return;
  state.i18nSignature = signature;
  state.i18n = rawI18n;
  const normalized = normalizeLocale(context.locale) || DEFAULT_LOCALE;
  const contextLocale = context.locale || "";
  if (contextLocale !== state.contextLocale) {
    state.contextLocale = contextLocale;
    state.manualLanguage = null;
  }
  if (!state.manualLanguage) state.language = normalized;
  renderLanguageSelector();
  renderAll();
}

/* ------------------------------------------------------------------ */
/* Icons and buttons                                                   */
/* ------------------------------------------------------------------ */

function materialIcon(name, size = 18) {
  const pathData = ICON_PATHS[name];
  if (!pathData) return null;
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("width", String(size));
  svg.setAttribute("height", String(size));
  svg.setAttribute("class", "material-icon");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  const path = document.createElementNS(SVG_NS, "path");
  path.setAttribute("d", pathData);
  path.setAttribute("fill", "currentColor");
  svg.appendChild(path);
  return svg;
}

function iconSpan(name, size = 18) {
  const span = el("span", { class: "btn-icon", "aria-hidden": "true" });
  const icon = materialIcon(name, size);
  if (icon) span.appendChild(icon);
  return span;
}

function renderStaticIcons() {
  document.querySelectorAll("[data-icon]").forEach((node) => {
    const icon = materialIcon(
      node.getAttribute("data-icon"),
      Number(node.getAttribute("data-icon-size") || 18),
    );
    if (icon) node.replaceChildren(icon);
  });
}

function actionButton(iconName, label, options = {}) {
  const { className = "btn", title = "", disabled = false, ariaLabel = "" } = options;
  const attrs = { class: className, type: "button", disabled };
  if (title) attrs.title = title;
  if (ariaLabel) attrs["aria-label"] = ariaLabel;
  return el(
    "button",
    attrs,
    iconName ? iconSpan(iconName, 18) : null,
    el("span", { class: "btn-label", text: label }),
  );
}

function cacheElements() {
  els = {
    dirtyIndicator: document.getElementById("dirty-indicator"),
    reloadButton: document.getElementById("reload-button"),
    saveButton: document.getElementById("save-button"),
    notice: document.getElementById("notice"),
    settingTimezone: document.getElementById("setting-timezone"),
    settingNotificationLanguage: document.getElementById("setting-notification-language"),
    settingProbeInterval: document.getElementById("setting-probe-interval"),
    settingProbeTimeout: document.getElementById("setting-probe-timeout"),
    settingFailureThreshold: document.getElementById("setting-failure-threshold"),
    settingNotifyDown: document.getElementById("setting-notify-down"),
    settingNotifyRecovery: document.getElementById("setting-notify-recovery"),
    targetCount: document.getElementById("target-count"),
    sessionSearch: document.getElementById("session-search"),
    sessionPlatform: document.getElementById("session-platform"),
    sessionType: document.getElementById("session-type"),
    sessionStatusTabs: document.getElementById("session-status-tabs"),
    sessionSelectAll: document.getElementById("session-select-all"),
    sessionClear: document.getElementById("session-clear"),
    sessionRefresh: document.getElementById("session-refresh"),
    sessionRefreshHint: document.getElementById("session-refresh-hint"),
    sessionList: document.getElementById("session-list"),
    sessionListFoot: document.getElementById("session-list-foot"),
    logFilterToggle: document.getElementById("log-filter-toggle"),
    logFilterPanel: document.getElementById("log-filter-panel"),
    logFilterActive: document.getElementById("log-filter-active"),
    logFilterReset: document.getElementById("log-filter-reset"),
    logLevels: document.getElementById("log-levels"),
    logScopeOptions: document.getElementById("log-scope-options"),
    logSearch: document.getElementById("log-search"),
    logServerField: document.getElementById("log-server-field"),
    logServer: document.getElementById("log-server"),
    logGroupField: document.getElementById("log-group-field"),
    logGroup: document.getElementById("log-group"),
    logExport: document.getElementById("log-export"),
    logRefresh: document.getElementById("log-refresh"),
    logList: document.getElementById("log-list"),
    logLines: document.getElementById("log-lines"),
    logEmpty: document.getElementById("log-empty"),
    logCount: document.getElementById("log-count"),
    templateDown: document.getElementById("template-down"),
    templateRecovery: document.getElementById("template-recovery"),
    templatePlaceholderHint: document.getElementById("template-placeholder-hint"),
    servers: document.getElementById("servers"),
    empty: document.getElementById("empty-state"),
    addServerButton: document.getElementById("add-server-button"),
    placeholderList: document.getElementById("placeholder-list"),
    gamedigGames: document.getElementById("gamedig-games"),
    languageSelect: document.getElementById("language-select"),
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

function activeSectionUsesSave() {
  return SAVE_SECTIONS.has(state.activeSection);
}

function updateSaveButton() {
  if (!els.saveButton) return;
  const canSave = activeSectionUsesSave();
  els.saveButton.hidden = !canSave;
  if (!canSave) {
    if (els.dirtyIndicator) els.dirtyIndicator.hidden = true;
    return;
  }
  els.saveButton.disabled = state.saving || state.loading || !state.dirty;
  const labelText = state.saving
    ? t("views.servers.actions.saving", {}, "正在保存…")
    : t("views.servers.actions.save", {}, "保存更改");
  const label = els.saveButton.querySelector(".btn-label");
  if (label) {
    label.textContent = labelText;
  }
  els.saveButton.title = labelText;
  els.saveButton.setAttribute("aria-label", labelText);
  if (els.dirtyIndicator) els.dirtyIndicator.hidden = !state.dirty;
}

function markDirty() {
  if (!state.dirty) {
    state.dirty = true;
    updateSaveButton();
  }
}

function setActiveSection(section) {
  state.activeSection = section;
  document.querySelectorAll(".settings-nav__item").forEach((button) => {
    const active = button.dataset.section === section;
    button.classList.toggle("settings-nav__item--active", active);
    button.setAttribute("aria-pressed", String(active));
  });
  document.querySelectorAll("[data-section-panel]").forEach((panel) => {
    panel.hidden = panel.dataset.sectionPanel !== section;
  });
  const activeButton = document.querySelector(
    `.settings-nav__item[data-section="${section}"]`,
  );
  if (activeButton) {
    activeButton.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
  updateSaveButton();
}

/* ------------------------------------------------------------------ */
/* Data model helpers                                                  */
/* ------------------------------------------------------------------ */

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
    notification_language: "",
  };
}

function normalizeRange(raw) {
  const source = raw && typeof raw === "object" ? raw : {};
  const days = Array.isArray(source.days)
    ? [
        ...new Set(
          source.days
            .map(Number)
            .filter((value) => Number.isInteger(value) && value >= 0 && value <= 6),
        ),
      ].sort((a, b) => a - b)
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
    notification_language:
      typeof source.notification_language === "string" ? source.notification_language : "",
  };
}

function serializeServer(server) {
  return {
    id: server.id,
    enabled: Boolean(server.enabled),
    name: String(server.name || "").trim(),
    mode: server.mode,
    host: String(server.host || "").trim(),
    port:
      server.port === "" || server.port === null || server.port === undefined
        ? null
        : server.port,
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
    notification_language: String(server.notification_language || ""),
  };
}

function normalizeSettings(raw) {
  const source = raw && typeof raw === "object" ? raw : {};
  return {
    timezone: typeof source.timezone === "string" ? source.timezone : DEFAULT_SETTINGS.timezone,
    notification_language:
      typeof source.notification_language === "string"
        ? source.notification_language
        : DEFAULT_SETTINGS.notification_language,
    probe_interval:
      source.probe_interval === undefined || source.probe_interval === null
        ? DEFAULT_SETTINGS.probe_interval
        : source.probe_interval,
    probe_timeout:
      source.probe_timeout === undefined || source.probe_timeout === null
        ? DEFAULT_SETTINGS.probe_timeout
        : source.probe_timeout,
    failure_threshold:
      source.failure_threshold === undefined || source.failure_threshold === null
        ? DEFAULT_SETTINGS.failure_threshold
        : source.failure_threshold,
    notify_on_down:
      source.notify_on_down === undefined
        ? DEFAULT_SETTINGS.notify_on_down
        : Boolean(source.notify_on_down),
    notify_on_recovery:
      source.notify_on_recovery === undefined
        ? DEFAULT_SETTINGS.notify_on_recovery
        : Boolean(source.notify_on_recovery),
  };
}

function applySnapshot(snapshot) {
  const data = snapshot && typeof snapshot === "object" ? snapshot : {};
  state.servers = Array.isArray(data.servers) ? data.servers.map(normalizeServer) : [];
  state.statuses = data.states && typeof data.states === "object" ? data.states : {};
  const rawSettings =
    data.settings && typeof data.settings === "object" ? data.settings : {};
  state.settings = normalizeSettings(rawSettings);
  state.meta = data.meta && typeof data.meta === "object" ? data.meta : {};
  state.targets = new Set(
    Array.isArray(rawSettings.target_groups)
      ? rawSettings.target_groups.map((umo) => String(umo || "")).filter(Boolean)
      : [],
  );
  state.templates = {
    down_message:
      typeof rawSettings.down_message === "string" ? rawSettings.down_message : "",
    recovery_message:
      typeof rawSettings.recovery_message === "string" ? rawSettings.recovery_message : "",
  };
  state.savedIds = new Set(state.servers.map((server) => server.id));
  state.loading = false;
  state.loadError = "";
  state.dirty = false;
  renderAll();
}

/* ------------------------------------------------------------------ */
/* Range and status formatting                                         */
/* ------------------------------------------------------------------ */

function frequencyLabel(frequency) {
  return t(`views.servers.frequencies.${frequency}`, {}, String(frequency));
}

function weekdayLabel(day) {
  const key = WEEKDAY_KEYS[day] || "mon";
  return t(`views.servers.weekdays.${key}`, {}, String(day));
}

function describeRange(range) {
  let frequencyText = frequencyLabel(range.frequency);
  if (range.frequency === "weekly") {
    const dayText =
      (range.days || []).map(weekdayLabel).join(t("views.servers.common.listSeparator")) || "—";
    frequencyText = t("views.servers.ranges.weeklyWithDays", { days: dayText });
  }
  let windowText = t("views.servers.ranges.timeRange", {
    start: range.start || "--:--",
    end: range.end || "--:--",
  });
  if (range.start && range.end) {
    if (range.start === range.end) {
      windowText += t("views.servers.ranges.fullDaySuffix");
    } else if (range.end < range.start) {
      windowText += t("views.servers.ranges.overnightSuffix");
    }
  }
  return `${frequencyText} ${windowText}`;
}

function intlLocale() {
  if (state.language === "zh-TW") return "zh-TW";
  if (state.language === "en-US") return "en-US";
  return "zh-CN";
}

function formatTime(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  try {
    return new Intl.DateTimeFormat(intlLocale(), {
      timeZone: state.settings.timezone || undefined,
      dateStyle: "medium",
      timeStyle: "medium",
    }).format(date);
  } catch (error) {
    return date.toLocaleString(intlLocale());
  }
}

function formatLogTime(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  try {
    return new Intl.DateTimeFormat(intlLocale(), {
      timeZone: state.settings.timezone || undefined,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    }).format(date);
  } catch (error) {
    return date.toLocaleString(intlLocale());
  }
}

function statusInfo(status) {
  if (!status) return { label: t("views.servers.status.never"), cls: "muted" };
  if (status.outage) return { label: t("views.servers.status.outage"), cls: "danger" };
  if (status.last_result === "online") {
    return { label: t("views.servers.status.online"), cls: "ok" };
  }
  if (status.last_result === "offline") {
    return { label: t("views.servers.status.offline"), cls: "danger" };
  }
  if (status.last_result === "error") {
    return { label: t("views.servers.status.error"), cls: "warn" };
  }
  return { label: t("views.servers.status.never"), cls: "muted" };
}

function renderServerStatus(container, server) {
  container.replaceChildren();
  const status = state.statuses ? state.statuses[server.id] : null;
  const info = statusInfo(status);
  const scheduleBadge =
    status && status.in_schedule
      ? el("span", {
          class: "badge info",
          text: t("views.servers.status.inSchedule"),
        })
      : el("span", {
          class: "badge muted",
          text: t("views.servers.status.notInSchedule"),
        });
  container.appendChild(
    el(
      "div",
      { class: "status-line" },
      el("span", { class: `badge ${info.cls}`, text: info.label }),
      scheduleBadge,
    ),
  );
  if (!status) {
    container.appendChild(
      el("div", { class: "field-hint", text: t("views.servers.status.noRecord") }),
    );
    return;
  }
  const details = [];
  if (status.outage) {
    details.push(
      t("views.servers.status.outageDetail", {
        time: formatTime(status.outage_started_at),
      }),
    );
  }
  if (status.failures) {
    details.push(t("views.servers.status.failures", { count: status.failures }));
  }
  if (status.last_probe_at) {
    details.push(
      t("views.servers.status.lastProbe", { time: formatTime(status.last_probe_at) }),
    );
  }
  if (status.next_start) {
    details.push(
      t("views.servers.status.nextStart", { time: formatTime(status.next_start) }),
    );
  }
  if (status.last_error || status.last_error_code) {
    details.push(
      t("views.servers.status.message", {
        message: localizedProbeError(
          status.last_error_code,
          status.last_error || t("views.servers.probe.unknownError"),
        ),
      }),
    );
  }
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

function localizedProbeError(code, fallback) {
  if (code) {
    for (const locale of [state.language, "zh-CN", "en-US"]) {
      const value = resolveFromResources(locale, `views.servers.probe.errors.${code}`);
      if (typeof value === "string") return value;
    }
  }
  return fallback || t("views.servers.probe.unknownError");
}

function formatLatencyValue(latencyMs) {
  if (latencyMs === null || latencyMs === undefined) return "";
  return latencyMs >= 100
    ? String(Math.round(latencyMs))
    : String(Math.round(latencyMs * 10) / 10);
}

function probeStatusText(result) {
  const current = result && typeof result === "object" ? result : {};
  const unknownError = t("views.servers.probe.unknownError", {}, "未知错误");
  const errorText = localizedProbeError(
    current.error_code,
    current.error || unknownError,
  );
  if (current.state === "offline") {
    return t("views.servers.probe.offline", { error: errorText });
  }
  if (current.state !== "online") {
    return t("views.servers.probe.error", { error: errorText });
  }
  const parts = [];
  if (current.players !== null && current.players !== undefined) {
    if (current.max_players !== null && current.max_players !== undefined) {
      parts.push(
        t("views.servers.probe.players", {
          players: current.players,
          max: current.max_players,
        }),
      );
    } else {
      parts.push(t("views.servers.probe.playersNoMax", { players: current.players }));
    }
  }
  if (current.map_name) {
    parts.push(t("views.servers.probe.map", { map: current.map_name }));
  }
  if (current.latency_ms !== null && current.latency_ms !== undefined) {
    parts.push(
      t("views.servers.probe.latency", {
        latency: formatLatencyValue(current.latency_ms),
      }),
    );
  }
  return parts.length
    ? parts.join(t("views.servers.common.listSeparator"))
    : t("views.servers.probe.online");
}

/* ------------------------------------------------------------------ */
/* Rendering                                                           */
/* ------------------------------------------------------------------ */

function renderGlobalSettings() {
  const settings = { ...DEFAULT_SETTINGS, ...(state.settings || {}) };
  const disabled = state.loading;
  if (els.settingTimezone) {
    els.settingTimezone.value = settings.timezone ?? "";
    els.settingTimezone.disabled = disabled;
  }
  if (els.settingNotificationLanguage) {
    els.settingNotificationLanguage.value =
      settings.notification_language || DEFAULT_SETTINGS.notification_language;
    els.settingNotificationLanguage.disabled = disabled;
  }
  const numericInputs = [
    [els.settingProbeInterval, "probe_interval"],
    [els.settingProbeTimeout, "probe_timeout"],
    [els.settingFailureThreshold, "failure_threshold"],
  ];
  for (const [input, key] of numericInputs) {
    if (!input) continue;
    input.value = settings[key] ?? "";
    input.disabled = disabled;
  }
  if (els.settingNotifyDown) {
    els.settingNotifyDown.checked = Boolean(settings.notify_on_down);
    els.settingNotifyDown.disabled = disabled;
  }
  if (els.settingNotifyRecovery) {
    els.settingNotifyRecovery.checked = Boolean(settings.notify_on_recovery);
    els.settingNotifyRecovery.disabled = disabled;
  }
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

function splitUmo(umo) {
  const text = String(umo || "");
  const first = text.indexOf(":");
  const second = first >= 0 ? text.indexOf(":", first + 1) : -1;
  if (first < 0 || second < 0) {
    return { platform: text, messageType: "", sessionId: text };
  }
  return {
    platform: text.slice(0, first),
    messageType: text.slice(first + 1, second),
    sessionId: text.slice(second + 1),
  };
}

function normalizeSession(raw) {
  const source = raw && typeof raw === "object" ? raw : {};
  const umo = typeof source.umo === "string" ? source.umo : "";
  const parts = splitUmo(umo);
  const sessionId =
    typeof source.session_id === "string" && source.session_id
      ? source.session_id
      : parts.sessionId;
  return {
    umo,
    platform: typeof source.platform === "string" ? source.platform : parts.platform,
    adapter: typeof source.adapter === "string" ? source.adapter : "",
    message_type:
      typeof source.message_type === "string" ? source.message_type : parts.messageType,
    session_id: sessionId,
    display_name:
      typeof source.display_name === "string" && source.display_name
        ? source.display_name
        : sessionId,
    sources: Array.isArray(source.sources) ? source.sources.map(String) : [],
    missing: Boolean(source.missing),
  };
}

function applySessionsPayload(payload) {
  const data = payload && typeof payload === "object" ? payload : {};
  if (Array.isArray(data.sessions)) {
    state.sessions = data.sessions.map(normalizeSession).filter((session) => session.umo);
  }
  state.sessionsLoaded = true;
  state.sessionsError = "";
}

function allTargetSessions() {
  const sessions = (state.sessions || []).map((session) => normalizeSession(session));
  const known = new Set(sessions.map((session) => session.umo));
  const missing = [];
  for (const umo of state.targets) {
    if (known.has(umo)) continue;
    const parts = splitUmo(umo);
    missing.push(
      normalizeSession({
        umo,
        platform: parts.platform,
        message_type: parts.messageType,
        session_id: parts.sessionId,
        display_name: parts.sessionId || umo,
        missing: true,
      }),
    );
  }
  missing.sort((left, right) => left.umo.localeCompare(right.umo));
  return [...missing, ...sessions];
}

function messageTypeLabel(messageType) {
  if (messageType === "GroupMessage") return t("views.servers.targets.typeGroup");
  if (messageType === "FriendMessage") return t("views.servers.targets.typePrivate");
  return t("views.servers.targets.typeOther");
}

function platformLabel(session) {
  const adapter = session.adapter || "";
  const platform = session.platform || "";
  if (adapter && adapter !== platform) return `${adapter} · ${platform}`;
  return adapter || platform || "—";
}

function filteredTargetSessions(allSessions) {
  const { query, platform, type, status } = state.sessionFilters;
  const keyword = String(query || "")
    .trim()
    .toLowerCase();
  return allSessions.filter((session) => {
    if (platform && session.platform !== platform) return false;
    if (type && session.message_type !== type) return false;
    const selected = state.targets.has(session.umo);
    if (status === "selected" && !selected) return false;
    if (status === "unselected" && selected) return false;
    if (!keyword) return true;
    return [
      session.umo,
      session.display_name,
      session.session_id,
      session.adapter,
      session.platform,
    ].some((value) => String(value || "").toLowerCase().includes(keyword));
  });
}

function renderTargetFilters(allSessions) {
  if (!els.sessionPlatform || !els.sessionType) return;
  const platforms = [
    ...new Set(allSessions.map((session) => session.platform).filter(Boolean)),
  ].sort();
  const platformAdapters = new Map();
  for (const session of allSessions) {
    if (!platformAdapters.has(session.platform) && session.adapter) {
      platformAdapters.set(session.platform, session.adapter);
    }
  }
  els.sessionPlatform.replaceChildren(
    el("option", { value: "", text: t("views.servers.targets.allPlatforms") }),
    ...platforms.map((platform) => {
      const adapter = platformAdapters.get(platform);
      const label = adapter && adapter !== platform ? `${adapter} (${platform})` : platform;
      return el("option", { value: platform, text: label });
    }),
  );
  if (!platforms.includes(state.sessionFilters.platform)) {
    state.sessionFilters.platform = "";
  }
  els.sessionPlatform.value = state.sessionFilters.platform;

  const typeOrder = { GroupMessage: 0, FriendMessage: 1 };
  const types = new Set(["GroupMessage", "FriendMessage"]);
  for (const session of allSessions) {
    if (session.message_type) types.add(session.message_type);
  }
  const orderedTypes = [...types].sort(
    (left, right) =>
      (typeOrder[left] ?? 2) - (typeOrder[right] ?? 2) || left.localeCompare(right),
  );
  els.sessionType.replaceChildren(
    el("option", { value: "", text: t("views.servers.targets.allTypes") }),
    ...orderedTypes.map((value) =>
      el("option", { value, text: messageTypeLabel(value) }),
    ),
  );
  if (!orderedTypes.includes(state.sessionFilters.type)) {
    state.sessionFilters.type = "";
  }
  els.sessionType.value = state.sessionFilters.type;
}

function createSessionRow(session) {
  const selected = state.targets.has(session.umo);
  const checkbox = el("input", {
    type: "checkbox",
    checked: selected,
    "aria-label": session.display_name || session.session_id || session.umo,
  });
  checkbox.addEventListener("change", () => {
    if (checkbox.checked) state.targets.add(session.umo);
    else state.targets.delete(session.umo);
    markDirty();
    renderTargetSessions();
  });
  const badges = [
    el("span", { class: "badge muted", text: platformLabel(session) }),
    el("span", {
      class: `badge ${session.message_type === "GroupMessage" ? "info" : "muted"}`,
      text: messageTypeLabel(session.message_type),
    }),
  ];
  if (session.missing) {
    badges.push(
      el("span", { class: "badge warn", text: t("views.servers.targets.missing") }),
    );
  }
  return el(
    "label",
    {
      class: `session-row${selected ? " selected" : ""}${session.missing ? " missing" : ""}`,
    },
    checkbox,
    el(
      "span",
      { class: "session-main" },
      el("span", {
        class: "session-name",
        text: session.display_name || session.session_id || session.umo,
      }),
      el("span", { class: "session-umo", text: session.umo }),
    ),
    el("span", { class: "session-badges" }, ...badges),
  );
}

function renderTargetSessions() {
  if (!els.sessionList) return;
  const allSessions = allTargetSessions();
  renderTargetFilters(allSessions);

  if (els.targetCount) {
    els.targetCount.className = `badge ${state.targets.size ? "info" : "muted"}`;
    els.targetCount.textContent = state.sessionsLoaded
      ? t("views.servers.targets.count", {
          selected: state.targets.size,
          total: allSessions.length,
        })
      : t("views.servers.targets.loading");
  }
  if (els.sessionStatusTabs) {
    for (const button of els.sessionStatusTabs.querySelectorAll(".target-tab")) {
      const active = button.dataset.status === state.sessionFilters.status;
      button.classList.toggle("active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
    }
  }
  if (els.sessionRefreshHint) {
    els.sessionRefreshHint.textContent =
      state.sessionsRefreshCount === null
        ? ""
        : t("views.servers.targets.refreshDone", { count: state.sessionsRefreshCount });
  }

  els.sessionList.replaceChildren();
  if (!state.sessionsLoaded) {
    els.sessionList.appendChild(
      el("div", { class: "session-empty", text: t("views.servers.targets.loading") }),
    );
    if (els.sessionListFoot) els.sessionListFoot.textContent = "";
    return;
  }
  if (state.sessionsError) {
    els.sessionList.appendChild(
      el("div", {
        class: "session-error",
        text: t("views.servers.targets.error", { error: state.sessionsError }),
      }),
    );
  }

  const filtered = filteredTargetSessions(allSessions);
  const shown = filtered.slice(0, MAX_SESSION_ROWS);
  if (allSessions.length === 0) {
    if (!state.sessionsError) {
      els.sessionList.appendChild(
        el("div", { class: "session-empty", text: t("views.servers.targets.empty") }),
      );
    }
  } else if (filtered.length === 0) {
    els.sessionList.appendChild(
      el("div", {
        class: "session-empty",
        text: t("views.servers.targets.emptyFiltered"),
      }),
    );
  } else {
    for (const session of shown) {
      els.sessionList.appendChild(createSessionRow(session));
    }
    if (filtered.length > MAX_SESSION_ROWS) {
      els.sessionList.appendChild(
        el("div", {
          class: "session-limit",
          text: t("views.servers.targets.limit", { limit: MAX_SESSION_ROWS }),
        }),
      );
    }
  }
  if (els.sessionListFoot) {
    els.sessionListFoot.textContent = t("views.servers.targets.listCount", {
      shown: Math.min(shown.length, MAX_SESSION_ROWS),
      filtered: filtered.length,
      total: allSessions.length,
    });
  }
}

function renderTemplates() {
  const templates = state.templates || {};
  if (els.templateDown) {
    els.templateDown.value = templates.down_message || "";
    els.templateDown.placeholder =
      typeof state.meta.default_down_message === "string"
        ? state.meta.default_down_message
        : "";
  }
  if (els.templateRecovery) {
    els.templateRecovery.value = templates.recovery_message || "";
    els.templateRecovery.placeholder =
      typeof state.meta.default_recovery_message === "string"
        ? state.meta.default_recovery_message
        : "";
  }
  if (els.templatePlaceholderHint) {
    const placeholders = Array.isArray(state.meta.placeholders)
      ? state.meta.placeholders
      : FALLBACK_PLACEHOLDERS;
    els.templatePlaceholderHint.textContent = t(
      "views.servers.templates.placeholders",
      { placeholders: placeholders.map((name) => `{${name}}`).join(" ") },
    );
  }
}

async function loadSessions(refresh = false) {
  try {
    const payload = refresh
      ? await bridge.apiPost("sessions/refresh", { refresh: true })
      : await bridge.apiGet("sessions");
    applySessionsPayload(payload);
    state.sessionsRefreshCount = refresh ? state.sessions.length : null;
    renderTargetSessions();
    return true;
  } catch (error) {
    state.sessionsLoaded = true;
    state.sessionsError = errorMessage(error);
    state.sessionsRefreshCount = null;
    renderTargetSessions();
    return false;
  }
}

/* ------------------------------------------------------------------ */
/* Activity log                                                        */
/* ------------------------------------------------------------------ */

function normalizeLogEntry(raw) {
  const source = raw && typeof raw === "object" ? raw : {};
  const level = LOG_LEVEL_VALUES.includes(source.level) ? source.level : "info";
  return {
    id: typeof source.id === "string" ? source.id : "",
    timestamp: typeof source.timestamp === "string" ? source.timestamp : "",
    level,
    event: typeof source.event === "string" && source.event ? source.event : "unknown",
    server_id: typeof source.server_id === "string" && source.server_id ? source.server_id : null,
    server_name:
      typeof source.server_name === "string" && source.server_name ? source.server_name : null,
    target_umo:
      typeof source.target_umo === "string" && source.target_umo ? source.target_umo : null,
    params:
      source.params && typeof source.params === "object" && !Array.isArray(source.params)
        ? { ...source.params }
        : {},
  };
}

function applyLogsPayload(payload) {
  const data = payload && typeof payload === "object" ? payload : {};
  state.logs = Array.isArray(data.entries) ? data.entries.map(normalizeLogEntry) : [];
  const total = Number(data.total);
  state.logsTotal = Number.isFinite(total) ? Math.max(0, total) : state.logs.length;
  const maxEntries = Number(data.max_entries);
  state.logsMax =
    Number.isFinite(maxEntries) && maxEntries > 0 ? Math.floor(maxEntries) : 500;
  state.logsLoaded = true;
  state.logsError = "";
}

function findLogServer(serverId) {
  if (!serverId) return null;
  return (state.servers || []).find((server) => server.id === serverId) || null;
}

function logServerDisplay(serverId, fallbackName = "") {
  const server = findLogServer(serverId);
  if (server) return server.name || t("views.servers.server.unnamed");
  const label = fallbackName || serverId || "";
  if (!label) return "";
  if (!serverId) return label;
  if (state.savedIds.has(serverId)) return label;
  return `${label} (${t("views.servers.logs.deletedServer")})`;
}

function findLogSession(umo) {
  if (!umo) return null;
  return (state.sessions || []).find((session) => session.umo === umo) || null;
}

function logGroupDisplay(umo) {
  const session = findLogSession(umo);
  if (session) return session.display_name || session.session_id || umo;
  return umo || "";
}

function logGroupOptionLabel(umo) {
  const session = findLogSession(umo);
  if (session && session.display_name) return `${session.display_name} · ${umo}`;
  return umo;
}

function logServerOptions() {
  const options = new Map();
  for (const server of state.servers || []) {
    options.set(server.id, {
      value: server.id,
      label: logServerDisplay(server.id, server.name),
    });
  }
  for (const entry of state.logs || []) {
    if (!entry.server_id || options.has(entry.server_id)) continue;
    options.set(entry.server_id, {
      value: entry.server_id,
      label: logServerDisplay(entry.server_id, entry.server_name),
    });
  }
  return [...options.values()];
}

function logGroupOptions() {
  const options = new Map();
  const add = (umo) => {
    if (!umo || options.has(umo)) return;
    options.set(umo, { value: umo, label: logGroupOptionLabel(umo) });
  };
  for (const umo of state.targets) add(umo);
  for (const entry of state.logs || []) add(entry.target_umo);
  return [...options.values()];
}

function ensureLogSelections() {
  const filters = state.logFilters;
  if (!["all", "server", "group"].includes(filters.scope)) filters.scope = "all";
  if (!Array.isArray(filters.levels)) {
    filters.levels = [...LOG_LEVEL_VALUES];
  } else {
    filters.levels = LOG_LEVEL_VALUES.filter((level) => filters.levels.includes(level));
  }
  if (typeof filters.query !== "string") filters.query = "";
  if (typeof filters.filtersOpen !== "boolean") filters.filtersOpen = false;
  const serverOptions = logServerOptions();
  if (!serverOptions.some((option) => option.value === filters.serverId)) {
    filters.serverId = serverOptions[0] ? serverOptions[0].value : "";
  }
  const groupOptions = logGroupOptions();
  if (!groupOptions.some((option) => option.value === filters.groupUmo)) {
    filters.groupUmo = groupOptions[0] ? groupOptions[0].value : "";
  }
}

function logFiltersActive() {
  const filters = state.logFilters;
  return filters.scope !== "all" || filters.levels.length !== LOG_LEVEL_VALUES.length;
}

function filteredLogEntries() {
  const { scope, serverId, groupUmo, levels, query } = state.logFilters;
  const needle = String(query || "").trim().toLowerCase();
  const visibleLevels = Array.isArray(levels) ? levels : LOG_LEVEL_VALUES;
  return (state.logs || []).filter((entry) => {
    if (!visibleLevels.includes(entry.level)) return false;
    if (scope === "server" && (!serverId || entry.server_id !== serverId)) return false;
    if (scope === "group" && (!groupUmo || entry.target_umo !== groupUmo)) return false;
    if (needle && !logEntrySearchText(entry).includes(needle)) return false;
    return true;
  });
}

function logEntrySearchText(entry) {
  const pieces = [localizeLogMessage(entry), entry.event, entry.level];
  pieces.push(t(`views.servers.logs.levels.${entry.level}`, {}, String(entry.level)));
  if (entry.server_id || entry.server_name) {
    pieces.push(entry.server_id || "", entry.server_name || "");
    pieces.push(logServerDisplay(entry.server_id, entry.server_name));
  }
  if (entry.target_umo) {
    pieces.push(entry.target_umo, logGroupDisplay(entry.target_umo));
  }
  for (const value of Object.values(entry.params || {})) {
    if (value !== null && value !== undefined) pieces.push(String(value));
  }
  return pieces.join(" ").toLowerCase();
}

function localizeLogMessage(entry) {
  const params = { ...(entry.params || {}) };
  if (params.kind) {
    params.kind = t(`views.servers.logs.kinds.${params.kind}`, {}, String(params.kind));
  }
  if (params.error_code && entry.event !== "probe_exception") {
    params.error = localizedProbeError(
      String(params.error_code),
      typeof params.error === "string" ? params.error : "",
    );
  }
  if (entry.server_id || entry.server_name) {
    params.server = logServerDisplay(entry.server_id, entry.server_name);
  }
  if (entry.target_umo) {
    params.group = logGroupDisplay(entry.target_umo);
  }
  const eventKey = entry.event || "unknown";
  const fallback = t(
    "views.servers.logs.unknownEvent",
    { event: eventKey },
    eventKey,
  );
  return t(`views.servers.logs.events.${eventKey}`, params, fallback);
}

function appendHighlightedText(node, text, query) {
  const source = String(text || "");
  if (!query) {
    node.textContent = source;
    return;
  }
  const lowerSource = source.toLowerCase();
  const lowerQuery = query.toLowerCase();
  let cursor = 0;
  let index = lowerSource.indexOf(lowerQuery);
  while (index !== -1) {
    if (index > cursor) {
      node.appendChild(document.createTextNode(source.slice(cursor, index)));
    }
    const highlight = el("span", {
      class: "log-line__highlight",
      text: source.slice(index, index + lowerQuery.length),
    });
    node.appendChild(highlight);
    cursor = index + lowerQuery.length;
    index = lowerSource.indexOf(lowerQuery, cursor);
  }
  if (cursor < source.length) {
    node.appendChild(document.createTextNode(source.slice(cursor)));
  }
}

function logLevelLabel(level) {
  return t(`views.servers.logs.levels.${level}`, {}, String(level));
}

function createLogRow(entry) {
  const level = entry.level || "info";
  const query = String(state.logFilters.query || "").trim();
  const time = el("span", { class: "log-line__time" });
  appendHighlightedText(time, formatLogTime(entry.timestamp), query);
  const levelText = el("span", { class: "log-line__level" });
  appendHighlightedText(levelText, `[${logLevelLabel(level)}]`, query);
  const message = el("span", { class: "log-line__message" });
  appendHighlightedText(message, localizeLogMessage(entry), query);
  return el(
    "pre",
    { class: `log-line log-line--${level}` },
    time,
    levelText,
    message,
  );
}

function fillLogSelect(select, options, selected, placeholder) {
  if (!select) return;
  const nodes = options.map((option) =>
    el("option", { value: option.value, text: option.label }),
  );
  if (!nodes.length) {
    nodes.push(el("option", { value: "", text: placeholder }));
  }
  select.replaceChildren(...nodes);
  select.disabled = options.length === 0;
  select.value = options.some((option) => option.value === selected)
    ? selected
    : options[0]
      ? options[0].value
      : "";
}

function renderLogs() {
  if (!els.logList) return;
  ensureLogSelections();
  const filters = state.logFilters;
  const filterActive = logFiltersActive();

  if (els.logSearch && els.logSearch.value !== filters.query) {
    els.logSearch.value = filters.query;
  }
  if (els.logFilterPanel) els.logFilterPanel.hidden = !filters.filtersOpen;
  if (els.logFilterToggle) {
    els.logFilterToggle.classList.toggle(
      "is-tonal",
      filters.filtersOpen || filterActive,
    );
    els.logFilterToggle.setAttribute("aria-expanded", String(filters.filtersOpen));
  }
  if (els.logFilterActive) els.logFilterActive.hidden = !filterActive;
  if (els.logFilterReset) els.logFilterReset.hidden = !filterActive;
  if (els.logLevels) {
    for (const input of els.logLevels.querySelectorAll("[data-log-level]")) {
      input.checked = filters.levels.includes(input.dataset.logLevel);
    }
  }
  if (els.logScopeOptions) {
    for (const input of els.logScopeOptions.querySelectorAll("[data-log-scope]")) {
      input.checked = input.dataset.logScope === filters.scope;
    }
  }
  if (els.logServerField) els.logServerField.hidden = filters.scope !== "server";
  if (els.logGroupField) els.logGroupField.hidden = filters.scope !== "group";
  fillLogSelect(
    els.logServer,
    logServerOptions(),
    filters.serverId,
    t("views.servers.logs.selectServer"),
  );
  fillLogSelect(
    els.logGroup,
    logGroupOptions(),
    filters.groupUmo,
    t("views.servers.logs.selectGroup"),
  );

  const entries = filteredLogEntries();
  const hasScopeSelection =
    filters.scope === "all" ||
    (filters.scope === "server" && Boolean(filters.serverId)) ||
    (filters.scope === "group" && Boolean(filters.groupUmo));
  let emptyText = "";
  if (state.logsError) {
    emptyText = t("views.servers.logs.error", { error: state.logsError });
  } else if (!state.logsLoaded) {
    emptyText = t("views.servers.logs.loading");
  } else if (!hasScopeSelection) {
    emptyText =
      filters.scope === "group"
        ? t("views.servers.logs.selectGroup")
        : t("views.servers.logs.selectServer");
  } else if (!entries.length) {
    emptyText = state.logsTotal > 0
      ? t("views.servers.logs.emptyFiltered")
      : t("views.servers.logs.empty");
  }

  const terminal = els.logList;
  const previousScrollTop = terminal ? terminal.scrollTop : 0;
  const shouldStickToBottom =
    !terminal ||
    terminal.scrollHeight - terminal.scrollTop - terminal.clientHeight <= 24;
  if (els.logLines) {
    els.logLines.replaceChildren(...[...entries].reverse().map(createLogRow));
    els.logLines.hidden = Boolean(emptyText);
  }
  if (els.logEmpty) {
    els.logEmpty.hidden = !emptyText;
    els.logEmpty.textContent = emptyText;
    els.logEmpty.classList.toggle("error", Boolean(state.logsError));
  }
  if (terminal) {
    if (shouldStickToBottom) {
      terminal.scrollTop = terminal.scrollHeight;
    } else {
      terminal.scrollTop = previousScrollTop;
    }
  }
  if (els.logCount) {
    els.logCount.textContent =
      state.logsLoaded && !state.logsError
        ? t("views.servers.logs.count", {
            shown: entries.length,
            total: state.logsTotal,
            max: state.logsMax,
          })
        : "";
  }
}

function logExportScopeLabel() {
  const filters = state.logFilters;
  const base = t(`views.servers.logs.scopes.${filters.scope}`, {}, filters.scope);
  if (filters.scope === "server" && filters.serverId) {
    return `${base} · ${logServerDisplay(filters.serverId)}`;
  }
  if (filters.scope === "group" && filters.groupUmo) {
    return `${base} · ${logGroupDisplay(filters.groupUmo)}`;
  }
  return base;
}

function buildLogExportContent(entries) {
  const filters = state.logFilters;
  const lines = [
    `# ${t("views.servers.logs.export.title")}`,
    `# ${t("views.servers.logs.export.exportedAt", {
      time: formatLogTime(new Date().toISOString()),
    })}`,
    `# ${t("views.servers.logs.export.scope", { scope: logExportScopeLabel() })}`,
    `# ${t("views.servers.logs.export.levels", {
      levels: filters.levels
        .map(logLevelLabel)
        .join(t("views.servers.common.listSeparator")),
    })}`,
  ];
  const query = String(filters.query || "").trim();
  if (query) {
    lines.push(`# ${t("views.servers.logs.export.query", { query })}`);
  }
  lines.push(
    `# ${t("views.servers.logs.export.count", {
      shown: entries.length,
      total: state.logsTotal,
    })}`,
  );
  lines.push("");
  for (const entry of entries) {
    lines.push(
      `${formatLogTime(entry.timestamp)} [${logLevelLabel(entry.level)}] ${localizeLogMessage(entry)}`,
    );
  }
  return lines.join("\r\n");
}

function logExportFileName() {
  const now = new Date();
  const pad = (value) => String(value).padStart(2, "0");
  const date = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}`;
  const time = `${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`;
  return `schetifer-logs-${date}-${time}.txt`;
}

function exportLogs() {
  if (!state.logsLoaded) {
    showNotice(t("views.servers.logs.export.empty"), "warning");
    return;
  }
  if (state.logsError) {
    showNotice(
      t("views.servers.logs.export.failed", { error: state.logsError }),
      "error",
      false,
    );
    return;
  }
  const entries = [...filteredLogEntries()].reverse();
  if (!entries.length) {
    showNotice(t("views.servers.logs.export.empty"), "warning");
    return;
  }
  try {
    const content = buildLogExportContent(entries);
    const blob = new Blob([`${content}\r\n`], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = logExportFileName();
    link.style.display = "none";
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showNotice(
      t("views.servers.logs.export.success", { count: entries.length }),
      "success",
    );
  } catch (error) {
    showNotice(
      t("views.servers.logs.export.failed", { error: errorMessage(error) }),
      "error",
      false,
    );
  }
}

async function loadLogs() {
  if (state.logsLoading) return false;
  state.logsLoading = true;
  state.logsError = "";
  renderLogs();
  try {
    const payload = await bridge.apiGet("logs");
    applyLogsPayload(payload);
    return true;
  } catch (error) {
    state.logsLoaded = true;
    state.logsError = errorMessage(error);
    return false;
  } finally {
    state.logsLoading = false;
    renderLogs();
  }
}

function configRow(labelText, control, hint, options = {}) {
  const { fieldName = null, stacked = false } = options;
  const attrs = { class: `config-row${stacked ? " config-row--stack" : ""}` };
  if (fieldName) attrs.dataset = { field: fieldName };
  return el(
    "label",
    attrs,
    el(
      "span",
      { class: "config-row-info" },
      el("span", { class: "config-row-label", text: labelText }),
      hint ? el("span", { class: "config-row-hint", text: hint }) : null,
    ),
    el("span", { class: "config-row-control" }, control),
  );
}

function field(name, labelText, control, hint) {
  return configRow(labelText, control, hint, { fieldName: name });
}

function renderRanges(container, server) {
  container.replaceChildren();
  if (!Array.isArray(server.ranges) || server.ranges.length === 0) {
    container.appendChild(
      el("div", {
        class: "empty-inline",
        text: t("views.servers.ranges.empty"),
      }),
    );
    return;
  }
  server.ranges.forEach((range, index) => {
    container.appendChild(createRangeRow(range, index, server, container));
  });
}

function createRangeRow(range, index, server, listContainer) {
  const startInput = el("input", {
    type: "time",
    class: "input",
    value: range.start || "",
    "aria-label": t("views.servers.ranges.start"),
  });
  const endInput = el("input", {
    type: "time",
    class: "input",
    value: range.end || "",
    "aria-label": t("views.servers.ranges.end"),
  });
  const enabledInput = el("input", {
    type: "checkbox",
    class: "switch-input",
    checked: range.enabled,
    "aria-label": t("views.servers.ranges.enabled"),
  });
  const freqSelect = el(
    "select",
    { class: "input", "aria-label": t("views.servers.ranges.frequency") },
    FREQUENCY_VALUES.map((value) =>
      el("option", {
        value,
        selected: (range.frequency || "daily") === value,
        text: frequencyLabel(value),
      }),
    ),
  );
  const summary = el("span", { class: "range-summary" });
  const removeButton = actionButton("delete", t("views.servers.actions.deleteRange"), {
    className: "btn small danger",
  });

  const updateSummary = () => {
    summary.textContent = t("views.servers.ranges.summary", {
      index: index + 1,
      summary: describeRange(range),
    });
  };
  updateSummary();

  let dayInputs = [];
  let dayHint = null;
  const dayGroup = el("div", { class: "range-days" });
  if (range.frequency === "weekly") {
    dayGroup.appendChild(
      el("span", { class: "config-row-label", text: t("views.servers.ranges.weekday") }),
    );
    for (const day of [0, 1, 2, 3, 4, 5, 6]) {
      const checkbox = el("input", {
        type: "checkbox",
        class: "chip-input",
        checked: (range.days || []).includes(day),
      });
      dayInputs.push({ day, checkbox });
      dayGroup.appendChild(
        el(
          "label",
          { class: "chip-check" },
          checkbox,
          el("span", { text: weekdayLabel(day) }),
        ),
      );
    }
    dayHint = el("span", {
      class: "field-hint error",
      text: t("views.servers.ranges.pickOneDay"),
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
      field(null, t("views.servers.ranges.start"), startInput),
      field(null, t("views.servers.ranges.end"), endInput),
      field(null, t("views.servers.ranges.frequency"), freqSelect),
      el(
        "div",
        { class: "config-row range-enabled" },
        el(
          "span",
          { class: "config-row-info" },
          el("span", {
            class: "config-row-label",
            text: t("views.servers.ranges.enabled"),
          }),
        ),
        el(
          "span",
          { class: "config-row-control" },
          el(
            "label",
            { class: "switch-label" },
            enabledInput,
            el("span", { class: "switch-track", "aria-hidden": "true" }),
          ),
        ),
      ),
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
      if (checkbox.checked) days.add(day);
      else days.delete(day);
      range.days = [...days].sort((a, b) => a - b);
      if (dayHint) dayHint.hidden = range.days.length > 0;
      updateSummary();
      markDirty();
    });
  }
  removeButton.addEventListener("click", async () => {
    const currentIndex = server.ranges.indexOf(range);
    const confirmed = await confirmAction(
      t("views.servers.confirm.deleteRange", {
        server: server.name || t("views.servers.server.unnamed"),
        range: currentIndex + 1,
      }),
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
  setCardTestResult(card, t("views.servers.tests.probing"), "info");
  try {
    const response = await bridge.apiPost("probe", {
      server: serializeServer(server),
      timeout: state.settings.probe_timeout,
    });
    const result = response && response.result ? response.result : {};
    const kind =
      result.state === "online" ? "success" : result.state === "offline" ? "error" : "warning";
    setCardTestResult(
      card,
      t("views.servers.tests.probeResult", { status: probeStatusText(result) }),
      kind,
    );
  } catch (error) {
    setCardTestResult(
      card,
      t("views.servers.tests.probeFailed", { error: errorMessage(error) }),
      "error",
    );
  }
}

async function testNotification(server, card, kind) {
  if (!state.savedIds.has(server.id)) {
    setCardTestResult(card, t("views.servers.tests.saveFirst"), "warning");
    return;
  }
  if (state.targets.size === 0) {
    setCardTestResult(card, t("views.servers.tests.noGroups"), "warning");
    return;
  }
  setCardTestResult(card, t("views.servers.tests.sending"), "info");
  try {
    const response = await bridge.apiPost("test-notification", {
      server_id: server.id,
      kind,
    });
    const summary = t("views.servers.tests.sent", {
      sent: response.sent,
      failed: response.failed,
      groups: response.groups,
    });
    setCardTestResult(
      card,
      `${summary}\n\n${response.text || ""}`,
      response.failed > 0 ? "warning" : "success",
    );
  } catch (error) {
    setCardTestResult(
      card,
      t("views.servers.tests.sendFailed", { error: errorMessage(error) }),
      "error",
    );
  }
}

async function withBusy(button, action) {
  if (!button || button.disabled) return;
  const label = button.querySelector(".btn-label") || button;
  const original = label.textContent;
  button.disabled = true;
  label.textContent = t("views.servers.actions.busy", {}, "处理中…");
  try {
    await action();
  } finally {
    button.disabled = false;
    label.textContent = original;
  }
}

function createServerCard(server, index) {
  const title = el("strong", { text: server.name || t("views.servers.server.unnamed") });
  const enabledInput = el("input", {
    type: "checkbox",
    class: "switch-input",
    checked: server.enabled,
    "aria-label": t("views.servers.server.enabled"),
  });
  const saved = state.savedIds.has(server.id);
  const probeButton = actionButton("wifi", t("views.servers.actions.testProbe"), {
    className: "btn small",
  });
  const testDownButton = actionButton("bell", t("views.servers.actions.testDown"), {
    className: "btn small",
    disabled: !saved,
    title: saved ? "" : t("views.servers.actions.saveFirstTooltip"),
  });
  const testRecoveryButton = actionButton(
    "check",
    t("views.servers.actions.testRecovery"),
    {
      className: "btn small",
      disabled: !saved,
      title: saved ? "" : t("views.servers.actions.saveFirstTooltip"),
    },
  );
  const deleteButton = actionButton("delete", t("views.servers.actions.delete"), {
    className: "btn small danger",
  });

  const head = el(
    "div",
    { class: "card-head" },
    el(
      "div",
      { class: "card-title" },
      el("span", {
        class: "badge muted",
        text: t("views.servers.server.indexLabel", { index: index + 1 }),
      }),
      title,
    ),
    el(
      "div",
      { class: "card-actions" },
      el(
        "label",
        { class: "switch-label" },
        enabledInput,
        el("span", { class: "switch-track", "aria-hidden": "true" }),
        el("span", { class: "switch-text", text: t("views.servers.server.enabled") }),
      ),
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
    placeholder: t("views.servers.server.namePlaceholder"),
    autocomplete: "off",
    dataset: { role: "name" },
  });
  const hostInput = el("input", {
    type: "text",
    class: "input",
    value: server.host || "",
    placeholder: t("views.servers.server.hostPlaceholder"),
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
    placeholder: t("views.servers.server.portPlaceholder"),
  });
  const modeSelect = el(
    "select",
    { class: "input" },
    MODE_VALUES.map((value) =>
      el("option", {
        value,
        selected: (server.mode || "ping") === value,
        text: t(`views.servers.modes.${value}`),
      }),
    ),
  );
  const pingSelect = el(
    "select",
    { class: "input" },
    PING_PROTOCOL_VALUES.map((value) =>
      el("option", {
        value,
        selected: (server.ping_protocol || "icmp") === value,
        text: t(`views.servers.pingProtocols.${value}`),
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
  const notificationLanguageSelect = el(
    "select",
    { class: "input" },
    [
      {
        value: "",
        label: t("views.servers.server.notificationLanguageInherit"),
      },
      ...NOTIFICATION_LANGUAGE_OPTIONS,
    ].map((item) =>
      el("option", {
        value: item.value,
        selected: (server.notification_language || "") === item.value,
        text: item.label,
      }),
    ),
  );

  const form = el(
    "div",
    { class: "config-rows" },
    field(null, t("views.servers.server.name"), nameInput),
    field(null, t("views.servers.server.host"), hostInput),
    field("mode", t("views.servers.server.mode"), modeSelect),
    field("port", t("views.servers.server.port"), portInput, t("views.servers.server.portHint")),
    field(
      "game",
      t("views.servers.server.game"),
      gameInput,
      t("views.servers.server.gameHint"),
    ),
    field("ping_protocol", t("views.servers.server.pingProtocol"), pingSelect),
    field(
      "notification_language",
      t("views.servers.server.notificationLanguage"),
      notificationLanguageSelect,
      t("views.servers.server.notificationLanguageHint"),
    ),
  );

  const statusBox = el("div", { class: "server-status" });
  renderServerStatus(statusBox, server);

  const rangesList = el("div", { class: "range-list" });
  const addRangeButton = actionButton("plus", t("views.servers.actions.addRange"), {
    className: "btn small",
  });
  const rangesSection = el(
    "div",
    { class: "ranges-section" },
    el(
      "div",
      { class: "ranges-head" },
      el("h3", { text: t("views.servers.ranges.heading") }),
      addRangeButton,
    ),
    el("div", {
      class: "field-hint",
      text: t("views.servers.ranges.hint"),
    }),
    rangesList,
  );
  renderRanges(rangesList, server);

  const placeholderHint = t("views.servers.custom.placeholders", {
    placeholders: (state.meta.placeholders || FALLBACK_PLACEHOLDERS)
      .map((name) => `{${name}}`)
      .join(" "),
  });
  const downTextArea = el("textarea", {
    class: "input",
    placeholder: state.templates.down_message || "",
    value: server.down_message || "",
  });
  const recoveryTextArea = el("textarea", {
    class: "input",
    placeholder: state.templates.recovery_message || "",
    value: server.recovery_message || "",
  });
  const customSection = el(
    "section",
    { class: "card-extra custom-template" },
    el("h3", {
      class: "custom-template-title",
      text: t("views.servers.custom.details"),
    }),
    el(
      "div",
      { class: "config-rows" },
      configRow(t("views.servers.custom.down"), downTextArea, "", { stacked: true }),
      configRow(t("views.servers.custom.recovery"), recoveryTextArea, "", { stacked: true }),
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
    customSection,
    testResult,
  );

  enabledInput.addEventListener("change", () => {
    server.enabled = enabledInput.checked;
    card.classList.toggle("disabled", !server.enabled);
    markDirty();
  });
  nameInput.addEventListener("input", () => {
    server.name = nameInput.value;
    title.textContent = server.name || t("views.servers.server.unnamed");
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
  notificationLanguageSelect.addEventListener("change", () => {
    server.notification_language = notificationLanguageSelect.value;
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
      t("views.servers.confirm.deleteServer", {
        server: server.name || t("views.servers.server.unnamed"),
      }),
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
      els.empty.textContent = t("views.servers.notices.loading");
    } else if (state.loadError) {
      els.empty.textContent = t("views.servers.notices.loadError", {
        error: state.loadError,
      });
    } else {
      els.empty.textContent = t("views.servers.notices.noServers");
    }
  } else {
    els.empty.hidden = true;
  }
  servers.forEach((server, index) => {
    els.servers.appendChild(createServerCard(server, index));
  });
}

function renderAll() {
  renderStaticI18n();
  renderLanguageSelector();
  renderGlobalSettings();
  renderTargetSessions();
  renderTemplates();
  renderPlaceholders();
  renderGamedigDatalist();
  renderServers();
  renderLogs();
  updateSaveButton();
}

function validateGlobalSettings(errors) {
  const timezone = String(state.settings.timezone || "").trim();
  if (timezone) {
    try {
      new Intl.DateTimeFormat("en-US", { timeZone: timezone }).format(new Date());
    } catch (error) {
      errors.push(t("views.servers.errors.invalidTimezone"));
    }
  }
  for (const field of NUMERIC_SETTING_FIELDS) {
    const value = Number(state.settings[field.key]);
    if (!Number.isInteger(value) || value < field.min || value > field.max) {
      errors.push(
        t("views.servers.errors.invalidNumber", {
          field: t(field.labelKey),
          min: field.min,
          max: field.max,
        }),
      );
    }
  }
}

function validateBeforeSave() {
  const errors = [];
  state.servers.forEach((server, serverIndex) => {
    const index = serverIndex + 1;
    if (!String(server.name || "").trim()) {
      errors.push(t("views.servers.errors.nameRequired", { index }));
    }
    if (!String(server.host || "").trim()) {
      errors.push(t("views.servers.errors.hostRequired", { index }));
    }
    const port = server.port;
    if (server.mode === "gamedig" || (server.mode === "ping" && server.ping_protocol === "tcp")) {
      if (
        port === null ||
        port === "" ||
        !Number.isInteger(Number(port)) ||
        Number(port) < 1 ||
        Number(port) > 65535
      ) {
        errors.push(t("views.servers.errors.portRequired", { index }));
      }
    }
    if (server.mode === "gamedig" && !String(server.game || "").trim()) {
      errors.push(t("views.servers.errors.gameRequired", { index }));
    }
    (server.ranges || []).forEach((range, rangeIndex) => {
      const rangeNumber = rangeIndex + 1;
      if (!range.start || !range.end) {
        errors.push(
          t("views.servers.errors.rangeTimeRequired", {
            index,
            range: rangeNumber,
          }),
        );
      }
      if (range.frequency === "weekly" && (!range.days || range.days.length === 0)) {
        errors.push(
          t("views.servers.errors.weeklyDayRequired", {
            index,
            range: rangeNumber,
          }),
        );
      }
    });
  });
  validateGlobalSettings(errors);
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
      settings: {
        target_groups: [...state.targets],
        timezone: String(state.settings.timezone || "").trim(),
        notification_language:
          state.settings.notification_language || DEFAULT_SETTINGS.notification_language,
        probe_interval: Number(state.settings.probe_interval),
        probe_timeout: Number(state.settings.probe_timeout),
        failure_threshold: Number(state.settings.failure_threshold),
        notify_on_down: Boolean(state.settings.notify_on_down),
        notify_on_recovery: Boolean(state.settings.notify_on_recovery),
        down_message: state.templates.down_message || "",
        recovery_message: state.templates.recovery_message || "",
      },
    });
    if (result && result.snapshot) {
      applySnapshot(result.snapshot);
    } else {
      await loadSnapshot();
    }
    if (state.activeSection === "logs") {
      await loadLogs();
    }
    showNotice(t("views.servers.notices.saved"), "success");
  } catch (error) {
    showNotice(
      t("views.servers.notices.saveFailed", { error: errorMessage(error) }),
      "error",
      false,
    );
  } finally {
    state.saving = false;
    updateSaveButton();
  }
}

async function loadPageData() {
  const snapshotOk = await loadSnapshot();
  await loadSessions(false);
  return snapshotOk;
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
    showNotice(
      t("views.servers.notices.loadFailed", { error: state.loadError }),
      "error",
      false,
    );
    return false;
  }
}

function bindStaticHandlers() {
  els.languageSelect.addEventListener("change", () => {
    setPageLanguage(els.languageSelect.value, true);
  });
  document.querySelectorAll(".settings-nav__item").forEach((button) => {
    button.addEventListener("click", () => {
      const section = button.dataset.section || "global";
      setActiveSection(section);
      if (section === "logs") {
        loadLogs();
      }
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  });
  setActiveSection(state.activeSection || "global");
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
      const confirmed = await confirmAction(t("views.servers.confirm.reload"));
      if (!confirmed) return;
    }
    await loadPageData();
    if (state.activeSection === "logs") {
      await loadLogs();
    }
  });

  if (els.sessionSearch) {
    els.sessionSearch.addEventListener("input", () => {
      state.sessionFilters.query = els.sessionSearch.value;
      renderTargetSessions();
    });
  }
  if (els.sessionPlatform) {
    els.sessionPlatform.addEventListener("change", () => {
      state.sessionFilters.platform = els.sessionPlatform.value;
      renderTargetSessions();
    });
  }
  if (els.sessionType) {
    els.sessionType.addEventListener("change", () => {
      state.sessionFilters.type = els.sessionType.value;
      renderTargetSessions();
    });
  }
  if (els.sessionStatusTabs) {
    els.sessionStatusTabs.addEventListener("click", (event) => {
      const button =
        event.target && typeof event.target.closest === "function"
          ? event.target.closest(".target-tab")
          : null;
      if (!button) return;
      state.sessionFilters.status = button.dataset.status || "all";
      renderTargetSessions();
    });
  }
  if (els.sessionSelectAll) {
    els.sessionSelectAll.addEventListener("click", () => {
      let changed = false;
      for (const session of filteredTargetSessions(allTargetSessions())) {
        if (!state.targets.has(session.umo)) {
          state.targets.add(session.umo);
          changed = true;
        }
      }
      if (changed) {
        markDirty();
        renderTargetSessions();
      }
    });
  }
  if (els.sessionClear) {
    els.sessionClear.addEventListener("click", () => {
      if (state.targets.size === 0) return;
      state.targets.clear();
      markDirty();
      renderTargetSessions();
    });
  }
  if (els.sessionRefresh) {
    els.sessionRefresh.addEventListener("click", async () => {
      await withBusy(els.sessionRefresh, async () => {
        await loadSessions(true);
      });
    });
  }
  if (els.logFilterToggle) {
    els.logFilterToggle.addEventListener("click", () => {
      state.logFilters.filtersOpen = !state.logFilters.filtersOpen;
      renderLogs();
    });
  }
  if (els.logScopeOptions) {
    els.logScopeOptions.addEventListener("change", (event) => {
      const input =
        event.target && typeof event.target.closest === "function"
          ? event.target.closest("[data-log-scope]")
          : null;
      if (!input || !input.checked) return;
      state.logFilters.scope = input.dataset.logScope || "all";
      renderLogs();
    });
  }
  if (els.logLevels) {
    els.logLevels.addEventListener("change", () => {
      state.logFilters.levels = LOG_LEVEL_VALUES.filter((level) => {
        const input = els.logLevels.querySelector(
          `[data-log-level="${level}"]`,
        );
        return Boolean(input && input.checked);
      });
      renderLogs();
    });
  }
  if (els.logFilterReset) {
    els.logFilterReset.addEventListener("click", () => {
      state.logFilters.levels = [...LOG_LEVEL_VALUES];
      state.logFilters.scope = "all";
      state.logFilters.serverId = "";
      state.logFilters.groupUmo = "";
      renderLogs();
    });
  }
  if (els.logSearch) {
    els.logSearch.addEventListener("input", () => {
      state.logFilters.query = els.logSearch.value;
      renderLogs();
    });
  }
  if (els.logServer) {
    els.logServer.addEventListener("change", () => {
      state.logFilters.serverId = els.logServer.value;
      renderLogs();
    });
  }
  if (els.logGroup) {
    els.logGroup.addEventListener("change", () => {
      state.logFilters.groupUmo = els.logGroup.value;
      renderLogs();
    });
  }
  if (els.logExport) {
    els.logExport.addEventListener("click", () => {
      exportLogs();
    });
  }
  if (els.logRefresh) {
    els.logRefresh.addEventListener("click", async () => {
      await withBusy(els.logRefresh, async () => {
        await loadLogs();
      });
    });
  }
  if (els.templateDown) {
    els.templateDown.addEventListener("input", () => {
      state.templates.down_message = els.templateDown.value;
      markDirty();
    });
  }
  if (els.templateRecovery) {
    els.templateRecovery.addEventListener("input", () => {
      state.templates.recovery_message = els.templateRecovery.value;
      markDirty();
    });
  }

  const bindInputSetting = (element, key) => {
    if (!element) return;
    element.addEventListener("input", () => {
      state.settings[key] = element.value;
      markDirty();
    });
  };
  bindInputSetting(els.settingTimezone, "timezone");
  bindInputSetting(els.settingProbeInterval, "probe_interval");
  bindInputSetting(els.settingProbeTimeout, "probe_timeout");
  bindInputSetting(els.settingFailureThreshold, "failure_threshold");
  if (els.settingNotificationLanguage) {
    els.settingNotificationLanguage.addEventListener("change", () => {
      state.settings.notification_language = els.settingNotificationLanguage.value;
      markDirty();
    });
  }

  const bindCheckboxSetting = (element, key) => {
    if (!element) return;
    element.addEventListener("change", () => {
      state.settings[key] = element.checked;
      markDirty();
    });
  };
  bindCheckboxSetting(els.settingNotifyDown, "notify_on_down");
  bindCheckboxSetting(els.settingNotifyRecovery, "notify_on_recovery");

  window.addEventListener("beforeunload", (event) => {
    if (!state.dirty) return;
    event.preventDefault();
    event.returnValue = "";
  });
}

async function init() {
  cacheElements();
  renderStaticIcons();
  if (!bridge) {
    state.loading = false;
    if (els.empty) {
      els.empty.hidden = false;
      els.empty.textContent = "无法加载插件页面。";
    }
    showNotice(
      "无法连接到 AstrBot 插件页面 Bridge。请从 AstrBot WebUI 的插件页面打开此页。",
      "error",
      false,
    );
    return;
  }
  try {
    const context = await bridge.ready();
    applyBridgeContext(context, { force: true });
    bindStaticHandlers();
    bridge.onContext((nextContext) => applyBridgeContext(nextContext));
    await loadPageData();
  } catch (error) {
    state.loading = false;
    state.loadError = errorMessage(error);
    if (hasPageTranslations()) {
      renderAll();
      showNotice(
        t("views.servers.notices.initFailed", { error: state.loadError }),
        "error",
        false,
      );
    } else {
      if (els.empty) {
        els.empty.hidden = false;
        els.empty.textContent = "无法加载插件页面。";
      }
      showNotice(`无法初始化插件页面：${state.loadError}`, "error", false);
    }
  }
}

init();
