from __future__ import annotations

import sys
import types

import pytest

from astrbot_plugin_schetifer.session_directory import (
    FRIEND_MESSAGE_TYPE,
    GROUP_MESSAGE_TYPE,
    SessionDirectory,
    is_valid_umo,
    parse_umo_list,
    split_umo,
)


class FakeMeta:
    def __init__(self, platform_id: str, name: str) -> None:
        self.id = platform_id
        self.name = name


class FakePlatform:
    def __init__(
        self,
        platform_id: str,
        name: str,
        scenes: dict | None = None,
        *,
        remote_groups: list | None = None,
        remote_friends: list | None = None,
    ) -> None:
        self._meta = FakeMeta(platform_id, name)
        self._session_scene = scenes or {}
        self.remote_groups = remote_groups or []
        self.remote_friends = remote_friends or []
        self.remote_calls: list[str] = []

    def meta(self):
        return self._meta

    def get_client(self):
        platform = self

        class Api:
            async def call_action(self, action):
                platform.remote_calls.append(action)
                if action == "get_group_list":
                    return platform.remote_groups
                if action == "get_friend_list":
                    return platform.remote_friends
                return []

        return types.SimpleNamespace(api=Api())


class FakePlatformManager:
    def __init__(self) -> None:
        self.instances: list[FakePlatform] = []

    def get_insts(self):
        return self.instances


class FakeContext:
    def __init__(self, platforms=None, db=None) -> None:
        self.platform_manager = FakePlatformManager()
        self.platform_manager.instances = list(platforms or [])
        self._db = db

    def get_db(self):
        return self._db


def test_umo_helpers() -> None:
    umo = "qq_main:GroupMessage:123456"
    assert is_valid_umo(umo)
    assert not is_valid_umo("bad")
    assert split_umo(umo) == ("qq_main", "GroupMessage", "123456")
    assert split_umo("a:b") == ("a", "b", "a:b")
    assert parse_umo_list([umo, umo, " "]) == [umo]
    with pytest.raises(ValueError):
        parse_umo_list(["not-a-umo"])


async def test_collect_from_adapter_cache_and_remote() -> None:
    platform = FakePlatform(
        "qq_main",
        "aiocqhttp",
        {"123": "group", "456": "friend", "789": "unknown"},
        remote_groups=[{"group_id": 999, "group_name": "远程群"}],
        remote_friends=[{"user_id": 888, "nickname": "远程好友"}],
    )
    webchat = FakePlatform("webchat", "webchat", {"1": "group"})
    context = FakeContext([platform, webchat])
    directory = SessionDirectory(context)

    base = await directory.collect(refresh=False)
    assert [item.umo for item in base] == [
        "qq_main:FriendMessage:456",
        "qq_main:GroupMessage:123",
    ]
    assert all(item.adapter == "aiocqhttp" for item in base)
    assert base[0].message_type == FRIEND_MESSAGE_TYPE
    assert base[1].message_type == GROUP_MESSAGE_TYPE

    refreshed = await directory.collect(refresh=True)
    umos = {item.umo for item in refreshed}
    assert "qq_main:GroupMessage:999" in umos
    assert "qq_main:FriendMessage:888" in umos
    assert "qq_main:GroupMessage:999" in umos
    assert set(platform.remote_calls) == {"get_group_list", "get_friend_list"}


async def test_collect_swallows_remote_errors() -> None:
    platform = FakePlatform("qq_main", "aiocqhttp", {"123": "group"})

    def fail_call(action):
        raise RuntimeError("offline")

    platform.get_client = lambda: types.SimpleNamespace(
        api=types.SimpleNamespace(call_action=fail_call)
    )
    directory = SessionDirectory(FakeContext([platform]))
    result = await directory.collect(refresh=True)
    assert [item.umo for item in result] == ["qq_main:GroupMessage:123"]


def _install_fake_sqlalchemy(monkeypatch) -> None:
    module = types.ModuleType("sqlalchemy")
    module.text = lambda sql: sql
    monkeypatch.setitem(sys.modules, "sqlalchemy", module)


class FakeResult:
    def __init__(self, rows) -> None:
        self.rows = rows

    def fetchall(self):
        return self.rows


class FakeDbSession:
    def __init__(self, db) -> None:
        self.db = db

    async def execute(self, sql):
        self.db.queries.append(str(sql))
        if "COALESCE" in sql:
            return FakeResult([("qq_main:GroupMessage:db1", "数据库群")])
        if "conversations_v3" in sql:
            return FakeResult([("qq_main:GroupMessage:db1",)])
        if "umo_senders" in sql:
            return FakeResult([("qq_main:FriendMessage:db2",)])
        if "umo_aliases" in sql:
            return FakeResult([("qq_main:GroupMessage:db1",)])
        if "conversations" in sql:
            return FakeResult([])
        return FakeResult([])

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class FakeDb:
    def __init__(self) -> None:
        self.queries: list[str] = []

    def get_db(self):
        return FakeDbSession(self)


async def test_collect_from_database(monkeypatch) -> None:
    _install_fake_sqlalchemy(monkeypatch)
    db = FakeDb()
    directory = SessionDirectory(FakeContext([], db=db))
    sessions = await directory.collect(refresh=False)
    by_umo = {item.umo: item for item in sessions}
    assert by_umo["qq_main:GroupMessage:db1"].display_name == "数据库群"
    assert by_umo["qq_main:GroupMessage:db1"].sources == ["database"]
    assert "qq_main:FriendMessage:db2" in by_umo
    assert any("conversations_v3" in query for query in db.queries)
    assert any("umo_aliases" in query for query in db.queries)


async def test_collect_without_database_support() -> None:
    directory = SessionDirectory(FakeContext([]))
    assert await directory.collect() == []
