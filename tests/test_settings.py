from __future__ import annotations

from astrbot_plugin_schetifer.models import DEFAULT_DOWN_MESSAGE, DEFAULT_RECOVERY_MESSAGE
from astrbot_plugin_schetifer.settings import Settings


def test_defaults() -> None:
    settings = Settings.from_config({})
    assert settings.target_groups == []
    assert settings.timezone_name == "Asia/Shanghai"
    assert settings.probe_interval == 10
    assert settings.probe_timeout == 5
    assert settings.failure_threshold == 1
    assert settings.notify_on_down is True
    assert settings.notify_on_recovery is True
    assert settings.down_message == DEFAULT_DOWN_MESSAGE
    assert settings.recovery_message == DEFAULT_RECOVERY_MESSAGE


def test_values_are_coerced_and_clamped() -> None:
    settings = Settings.from_config(
        {
            "target_groups": ["a", "a", 3, " ", "b"],
            "timezone": "Asia/Taipei",
            "probe_interval": "99999",
            "probe_timeout": 0,
            "failure_threshold": "3",
            "notify_on_down": "false",
            "notify_on_recovery": "off",
            "down_message": "  自訂  ",
            "recovery_message": "",
        }
    )
    assert settings.target_groups == ["a", "b"]
    assert settings.timezone_name == "Asia/Taipei"
    assert settings.probe_interval == 3600
    assert settings.probe_timeout == 1
    assert settings.failure_threshold == 3
    assert settings.notify_on_down is False
    assert settings.notify_on_recovery is False
    assert settings.down_message == "自訂"
    assert settings.recovery_message == DEFAULT_RECOVERY_MESSAGE


def test_invalid_timezone_falls_back_to_system() -> None:
    settings = Settings.from_config({"timezone": "Not/AZone"})
    assert settings.timezone is not None
