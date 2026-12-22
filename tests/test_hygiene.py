# -*- coding: utf-8 -*-
"""代码卫生·P0 回归测试：数据库异常必须走 except 兜底（500），不能 NameError 崩溃。
背景：Blueprint 拆分时 scores.py/students.py 丢了 import psycopg2，
pyflakes 扫出 undefined name——except psycopg2.Error 一旦触发就 NameError。"""

import base64

import psycopg2
import pytest

import db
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


class BoomConn:
    """假连接：execute 一调就抛 psycopg2 异常（模拟数据库故障）。"""

    def execute(self, *args, **kwargs):
        raise psycopg2.OperationalError("simulated db outage")


def test_score_update_db_error_is_500_not_nameerror(client, monkeypatch):
    """PUT 改分撞上数据库故障 → 500 兜底（若丢 import psycopg2 会 NameError 崩）。
    TESTING=True 时 Flask 会重抛异常，所以本测试内临时关掉它模拟生产行为。"""
    client.post("/api/students", json={"name": "甲"})
    monkeypatch.setattr(db, "get_conn", lambda: BoomConn())
    server.app.config["TESTING"] = False
    try:
        res = client.put("/api/scores/甲", json={"score": 50})
        assert res.status_code == 500
    finally:
        server.app.config["TESTING"] = True


def test_student_add_db_error_is_500_not_nameerror(client, monkeypatch):
    """POST 建学生撞上数据库故障 → 500 兜底。"""
    client.post("/api/students", json={"name": "甲"})
    monkeypatch.setattr(db, "get_conn", lambda: BoomConn())
    server.app.config["TESTING"] = False
    try:
        res = client.post("/api/students", json={"name": "乙"})
        assert res.status_code == 500
    finally:
        server.app.config["TESTING"] = True
