from __future__ import annotations

import re
from pathlib import Path

from astrbot_plugin_schetifer import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_metadata_declares_name_and_view() -> None:
    metadata = (ROOT / "metadata.yaml").read_text(encoding="utf-8")
    assert "name: astrbot_plugin_schetifer\n" in metadata
    assert f'version: "{__version__}"' in metadata
    assert "views:" in metadata
    assert "- name: servers" in metadata
    assert "target: plugin_page" in metadata
    assert "icon: views/servers/icon.svg" in metadata


def test_main_plugin_name_matches_metadata() -> None:
    main_source = (ROOT / "main.py").read_text(encoding="utf-8")
    match = re.search(r'^PLUGIN_NAME = "([^"]+)"', main_source, re.MULTILINE)
    assert match, "PLUGIN_NAME not found in main.py"
    assert match.group(1) == "astrbot_plugin_schetifer"


def test_view_files_exist() -> None:
    view_dir = ROOT / "views" / "servers"
    index = (view_dir / "index.html").read_text(encoding="utf-8")
    assert "app.js" in index
    assert "style.css" in index
    assert 'id="servers"' in index
    assert 'id="save-button"' in index
    assert 'id="confirm-dialog"' in index
    assert 'id="confirm-overlay"' in index
    for element_id in (
        "setting-timezone",
        "setting-notification-language",
        "setting-probe-interval",
        "setting-probe-timeout",
        "setting-failure-threshold",
        "setting-notify-down",
        "setting-notify-recovery",
        "target-count",
        "session-search",
        "session-platform",
        "session-type",
        "session-status-tabs",
        "session-select-all",
        "session-clear",
        "session-refresh",
        "session-list",
        "log-console",
        "log-filter-toggle",
        "log-filter-panel",
        "log-levels",
        "log-scope-options",
        "log-search",
        "log-server",
        "log-group",
        "log-export",
        "log-refresh",
        "log-list",
        "log-lines",
        "log-empty",
        "log-count",
        "template-down",
        "template-recovery",
    ):
        assert f'id="{element_id}"' in index
    assert (view_dir / "app.js").is_file()
    assert (view_dir / "style.css").is_file()
    assert (view_dir / "icon.svg").is_file()
    assert (ROOT / "logo.png").is_file()


def test_global_settings_are_not_configured_in_astrbot_plugin_config() -> None:
    assert not (ROOT / "config.schema.json").exists()
    js = (ROOT / "views" / "servers" / "app.js").read_text(encoding="utf-8")
    assert "settings: {" in js
    assert "setting-timezone" in js


def test_requirements_declare_monitor_dependencies() -> None:
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "gamedig" in requirements
    assert "icmplib" in requirements


def test_view_exposes_target_session_and_template_editing() -> None:
    js = (ROOT / "views" / "servers" / "app.js").read_text(encoding="utf-8")
    for needle in (
        "sessions/refresh",
        "target_groups",
        "notification_language",
        "allTargetSessions",
        "filteredTargetSessions",
        "renderTargetSessions",
        "renderTemplates",
    ):
        assert needle in js
    html = (ROOT / "views" / "servers" / "index.html").read_text(encoding="utf-8")
    assert "views.servers.targets.title" in html
    assert "views.servers.templates.title" in html


