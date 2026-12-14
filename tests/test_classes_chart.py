# -*- coding: utf-8 -*-
"""班级对比图测试。验收场景来自 REQUIREMENTS.md。
覆盖：/api/stats/classes 的聚合口径（排除回收站）、空班 avg=null、按平均分降序。"""

import base64

import pytest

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


def make_class(client, name):
    return client.post("/api/classes", json={"name": name}).get_json()["id"]


def add_student(client, name, score=None):
    """POST /api/students 只收 name/class_id，有分就再走 PUT 写成绩。"""
    client.post("/api/students", json={"name": name})
    if score is not None:
        client.put(f"/api/scores/{name}", json={"score": score})


def test_stats_classes_basic_aggregate(client):
    """班内学生聚合：count 与 avg 正确，未分班学生不上图。"""
    clean_tables()
    seed_students()  # 种子甲 综合80；种子乙 无成绩且未分班
    cid = make_class(client, "三班")
    client.put("/api/students/种子甲/class", json={"class_id": cid})

    res = client.get("/api/stats/classes")
    assert res.status_code == 200
    rows = res.get_json()
    assert len(rows) == 1              # 未分班的种子乙不出现（用户决策）
    assert rows[0] == {"id": cid, "name": "三班", "count": 1, "avg": 80}


def test_stats_classes_deleted_student_excluded(client):
    """回收站学生既不进 count 也不进 avg。"""
    clean_tables()
    seed_students()
    cid = make_class(client, "三班")
    add_student(client, "种子丙", 40)
    client.put("/api/students/种子丙/class", json={"class_id": cid})
    client.put("/api/students/种子甲/class", json={"class_id": cid})
    client.delete("/api/students/种子丙")  # 进回收站：40 分不应拉低班平均

    rows = client.get("/api/stats/classes").get_json()
    assert rows[0]["count"] == 1
    assert rows[0]["avg"] == 80


def test_stats_classes_empty_class_and_ordering(client):
    """空班也返回（avg=null）且按平均分降序排在最后。"""
    clean_tables()
    seed_students()
    add_student(client, "种子丙", 90)
    high_id = make_class(client, "一班")
    low_id = make_class(client, "二班")
    empty_id = make_class(client, "三班")
    client.put("/api/students/种子丙/class", json={"class_id": high_id})
    client.put("/api/students/种子甲/class", json={"class_id": low_id})  # 甲 80 < 丙 90

    rows = client.get("/api/stats/classes").get_json()
    assert [r["name"] for r in rows] == ["一班", "二班", "三班"]  # 90 > 80 > 无成绩
    assert rows[0]["avg"] == 90
    assert rows[2]["id"] == empty_id
    assert rows[2]["count"] == 0
    assert rows[2]["avg"] is None


def test_stats_classes_requires_auth():
    c = server.app.test_client()
    assert c.get("/api/stats/classes").status_code == 401
