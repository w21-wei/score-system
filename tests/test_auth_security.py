# -*- coding: utf-8 -*-
"""安全加强包测试。契约见 REQUIREMENTS.md《安全加强包——bcrypt 慢哈希 + 登录限速》。
覆盖：bcrypt 格式落库 / 遗留 SHA-256 兼容 + 透明升级 / 验证缓存改密即失效 /
限速锁定期（密码对也 429）/ 恢复与清零 / 公开面免疫。"""

import base64

import pytest

import db
import helpers
import server
from conftest import clean_tables

CREDS = ("admin", "changeme2026")
AUTH_HEADER = {
    "Authorization": "Basic "
    + base64.b64encode(f"{CREDS[0]}:{CREDS[1]}".encode()).decode()
}


@pytest.fixture()
def client(test_schema):
    clean_tables()

    server.app.config["TESTING"] = True
    with server.app.test_client() as c:
        orig_open = c.open

        def open_with_auth(*args, **kwargs):
            headers = kwargs.pop("headers", None) or {}
            headers.setdefault("Authorization", AUTH_HEADER["Authorization"])
            return orig_open(*args, headers=headers, **kwargs)

        c.open = open_with_auth
        yield c


def stored_hash():
    row = db.get_conn().execute(
        "SELECT value FROM settings WHERE key = 'admin_password'"
    ).fetchone()
    return row[0] if row else None


def change_password(client, new):
    return client.put("/api/password", json={"current": "changeme2026", "new": new})


def auth_header(user, pwd):
    return {
        "Authorization": "Basic "
        + base64.b64encode(f"{user}:{pwd}".encode()).decode()
    }


def test_password_change_stores_bcrypt(client):
    """改密后 settings 落的是 bcrypt 格式（$2b$ 开头），新密码立即生效。"""
    res = change_password(client, "newpass123")
    assert res.status_code == 200
    assert stored_hash().startswith("$2b$")
    # 新密码验得进，旧密码被拒（缓存键含存储哈希，不会放行旧凭据）
    assert client.get("/api/students", headers=auth_header("admin", "newpass123")).status_code == 200
    assert client.get("/api/students", headers=AUTH_HEADER).status_code == 401


def test_legacy_sha256_verified_and_upgraded(client):
    """遗留 SHA-256 哈希照常验证；验证成功 → settings 透明升级为 bcrypt。"""
    import hashlib
    legacy = hashlib.sha256("legacy123".encode()).hexdigest()
    conn = db.get_conn()
    conn.execute(
        "INSERT INTO settings (key, value) VALUES ('admin_password', %s)", (legacy,)
    )
    conn.commit()
    res = client.get("/api/students", headers=auth_header("admin", "legacy123"))
    assert res.status_code == 200                       # 遗留格式验得进
    assert stored_hash().startswith("$2b$")             # 透明升级已发生
    # 升级后同一密码仍验得进（走 bcrypt 路径）
    assert client.get("/api/students", headers=auth_header("admin", "legacy123")).status_code == 200


def test_env_fallback_password_not_frozen_into_db(client):
    """env 兜底密码验证成功时不固化进库（升级 UPDATE 0 行）——
    保住"env 改了立即生效"的老语义。"""
    assert stored_hash() is None
    res = client.get("/api/students", headers=AUTH_HEADER)   # env 密码验证成功
    assert res.status_code == 200
    row = db.get_conn().execute(
        "SELECT value FROM settings WHERE key = 'admin_password'"
    ).fetchone()
    assert row is None                                  # 没有被写进 settings


def test_verify_cache_invalidated_on_password_change(client):
    """改密前缓存的正确凭据，改密后必须立即失效（缓存键含存储哈希）。"""
    assert client.get("/api/students", headers=AUTH_HEADER).status_code == 200   # 进缓存
    change_password(client, "brandnew99")
    assert client.get("/api/students", headers=AUTH_HEADER).status_code == 401   # 旧凭据不再放行


def test_rate_limit_lockout_blocks_even_correct_password(client, monkeypatch):
    """错满 5 次 → 锁定；锁定期内密码正确也 429（爆破者拿到正确密码也进不来）。"""
    monkeypatch.setattr(helpers, "LOGIN_MAX_FAILURES", 3)
    monkeypatch.setattr(helpers, "LOGIN_LOCK_SECONDS", 15)
    for _ in range(3):
        res = client.get("/api/students", headers=auth_header("admin", "wrong"))
        assert res.status_code == 401
    # 锁定期内：正确密码也 429
    res = client.get("/api/students", headers=AUTH_HEADER)
    assert res.status_code == 429


def test_rate_limit_resets_after_lock_expires(client, monkeypatch):
    """锁定期过后自动恢复（时间前进模拟，不真睡）。"""
    monkeypatch.setattr(helpers, "LOGIN_MAX_FAILURES", 3)
    monkeypatch.setattr(helpers, "LOGIN_LOCK_SECONDS", 15)
    for _ in range(3):
        client.get("/api/students", headers=auth_header("admin", "wrong"))
    assert client.get("/api/students", headers=AUTH_HEADER).status_code == 429
    # 时间快进 16 秒（越过锁定期）
    import helpers as h
    ip = "127.0.0.1"
    st = h._login_state[ip]
    st["lock_until"] -= 16
    assert client.get("/api/students", headers=AUTH_HEADER).status_code == 200
    assert ip not in h._login_state                     # 锁定期满已清零


def test_rate_limit_cleared_on_success(client, monkeypatch):
    """验证成功清空失败计数：错 2 次 → 成功 1 次 → 再错 2 次不触发锁定（阈值 3）。"""
    monkeypatch.setattr(helpers, "LOGIN_MAX_FAILURES", 3)
    client.get("/api/students", headers=auth_header("admin", "wrong"))
    client.get("/api/students", headers=auth_header("admin", "wrong"))
    assert client.get("/api/students", headers=AUTH_HEADER).status_code == 200   # 成功清零
    client.get("/api/students", headers=auth_header("admin", "wrong"))
    client.get("/api/students", headers=auth_header("admin", "wrong"))
    # 计数只有 2（被成功清过零），未达阈值 3 → 不锁
    assert client.get("/api/students", headers=AUTH_HEADER).status_code == 200


def test_anonymous_probing_not_counted(client, monkeypatch):
    """不带证件的匿名探测只吃 401 不计失败（防浏览器 401 循环锁死正常用户）。"""
    monkeypatch.setattr(helpers, "LOGIN_MAX_FAILURES", 2)
    # client fixture 会自动塞默认凭据——真匿名要用裸 test_client 发
    with server.app.test_client() as raw:
        for _ in range(5):
            assert raw.get("/api/students").status_code == 401  # 无凭据连打 5 次
    assert helpers.login_locked("127.0.0.1") is False
    assert client.get("/api/students", headers=AUTH_HEADER).status_code == 200


def test_public_paths_exempt_from_throttle(client, monkeypatch):
    """公开面（大屏）不受限速影响。"""
    monkeypatch.setattr(helpers, "LOGIN_MAX_FAILURES", 1)
    client.get("/api/students", headers=auth_header("admin", "wrong"))   # 触发锁定（阈值 1）
    assert client.get("/api/students", headers=AUTH_HEADER).status_code == 429
    assert client.get("/bigscreen").status_code == 200                   # 公开面照常
