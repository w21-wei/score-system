# -*- coding: utf-8 -*-
"""卡片班内排名·后端测试。验收场景来自 REQUIREMENTS.md《卡片班内排名》。
覆盖：班内名次 / 同分并列 / 班级隔离 / 未分班组。"""

import base64

import pytest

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


def scores_of(client, name):
    rows = client.get(f"/api/students/{name}/scores").get_json()
    return {r["subject"]: r["class_rank"] for r in rows}


def test_class_rank_basic(client):
    """一班：甲数学90 第1、乙数学80 第2；丙在二班 95 也是第1（班级隔离）。"""
    c1 = client.post("/api/classes", json={"name": "一班"}).get_json()["id"]
    c2 = client.post("/api/classes", json={"name": "二班"}).get_json()["id"]
    math_id = client.post("/api/subjects", json={"name": "数学"}).get_json()["id"]
    for n in ("甲", "乙", "丙"):
        client.post("/api/students", json={"name": n})
    client.put("/api/students/甲/class", json={"class_id": c1})
    client.put("/api/students/乙/class", json={"class_id": c1})
    client.put("/api/students/丙/class", json={"class_id": c2})
    client.put("/api/scores/甲", json={"score": 90, "subject_id": math_id})
    client.put("/api/scores/乙", json={"score": 80, "subject_id": math_id})
    client.put("/api/scores/丙", json={"score": 95, "subject_id": math_id})

    assert scores_of(client, "甲")["数学"] == 1
    assert scores_of(client, "乙")["数学"] == 2
    assert scores_of(client, "丙")["数学"] == 1      # 二班内部第 1（一班成绩不影响）


def test_class_rank_ties_same_rank(client):
    """同分并列：两人数学同 90 → 都是第 1（RANK 语义）。"""
    c1 = client.post("/api/classes", json={"name": "一班"}).get_json()["id"]
    math_id = client.post("/api/subjects", json={"name": "数学"}).get_json()["id"]
    for n in ("甲", "乙"):
        client.post("/api/students", json={"name": n})
        client.put(f"/api/students/{n}/class", json={"class_id": c1})
        client.put(f"/api/scores/{n}", json={"score": 90, "subject_id": math_id})

    assert scores_of(client, "甲")["数学"] == 1
    assert scores_of(client, "乙")["数学"] == 1


def test_unassigned_ranked_within_unassigned_group(client):
    """未分班学生：PARTITION 的 NULL 自成一组，组内有名次。"""
    math_id = client.post("/api/subjects", json={"name": "数学"}).get_json()["id"]
    client.post("/api/students", json={"name": "甲"})
    client.post("/api/students", json={"name": "乙"})
    client.put("/api/scores/甲", json={"score": 90, "subject_id": math_id})
    client.put("/api/scores/乙", json={"score": 80, "subject_id": math_id})

    assert scores_of(client, "甲")["数学"] == 1
    assert scores_of(client, "乙")["数学"] == 2