def test_view_exposes_activity_log_tab_and_filters() -> None:
    html = (ROOT / "views" / "servers" / "index.html").read_text(encoding="utf-8")
    for needle in (
        'data-section="logs"',
        'data-section-panel="logs"',
        'data-log-scope="all"',
        'data-log-scope="server"',
        'data-log-scope="group"',
        'data-log-level="info"',
        'data-log-level="warning"',
        'data-log-level="error"',
        'id="log-console"',
        'id="log-filter-toggle"',
        'id="log-filter-panel"',
        'id="log-search"',
        'id="log-export"',
        'id="log-filter-active"',
        'data-icon="filter"',
        'data-icon="download"',
        'data-icon="search"',
        'id="log-list"',
        'id="log-lines"',
        'id="log-empty"',
    ):
        assert needle in html
    assert html.index('id="log-filter-panel"') < html.index('id="log-list"')

    app = (ROOT / "views" / "servers" / "app.js").read_text(encoding="utf-8")
    for needle in (
        'bridge.apiGet("logs")',
        "loadLogs",
        "filteredLogEntries",
        "localizeLogMessage",
        "appendHighlightedText",
        "logFiltersActive",
        "state.logFilters.query",
        "filters.levels",
        "filtersOpen",
        "formatLogTime",
        "[...entries].reverse().map(createLogRow)",
        "buildLogExportContent",
        "exportLogs",
        "logExportFileName",
        "URL.createObjectURL",
        "text/plain;charset=utf-8",
        "download:",
        "entry.server_id",
        "entry.target_umo",
        "views.servers.logs.events",
    ):
        assert needle in app

    css = (ROOT / "views" / "servers" / "style.css").read_text(encoding="utf-8")
    for needle in (
        ".log-console {",
        ".log-console__controls {",
        ".log-filter-toggle {",
        ".log-filter-panel {",
        ".log-filter-panel__body {",
        ".log-search {",
        ".log-terminal {",
        "background: #17191c;",
        "grid-template-columns: max-content max-content minmax(0, 1fr);",
        "#67b7dc",
        "#d4ad45",
        "#df6262",
        ".log-line__highlight {",
        "background: rgba(255, 213, 79, 0.35);",
    ):
        assert needle in css


