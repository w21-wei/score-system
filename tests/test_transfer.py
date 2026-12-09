# -*- coding: utf-8 -*-
"""
学生转班接口测试。验收场景来自 REQUIREMENTS.md。
fixture 模式复制自 test_api.py（独立 schema，绝不碰真数据）。
"""

import base64
import os

import pytest

import db
import server

CREDS = ("admin", "changeme2026")
AUTH_HEADER = {
    "Authorization": "Basic "
    + base64.b64encode(f"{CREDS[0]}:{CREDS[1]}".encode()).decode()
}


@pytest.fixture()
def client(monkeypatch):
    schema = os.environ.get("CI_SCHEMA", "score_test")  # CI 每次运行独立 schema
    monkeypatch.setattr(db, "SEARCH_PATH", schema)
    db.reset_cache()
    setup = db.get_conn()
    setup.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
    setup.execute(f"CREATE SCHEMA {schema}")
    setup.commit()
    db.ensure_schema()

    seed = db.get_conn()
    seed.execute("INSERT INTO students (name) VALUES ('种子甲'), ('种子乙')")
    seed.commit()

    server.app.config["TESTING"] = True
    with server.app.test_client() as c:
        orig_open = c.open

        def open_with_auth(*args, **kwargs):
            headers = kwargs.pop("headers", None) or {}
            headers.setdefault("Authorization", AUTH_HEADER["Authorization"])
            return orig_open(*args, headers=headers, **kwargs)

        c.open = open_with_auth
        yield c


def make_class(client, name):
    return client.post("/api/classes", json={"name": name}).get_json()["id"]


def class_of(client, name):
    rows = client.get("/api/students?per_page=100").get_json()["students"]
    return next(r for r in rows if r["name"] == name)


# ---------- 正常转班 ----------

def test_transfer_to_existing_class(client):
    cid = make_class(client, "三班")
    res = client.put("/api/students/种子甲/class", json={"class_id": cid})
    assert res.status_code == 200
    assert class_of(client, "种子甲")["className"] == "三班"
    # 审计留痕：从"未分班"转入
    hist = client.get("/api/history/种子甲").get_json()
    assert any(h["action"] == "转班" and h["oldLabel"] == "未分班"
               and h["newLabel"] == "三班" for h in hist)


def test_transfer_from_unassigned_records_weibanen(client):
    cid = make_class(client, "五班")
    client.put("/api/students/种子乙/class", json={"class_id": cid})
    hist = client.get("/api/history/种子乙").get_json()
    assert any(h["action"] == "转班" and h["oldLabel"] == "未分班" for h in hist)


def test_transfer_back_to_unassigned(client):
    cid = make_class(client, "三班")
    client.put("/api/students/种子甲/class", json={"class_id": cid})
    res = client.put("/api/students/种子甲/class", json={"class_id": 0})
    assert res.status_code == 200
    assert class_of(client, "种子甲")["className"] is None
    hist = client.get("/api/history/种子甲").get_json()
    assert any(h["action"] == "转班" and h["oldLabel"] == "三班"
               and h["newLabel"] == "未分班" for h in hist)


# ---------- 边界与拒绝 ----------

def test_transfer_to_same_class_no_op(client):
    cid = make_class(client, "三班")
    client.put("/api/students/种子甲/class", json={"class_id": cid})
    res = client.put("/api/students/种子甲/class", json={"class_id": cid})
    assert res.status_code == 200
    assert "已在该班" in res.get_json()["message"]
    # 不写审计：只有第一次转班那一条
    hist = client.get("/api/history/种子甲").get_json()
    assert sum(1 for h in hist if h["action"] == "转班") == 1


def test_transfer_to_nonexistent_class(client):
    res = client.put("/api/students/种子甲/class", json={"class_id": 999})
    assert res.status_code == 400


def test_transfer_nonexistent_student(client):
    cid = make_class(client, "三班")
    res = client.put("/api/students/不存在的人/class", json={"class_id": cid})
    assert res.status_code == 404


def test_transfer_requires_auth(client):
    cid = make_class(client, "三班")
    res = client.put("/api/students/种子甲/class", json={"class_id": cid},
                     headers={"Authorization": ""})
    assert res.status_code == 401
