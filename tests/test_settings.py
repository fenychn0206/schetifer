from __future__ import annotations

from astrbot_plugin_schetifer.models import DEFAULT_DOWN_MESSAGE, DEFAULT_RECOVERY_MESSAGE
from astrbot_plugin_schetifer.settings import Settings, is_valid_timezone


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
    assert settings.notification_language == "zh-CN"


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
            "down_message": "  自订  ",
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
    assert settings.down_message == "自订"
    assert settings.recovery_message == DEFAULT_RECOVERY_MESSAGE


def test_invalid_timezone_falls_back_to_system() -> None:
    settings = Settings.from_config({"timezone": "Not/AZone"})
    assert settings.timezone is not None


def test_empty_timezone_uses_system_timezone() -> None:
    settings = Settings.from_config({"timezone": "   "})
    assert settings.timezone_name == ""
    assert settings.timezone is not None


def test_missing_timezone_uses_default() -> None:
    settings = Settings.from_config({})
    assert settings.timezone_name == "Asia/Shanghai"


def test_to_dict_round_trip() -> None:
    settings = Settings.from_config(
        {
            "target_groups": ["a", "b"],
            "timezone": "Asia/Hong_Kong",
            "probe_interval": 20,
            "probe_timeout": 9,
            "failure_threshold": 3,
            "notify_on_down": False,
            "notify_on_recovery": False,
            "down_message": "离线 {server}",
            "recovery_message": "恢复 {server}",
            "notification_language": "en-US",
        }
    )
    raw = settings.to_dict()
    assert raw == {
        "target_groups": ["a", "b"],
        "timezone": "Asia/Hong_Kong",
        "probe_interval": 20,
        "probe_timeout": 9,
        "failure_threshold": 3,
        "notify_on_down": False,
        "notify_on_recovery": False,
        "down_message": "离线 {server}",
        "recovery_message": "恢复 {server}",
        "notification_language": "en-US",
    }
    assert Settings.from_config(raw).to_dict() == raw


def test_notification_language_is_normalized() -> None:
    assert Settings.from_config({"notification_language": "zh-HK"}).notification_language == (
        "zh-TW"
    )
    assert Settings.from_config({"notification_language": "invalid"}).notification_language == (
        "zh-CN"
    )


def test_timezone_validation() -> None:
    assert is_valid_timezone("Asia/Hong_Kong")
    assert not is_valid_timezone("Not/AZone")
    assert not is_valid_timezone("")


def test_non_integer_port_is_rejected() -> None:
    import pytest

    from astrbot_plugin_schetifer.models import Server, ValidationError

    with pytest.raises(ValidationError, match="端口"):
        Server.from_dict(
            {
                "name": "x",
                "host": "example.com",
                "mode": "gamedig",
                "game": "minecraft",
                "port": 25565.5,
            }
        )
