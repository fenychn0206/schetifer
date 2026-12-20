from __future__ import annotations

import json
import re
from pathlib import Path

from astrbot_plugin_schetifer import __version__
from astrbot_plugin_schetifer.models import DEFAULT_DOWN_MESSAGE, DEFAULT_RECOVERY_MESSAGE

ROOT = Path(__file__).resolve().parents[1]


def test_config_schema_has_expected_fields() -> None:
    schema = json.loads((ROOT / "config.schema.json").read_text(encoding="utf-8"))
    for key in (
        "target_groups",
        "timezone",
        "probe_interval",
        "probe_timeout",
        "failure_threshold",
        "notify_on_down",
        "notify_on_recovery",
        "down_message",
        "recovery_message",
    ):
        assert key in schema
    assert schema["target_groups"]["type"] == "list"
    assert schema["target_groups"]["_special"] == "umo"
    assert schema["target_groups"]["default"] == []
    assert schema["down_message"]["default"] == DEFAULT_DOWN_MESSAGE
    assert schema["recovery_message"]["default"] == DEFAULT_RECOVERY_MESSAGE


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
    assert (view_dir / "app.js").is_file()
    assert (view_dir / "style.css").is_file()
    assert (view_dir / "icon.svg").is_file()
    assert (ROOT / "logo.png").is_file()


def test_requirements_declare_monitor_dependencies() -> None:
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "gamedig" in requirements
    assert "icmplib" in requirements
