# -*- coding: utf-8 -*-
"""
多班级支持接口测试。验收场景来自 REQUIREMENTS.md。
fixture 模式复制自 test_api.py（独立 schema，绝不碰真数据）。
"""

import base64
import os

import pytest

import db
import server

from conftest import clean_tables, seed_students

CREDS = ("admin", "changeme2026")
AUTH_HEADER = {
    "Authorization": "Basic "
    + base64.b64encode(f"{CREDS[0]}:{CREDS[1]}".encode()).decode()
}


@pytest.fixture()
def client(test_schema):
    clean_tables()
    seed_students()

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
    """辅助：建一个班并返回它的 id。"""
    res = client.post("/api/classes", json={"name": name})
    assert res.status_code == 201
    return res.get_json()["id"]


# ---------- 建班与清单 ----------

def test_create_class_and_list(client):
    cid = make_class(client, "三班")
    classes = client.get("/api/classes").get_json()
    assert len(classes) == 1
    assert classes[0]["id"] == cid
    assert classes[0]["name"] == "三班"
    assert classes[0]["count"] == 0  # 空班人数 0


def test_duplicate_class_name_conflict(client):
    make_class(client, "三班")
    res = client.post("/api/classes", json={"name": "三班"})
    assert res.status_code == 409


def test_create_class_empty_name_rejected(client):
    res = client.post("/api/classes", json={"name": "  "})
    assert res.status_code == 400


# ---------- 学生分班与筛选 ----------

def test_student_class_fields_and_filter(client):
    cid = make_class(client, "三班")
    # 带班建学生 + 不带班建学生
    assert client.post("/api/students", json={"name": "分班生", "class_id": cid}).status_code == 201
    assert client.post("/api/students", json={"name": "无班生"}).status_code == 201

    rows = client.get("/api/students?per_page=100").get_json()["students"]
    by_name = {r["name"]: r for r in rows}
    assert by_name["分班生"]["classId"] == cid
    assert by_name["分班生"]["className"] == "三班"
    assert by_name["无班生"]["classId"] is None
    assert by_name["无班生"]["className"] is None

    # 按班筛：只有分班生
    only3 = client.get(f"/api/students?class_id={cid}").get_json()["students"]
    assert [r["name"] for r in only3] == ["分班生"]
    # class_id=0 约定 = 未分班：种子甲/种子乙/无班生，分班生不在
    un = client.get("/api/students?class_id=0").get_json()["students"]
    names = [r["name"] for r in un]
    assert "分班生" not in names
    assert "无班生" in names and "种子甲" in names
    # 班级人数统计正确
    classes = client.get("/api/classes").get_json()
    assert classes[0]["count"] == 1


def test_filter_nonexistent_class_returns_empty(client):
    rows = client.get("/api/students?class_id=999").get_json()["students"]
    assert rows == []


# ---------- 删班规则 ----------

def test_delete_empty_class_ok(client):
    cid = make_class(client, "空班")
    assert client.delete(f"/api/classes/{cid}").status_code == 200
    assert client.get("/api/classes").get_json() == []


def test_delete_nonempty_class_conflict(client):
    cid = make_class(client, "满班")
    client.post("/api/students", json={"name": "占位生", "class_id": cid})
    res = client.delete(f"/api/classes/{cid}")
    assert res.status_code == 409
    # 班还在，学生也没被牵连
    assert len(client.get("/api/classes").get_json()) == 1


def test_delete_class_with_only_trashed_students(client):
    """真实事故回归：班里的学生被软删除后，回收站档案仍挂着 class_id，
    外键会拒绝删班（500）。正确行为：置空引用后正常删班。"""
    cid = make_class(client, "回收班")
    client.post("/api/students", json={"name": "待删生", "class_id": cid})
    client.delete("/api/students/待删生")  # 软删除进回收站（class_id 还挂着）
    res = client.delete(f"/api/classes/{cid}")
    assert res.status_code == 200
    # 从回收站恢复：班级引用已被清空 → 未分班
    client.post("/api/students/待删生/restore")
    me = next(r for r in client.get("/api/students?per_page=100").get_json()["students"]
              if r["name"] == "待删生")
    assert me["className"] is None
