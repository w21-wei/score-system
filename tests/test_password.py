# -*- coding: utf-8 -*-
"""在线改密测试。契约见 REQUIREMENTS.md《密码可修改》。
覆盖：三关校验（401/400/200）/ 改后立即生效 / 链式修改 / env 兜底零破坏。"""

import base64

import pytest

import server
from conftest import clean_tables

CREDS = ("admin", "changeme2026")
AUTH_HEADER = {
    "Authorization": "Basic "
    + base64.b64encode(f"{CREDS[0]}:{CREDS[1]}".encode()).decode()
}


def auth_header(pwd):
    return {"Authorization": "Basic " + base64.b64encode(f"admin:{pwd}".encode()).decode()}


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


def test_change_password_flow(client):
    """主线：三关校验 + 改后旧密码立刻失效、新密码立刻可用。"""
    # 当前密码错 → 401
    r = client.put("/api/password", json={"current": "错的", "new": "newpass123"})
    assert r.status_code == 401
    # 新密码太短 → 400
    r = client.put("/api/password", json={"current": "changeme2026", "new": "short"})
    assert r.status_code == 400
    # 合法 → 200
    r = client.put("/api/password", json={"current": "changeme2026", "new": "newpass123"})
    assert r.status_code == 200

    # 立即生效：旧密码 401（这次不带 fixture 的默认证件，手动指定旧密码）
    assert client.get("/api/students", headers=auth_header("changeme2026")).status_code == 401
    # 新密码 200
    assert client.get("/api/students", headers=auth_header("newpass123")).status_code == 200


def test_change_password_chain(client):
    """链式修改：改过的密码还能再改（用新密码当 current）。
    注意第二次 PUT 必须显式带新密码证件——fixture 的默认证件（旧密码）
    会被门卫 401，恰好演示了"浏览器缓存旧凭据"的坑。"""
    assert client.put("/api/password", json={"current": "changeme2026", "new": "firstpass1"}).status_code == 200
    # 默认证件（旧密码）此刻已被门卫拒之门外——协议特性
    assert client.put("/api/password", json={"current": "firstpass1", "new": "secondpass2"}).status_code == 401
    # 带上新密码证件 → 通行，成功改到第二把
    r = client.put("/api/password", json={"current": "firstpass1", "new": "secondpass2"},
                   headers=auth_header("firstpass1"))
    assert r.status_code == 200
    assert client.get("/api/students", headers=auth_header("firstpass1")).status_code == 401
    assert client.get("/api/students", headers=auth_header("secondpass2")).status_code == 200


def test_settings_isolated_between_tests(client):
    """clean_tables 清 settings：上一个测试改的密码不泄漏（回到 env 兜底默认）。"""
    # 能用默认密码 = settings 已被清空、走 env 兜底
    assert client.get("/api/students").status_code == 200
