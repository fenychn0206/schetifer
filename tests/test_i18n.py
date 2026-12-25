from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from astrbot_plugin_schetifer import activity_log as activity_log_module

ROOT = Path(__file__).resolve().parents[1]
I18N_DIR = ROOT / ".astrbot-plugin" / "i18n"
LOCALES = ("zh-CN", "zh-TW", "en-US")
PLACEHOLDER_PATTERN = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def load_locale(locale: str) -> dict[str, Any]:
    return json.loads((I18N_DIR / f"{locale}.json").read_text(encoding="utf-8"))


def flatten(value: Any, prefix: str = "") -> dict[str, Any]:
    if not isinstance(value, dict):
        return {prefix: value}
    result: dict[str, Any] = {}
    for key, item in value.items():
        path = f"{prefix}.{key}" if prefix else key
        result.update(flatten(item, path))
    return result


def test_locale_files_exist_and_are_objects() -> None:
    names = sorted(path.name for path in I18N_DIR.glob("*.json"))
    assert names == ["en-US.json", "zh-CN.json", "zh-TW.json"]
    for locale in LOCALES:
        assert isinstance(load_locale(locale), dict)


def test_locale_key_sets_match() -> None:
    flat = {locale: flatten(load_locale(locale)) for locale in LOCALES}
    base_keys = set(flat["zh-CN"])
    for locale in ("zh-TW", "en-US"):
        assert set(flat[locale]) == base_keys, f"{locale} keys differ from zh-CN"
    for key in base_keys:
        for locale in LOCALES:
            value = flat[locale][key]
            assert isinstance(value, str), f"{locale}:{key} must be a string"
            assert value.strip(), f"{locale}:{key} must not be blank"


def test_placeholders_match_between_locales() -> None:
    flat = {locale: flatten(load_locale(locale)) for locale in LOCALES}
    for key in flat["zh-CN"]:
        expected = set(PLACEHOLDER_PATTERN.findall(flat["zh-CN"][key]))
        for locale in ("zh-TW", "en-US"):
            actual = set(PLACEHOLDER_PATTERN.findall(flat[locale][key]))
            assert actual == expected, f"placeholder mismatch for {key} in {locale}"


def test_metadata_and_view_translations_present() -> None:
    for locale in LOCALES:
        data = load_locale(locale)
        assert data["metadata"]["display_name"]
        assert data["metadata"]["short_desc"]
        assert data["metadata"]["desc"]
        assert data["views"]["servers"]["title"]
        assert data["views"]["servers"]["description"]
    assert load_locale("zh-CN")["metadata"]["display_name"] == "服务器定时重启通知"
    assert load_locale("zh-TW")["metadata"]["display_name"] == "伺服器定時重啟通知"
    assert load_locale("en-US")["metadata"]["display_name"] == "Scheduled Server Restart Notifier"
    assert load_locale("zh-CN")["views"]["servers"]["title"] == "服务器重启通知配置"
    assert load_locale("zh-TW")["views"]["servers"]["title"] == "伺服器重啟通知設定"
    assert (
        load_locale("en-US")["views"]["servers"]["title"] == "Server restart notification settings"
    )


def test_metadata_yaml_defaults_are_simplified_chinese() -> None:
    metadata = (ROOT / "metadata.yaml").read_text(encoding="utf-8")
    assert "display_name: 服务器定时重启通知\n" in metadata
    assert "short_desc: 计划时段服务器重启／恢复通知\n" in metadata
    assert "title: 服务器重启通知配置\n" in metadata
    assert "description: 管理要监控的服务器、重启计划、广播目标会话与全局通知模板\n" in metadata
    # The public default should not fall back to the Traditional Chinese copy.
    assert "伺服器" not in metadata
    assert "重啟" not in metadata


def _flat_zh_cn() -> dict[str, Any]:
    return flatten(load_locale("zh-CN"))


