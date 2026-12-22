# -*- coding: utf-8 -*-
"""单科状元榜·后端测试。验收场景来自 REQUIREMENTS.md《单科状元榜》。
覆盖：同分并列都上 / 没成绩科目不上榜 / 回收站学生不参与。"""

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


def put_score(client, name, score, subject_id=None):
    body = {"score": score}
    if subject_id is not None:
        body["subject_id"] = subject_id
    return client.put(f"/api/scores/{name}", json=body)


def champions(client):
    return client.get("/api/champions").get_json()


def test_champions_ties_both_listed(client):
    """同分并列：数学两人同 90 → 两条记录都返回（RANK 并列同号）。"""
    client.post("/api/students", json={"name": "张三"})
    client.post("/api/students", json={"name": "李四"})
    math_id = client.post("/api/subjects", json={"name": "数学"}).get_json()["id"]
    put_score(client, "张三", 90, math_id)
    put_score(client, "李四", 90, math_id)

    rows = champions(client)
    math = [r for r in rows if r["subject"] == "数学"]
    assert len(math) == 2
    assert {r["name"] for r in math} == {"张三", "李四"}
    assert all(r["score"] == 90 for r in math)


def test_champions_skip_low_scores(client):
    """每科只取最高：综合 90 和 70 → 只有 90 上榜。"""
    client.post("/api/students", json={"name": "张三"})
    client.post("/api/students", json={"name": "李四"})
    put_score(client, "张三", 90)
    put_score(client, "李四", 70)

    rows = champions(client)
    zonghe = [r for r in rows if r["subject"] == "综合"]
    assert len(zonghe) == 1
    assert zonghe[0]["name"] == "张三"
    assert zonghe[0]["score"] == 90


def test_champions_excludes_deleted_and_scoreless(client):
    """回收站学生不参与；没成绩的科目不上榜。"""
    client.post("/api/students", json={"name": "张三"})
    client.post("/api/students", json={"name": "李四"})
    math_id = client.post("/api/subjects", json={"name": "数学"}).get_json()["id"]
    put_score(client, "张三", 90, math_id)
    put_score(client, "李四", 95, math_id)
    client.delete("/api/students/李四")        # 李四 95 分进回收站 → 状元归张三 90

    rows = champions(client)
    math = [r for r in rows if r["subject"] == "数学"]
    assert len(math) == 1
    assert math[0]["name"] == "张三"
    assert math[0]["score"] == 90

    # 美术没人考 → 不上榜
    client.post("/api/subjects", json={"name": "美术"})
    assert all(r["subject"] != "美术" for r in champions(client))
