# -*- coding: utf-8 -*-
"""分页总数回归测试（热修）：有多个成绩行的学生不得虚增 total。
bug 现场：6 个学生因每人多条成绩行，total 报 32，翻页后面全空。"""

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


def test_total_counts_students_not_score_rows(client):
    """3 个学生（一个 2 门 + 一个 1 门 + 一个初始 0）→ total 必须是 3，不是 4。"""
    client.post("/api/students", json={"name": "多科生"})
    math_id = client.post("/api/subjects", json={"name": "数学"}).get_json()["id"]
    client.post("/api/scores", json={"name": "多科生", "score": 90, "subject_id": math_id})
    # 多科生此时有 综合0 + 数学90 两行
    client.post("/api/students", json={"name": "单科生"})
    client.post("/api/students", json={"name": "刚建生"})

    data = client.get("/api/students?per_page=100").get_json()
    assert data["total"] == 3
    assert len(data["students"]) == 3


def test_total_with_filter_and_search(client):
    """带科目筛选 + 搜索时总数同样按人数：多科生 2 行成绩只算 1 人。"""
    client.post("/api/students", json={"name": "多科生"})
    math_id = client.post("/api/subjects", json={"name": "数学"}).get_json()["id"]
    client.post("/api/scores", json={"name": "多科生", "score": 90, "subject_id": math_id})
    client.post("/api/scores", json={"name": "多科生", "score": 80})
    client.post("/api/students", json={"name": "别人"})

    # 科目筛选（数学）：列表是"人员名单"口径——没考数学的别人也在（avg 空Display），
    # total 按人数 = 2；bug 版本会把多科生的 2 行成绩数成 2 人
    data = client.get(f"/api/students?per_page=100&subject_id={math_id}").get_json()
    assert data["total"] == 2
    assert len(data["students"]) == 2
    # 搜索：q=多 → 多科生 1 人（他有两行成绩也不许数成 2）
    data = client.get("/api/students?per_page=100&q=多").get_json()
    assert data["total"] == 1