def test_view_html_i18n_keys_exist_in_all_locales() -> None:
    html = (ROOT / "views" / "servers" / "index.html").read_text(encoding="utf-8")
    keys = set(re.findall(r'data-i18n(?:-aria-label|-placeholder)?="([^"]+)"', html))
    assert keys
    flat = {locale: flatten(load_locale(locale)) for locale in LOCALES}
    for key in keys:
        for locale in LOCALES:
            assert key in flat[locale], f"index.html uses missing key {key} in {locale}"


def test_app_js_literal_view_keys_exist_in_all_locales() -> None:
    source = (ROOT / "views" / "servers" / "app.js").read_text(encoding="utf-8")
    keys = set(re.findall(r'\bt\("(views\.servers\.[A-Za-z0-9_.]+)"', source))
    assert keys
    flat = {locale: flatten(load_locale(locale)) for locale in LOCALES}
    for key in keys:
        for locale in LOCALES:
            assert key in flat[locale], f"app.js uses missing key {key} in {locale}"


def test_dynamic_view_keys_exist_in_all_locales() -> None:
    flat = {locale: flatten(load_locale(locale)) for locale in LOCALES}
    dynamic_keys = [
        *(
            f"views.servers.frequencies.{value}"
            for value in ("daily", "weekdays", "weekends", "weekly")
        ),
        *(f"views.servers.modes.{value}" for value in ("ping", "gamedig")),
        *(f"views.servers.pingProtocols.{value}" for value in ("icmp", "tcp")),
        *(
            f"views.servers.weekdays.{value}"
            for value in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
        ),
    ]
    for key in dynamic_keys:
        for locale in LOCALES:
            assert key in flat[locale], f"missing dynamic key {key} in {locale}"


def test_page_uses_bridge_context_and_local_language_selector() -> None:
    source = (ROOT / "views" / "servers" / "app.js").read_text(encoding="utf-8")
    html = (ROOT / "views" / "servers" / "index.html").read_text(encoding="utf-8")
    assert "bridge.onContext" in source
    assert "bridge.ready()" in source
    assert "context.i18n" in source
    assert 'id="language-select"' in html
    for locale in LOCALES:
        assert f'<option value="{locale}">' in html
    assert "data-i18n" in html
    assert "window.confirm" not in source
    assert "showModal" not in source


def test_html_fallback_copy_is_simplified_chinese() -> None:
    html = (ROOT / "views" / "servers" / "index.html").read_text(encoding="utf-8")
    assert "服务器重启通知配置" in html
    assert "重新载入" in html
    assert "保存更改" in html
    assert "通知模板占位符" in html
    assert "探测与通知" in html
    assert "单次探测超时（秒）" in html
    for traditional in (
        "伺服器",
        "重新載入",
        "儲存變更",
        "通知模板佔位符",
        "開始重啟",
        "探測與通知",
    ):
        assert traditional not in html


def test_probe_error_codes_have_translations() -> None:
    source = (ROOT / "astrbot_plugin_schetifer" / "monitor.py").read_text(encoding="utf-8")
    codes = set(re.findall(r'"((?:tcp|icmp|gamedig|unknown|unexpected)_[a-z0-9_]+)"', source))
    assert codes
    flat = {locale: flatten(load_locale(locale)) for locale in LOCALES}
    for code in codes:
        key = f"views.servers.probe.errors.{code}"
        for locale in LOCALES:
            assert key in flat[locale], f"missing probe error translation {key} in {locale}"


def test_activity_log_events_and_levels_have_translations() -> None:
    flat = {locale: flatten(load_locale(locale)) for locale in LOCALES}
    events = {
        value
        for name, value in vars(activity_log_module).items()
        if name.startswith("LOG_EVENT_") and isinstance(value, str)
    }
    levels = {
        value
        for name, value in vars(activity_log_module).items()
        if name.startswith("LOG_LEVEL_") and isinstance(value, str)
    }
    assert events
    assert levels == {"info", "warning", "error"}
    for event in events:
        key = f"views.servers.logs.events.{event}"
        for locale in LOCALES:
            assert key in flat[locale], f"missing activity log translation {key} in {locale}"
    for level in levels:
        key = f"views.servers.logs.levels.{level}"
        for locale in LOCALES:
            assert key in flat[locale], f"missing activity log level translation {key} in {locale}"