def test_logo_png_is_256_square_rgba() -> None:
    import struct

    data = (ROOT / "logo.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height, bit_depth, color_type = struct.unpack(">IIBB", data[16:26])
    assert (width, height) == (256, 256)
    assert bit_depth == 8
    assert color_type == 6  # RGBA, transparent rounded corners
    icon = (ROOT / "views" / "servers" / "icon.svg").read_text(encoding="utf-8")
    assert 'fill="#ffffff"' in icon
    assert 'aria-label="Scheduled server restart notification"' in icon


def test_view_uses_unified_theme_color_and_consistent_icons() -> None:
    css = (ROOT / "views" / "servers" / "style.css").read_text(encoding="utf-8")
    assert "--primary: var(--astrbot-color-primary, #3c96ca)" in css
    assert "--info: var(--primary)" in css
    assert "#3b82f6" not in css
    assert "#1d4ed8" not in css
    assert ".btn:not(.primary):not(.danger) .btn-icon" in css

    app = (ROOT / "views" / "servers" / "app.js").read_text(encoding="utf-8")
    assert 'actionButton("wifi"' in app
    assert 'actionButton("bell"' in app
    assert "done_all:" in app

    html = (ROOT / "views" / "servers" / "index.html").read_text(encoding="utf-8")
    assert 'data-icon="done_all"' in html

    icon = (ROOT / "views" / "servers" / "icon.svg").read_text(encoding="utf-8")
    assert "#3c96ca" in icon


def test_language_selector_has_no_visible_label_and_selects_share_arrow() -> None:
    html = (ROOT / "views" / "servers" / "index.html").read_text(encoding="utf-8")
    assert 'id="language-select"' in html
    assert 'class="language-label"' not in html
    assert 'data-i18n-aria-label="views.servers.language.label"' in html

    css = (ROOT / "views" / "servers" / "style.css").read_text(encoding="utf-8")
    assert "--select-arrow:" in css
    assert "select.input {" in css
    assert "appearance: none;" in css
    assert "background-position: right 8px center;" in css
    assert "background-size: 16px 16px;" in css


def test_view_uses_astrbot_system_settings_layout() -> None:
    html = (ROOT / "views" / "servers" / "index.html").read_text(encoding="utf-8")
    for needle in (
        "settings-page",
        "settings-page__title",
        "settings-layout",
        "settings-nav",
        "settings-nav__item--divider",
        "settings-section",
        "settings-section__title",
        "settings-list-card",
        "system-config-group__title",
        'data-section="global"',
        'data-section-panel="global"',
        'class="fab primary"',
    ):
        assert needle in html

    css = (ROOT / "views" / "servers" / "style.css").read_text(encoding="utf-8")
    for needle in (
        ".settings-page {",
        "width: min(100%, 940px);",
        "padding: 36px 18px 112px;",
        "font-size: 1.72rem;",
        ".settings-layout {",
        "grid-template-columns: 126px minmax(0, 1fr);",
        "gap: 34px;",
        ".settings-section__title {",
        ".settings-list-card,",
        ".system-config-group__title {",
        ".config-row {",
        ".config-row-control",
        ".unsaved-changes-pill",
        "grid-template-rows: auto minmax(0, 1fr);",
    ):
        assert needle in css

    assert "config-workspace" not in html
    assert "config-workspace" not in css

    app = (ROOT / "views" / "servers" / "app.js").read_text(encoding="utf-8")
    assert "setActiveSection" in app
    assert "settings-nav__item--active" in app
    assert "config-row" in app
    assert "config-workspace" not in app


def test_view_uses_astrbot_panel_fonts() -> None:
    html = (ROOT / "views" / "servers" / "index.html").read_text(encoding="utf-8")
    assert (
        "https://fonts.googleapis.com/css2?family=Outfit&family=Noto+Sans:wght@100..900&display=swap"
        in html
    )

    css = (ROOT / "views" / "servers" / "style.css").read_text(encoding="utf-8")
    assert '"Outfit", "Noto Sans"' in css
    assert "--astrbot-font-cjk-sans" in css
    assert '"Noto Sans TC"' not in css
    assert '"PingFang TC"' not in css
    assert '"Microsoft JhengHei"' not in css


def test_view_uses_astrbot_panel_control_details() -> None:
    html = (ROOT / "views" / "servers" / "index.html").read_text(encoding="utf-8")
    assert 'class="switch-track"' in html
    assert 'data-icon="alert-circle-outline"' in html

    css = (ROOT / "views" / "servers" / "style.css").read_text(encoding="utf-8")
    for needle in (
        "--config-radius-control: var(--astrbot-radius-control, 12px);",
        "--config-radius-card: var(--astrbot-radius-card, 20px);",
        "grid-template-columns: minmax(0, 1fr) minmax(180px, 34%);",
        "--danger: var(--astrbot-color-error, #b91c1c);",
        "var(--astrbot-color-darkprimary",
        ".switch-track::after",
        "background: color-mix(in srgb, var(--primary) 12%, transparent);",
        "flex-flow: row wrap;",
    ):
        assert needle in css

    app = (ROOT / "views" / "servers" / "app.js").read_text(encoding="utf-8")
    assert "themeColors.darkprimary" in app


def test_server_custom_templates_are_always_visible_and_padded() -> None:
    app = (ROOT / "views" / "servers" / "app.js").read_text(encoding="utf-8")
    assert "customDetails" not in app
    assert "const customSection = el(" in app
    assert 'class: "custom-template-title"' in app

    css = (ROOT / "views" / "servers" / "style.css").read_text(encoding="utf-8")
    assert ".server-card {\n  padding-bottom: 16px;\n}" in css
    assert ".custom-template-title {" in css


def test_save_button_matches_astrbot_fab_and_hides_on_logs() -> None:
    css = (ROOT / "views" / "servers" / "style.css").read_text(encoding="utf-8")
    fab = css.split(".fab {", 1)[1].split("}", 1)[0]
    assert "width: 58px;" in fab
    assert "height: 58px;" in fab
    assert "border-radius: var(--config-radius-control);" in fab
    assert "border-radius: 50%;" not in fab

    app = (ROOT / "views" / "servers" / "app.js").read_text(encoding="utf-8")
    assert 'const SAVE_SECTIONS = new Set(["global", "targets", "templates", "servers"]);' in app
    assert "els.saveButton.hidden = !canSave;" in app
    assert "els.dirtyIndicator.hidden = true;" in app
    assert "updateSaveButton();\n}" in app


def test_mobile_target_tabs_use_a_full_width_material_segmented_control() -> None:
    css = (ROOT / "views" / "servers" / "style.css").read_text(encoding="utf-8")
    assert ".target-tabs {\n  display: inline-flex;" in css
    assert "height: 36px;" in css
    mobile = css.split("@media (max-width: 720px)", 1)[1].split("@media", 1)[0]
    assert ".target-tabs {\n    display: flex;\n    width: 100%;\n    height: 40px;" in mobile
    assert ".target-tab {\n    flex: 1 1 0;" in mobile
