# -*- coding: utf-8 -*-
"""新学生初始 0 分·后端测试。验收场景来自 REQUIREMENTS.md《新学生初始 0 分》。
覆盖：建学生自动挂综合 0 / 同科覆盖（upsert） / 其它科照常新增 / 回收站恢复不重复挂 0。"""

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
    return client.get(f"/api/students/{name}/scores").get_json()


def test_new_student_gets_zero(client):
    """建学生 → 恰好一条综合 0 分；历史记"录入 0"。"""
    client.post("/api/students", json={"name": "小新"})
    scores = scores_of(client, "小新")
    assert len(scores) == 1
    assert scores[0]["subject"] == "综合"
    assert scores[0]["score"] == 0

    hist = client.get("/api/history/小新").get_json()
    assert hist[0]["action"] == "录入"
    assert hist[0]["new"] == 0


def test_same_subject_score_overwrites(client):
    """同科再录分：仍是一条（覆盖），审计"更新 0→85"，不出现重复"综合"行。"""
    client.post("/api/students", json={"name": "小新"})
    res = client.post("/api/scores", json={"name": "小新", "score": 85})
    assert res.status_code == 201

    scores = scores_of(client, "小新")
    assert len(scores) == 1                       # 没有第二条综合！
    assert scores[0]["score"] == 85

    hist = client.get("/api/history/小新").get_json()
    assert hist[0]["action"] == "更新"
    assert hist[0]["old"] == 0
    assert hist[0]["new"] == 85


def test_other_subject_still_appends(client):
    """其它科录分：新增一条，综合 0 原样保留（两门）。"""
    client.post("/api/students", json={"name": "小新"})
    math_id = client.post("/api/subjects", json={"name": "数学"}).get_json()["id"]
    client.post("/api/scores", json={"name": "小新", "score": 77, "subject_id": math_id})

    scores = scores_of(client, "小新")
    assert len(scores) == 2
    by_subject = {s["subject"]: s["score"] for s in scores}
    assert by_subject == {"综合": 0, "数学": 77}


def test_restore_does_not_re_zero(client):
    """回收站恢复：不重复挂 0（原来的成绩行软删时保留在原状）。"""
    client.post("/api/students", json={"name": "小新"})
    client.post("/api/scores", json={"name": "小新", "score": 85})   # 覆盖成 85
    client.delete("/api/students/小新")                              # 进回收站
    client.post("/api/students/小新/restore")                        # 恢复

    scores = scores_of(client, "小新")
    assert len(scores) == 1
    assert scores[0]["score"] == 85                                  # 还是 85，不是 0


def test_addform_flow_single_row(client):
    """完整流程模拟 AddForm：建学生 → 立刻录综合分 → 卡片里只有一条且是新分。"""
    client.post("/api/students", json={"name": "小新"})
    client.post("/api/scores", json={"name": "小新", "score": 92})
    scores = scores_of(client, "小新")
    assert len(scores) == 1
    assert scores[0]["score"] == 92
