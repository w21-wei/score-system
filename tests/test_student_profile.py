# -*- coding: utf-8 -*-
"""学生详情档案测试。验收场景来自 REQUIREMENTS.md。
覆盖：GET /api/students/<name>/scores 的排序（综合第一）、404、空成绩。"""

import base64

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

    server.app.config["TESTING"] = True
    with server.app.test_client() as c:
        orig_open = c.open

        def open_with_auth(*args, **kwargs):
            headers = kwargs.pop("headers", None) or {}
            headers.setdefault("Authorization", AUTH_HEADER["Authorization"])
            return orig_open(*args, headers=headers, **kwargs)

        c.open = open_with_auth
        yield c


def make_subject(client, name):
    return client.post("/api/subjects", json={"name": name}).get_json()["id"]


def put_score(client, name, score, subject_id=None):
    body = {"score": score}
    if subject_id is not None:
        body["subject_id"] = subject_id
    return client.put(f"/api/scores/{name}", json=body)


# ---------- GET /api/students/<name>/scores ----------

def test_scores_endpoint_returns_each_subject(client):
    """多科学生：一人多行，每行带 subject_id/subject/score。"""
    clean_tables()
    seed_students()  # 种子甲：综合 80
    math_id = make_subject(client, "数学")
    physics_id = make_subject(client, "物理")
    put_score(client, "种子甲", 90, math_id)
    put_score(client, "种子甲", 60, physics_id)

    res = client.get("/api/students/种子甲/scores")
    assert res.status_code == 200
    rows = res.get_json()
    assert len(rows) == 3
    # 综合固定第一，其余按科目名排序（数学 < 物理，与插入顺序无关）
    assert [r["subject"] for r in rows] == ["综合", "数学", "物理"]
    assert rows[0]["score"] == 80
    assert rows[1]["subject_id"] == math_id
    assert rows[2]["subject_id"] == physics_id


def test_scores_endpoint_student_not_found(client):
    res = client.get("/api/students/不存在的人/scores")
    assert res.status_code == 404
    assert "不存在" in res.get_json()["error"]


def test_scores_endpoint_deleted_student_404(client):
    """进了回收站的学生（is_deleted=1）也按不存在处理。"""
    clean_tables()
    seed_students()
    client.delete("/api/students/种子甲")
    res = client.get("/api/students/种子甲/scores")
    assert res.status_code == 404


def test_scores_endpoint_no_scores_returns_empty(client):
    clean_tables()
    seed_students()  # 种子乙没有成绩
    res = client.get("/api/students/种子乙/scores")
    assert res.status_code == 200
    assert res.get_json() == []


def test_scores_endpoint_requires_auth(client):
    c = server.app.test_client()
    res = c.get("/api/students/种子甲/scores")
    assert res.status_code == 401
