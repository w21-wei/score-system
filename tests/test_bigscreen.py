# -*- coding: utf-8 -*-
"""公开大屏测试。验收场景来自 REQUIREMENTS.md《公开大屏视图》。
覆盖：公开面免登录 / 私有面仍 401 / 聚合数据无学生姓名。"""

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


def test_public_page_no_auth(client):
    """无凭据访问大屏页面 → 200（免登录）。"""
    res = client.get("/bigscreen", headers={"Authorization": ""})
    assert res.status_code == 200
    assert "成绩公开大屏" in res.get_data(as_text=True)


def test_public_summary_no_auth_and_no_student_names(client):
    """无凭据访问 summary → 200；内容只有班级名与聚合数字，查不到学生姓名。"""
    # 造数据：一班两人（甲 90 / 乙 80）、二班一人（丙 70）、丁未分班
    client.post("/api/students", json={"name": "甲"})
    client.post("/api/students", json={"name": "乙"})
    client.post("/api/students", json={"name": "丙"})
    client.post("/api/students", json={"name": "丁"})
    cid = client.post("/api/classes", json={"name": "一班"}).get_json()["id"]
    client.put("/api/students/甲/class", json={"class_id": cid})
    client.put("/api/students/乙/class", json={"class_id": cid})

    res = client.get("/api/public/summary", headers={"Authorization": ""})
    assert res.status_code == 200
    body = res.get_data(as_text=True)

    assert "一班" in body                       # 聚合数据有班级名
    assert "甲" not in body and "乙" not in body and "丙" not in body and "丁" not in body
    assert "未分班" not in body                 # 未分班不上榜（丁被口径排除）

    data = res.get_json()
    assert [c["name"] for c in data["classes"]] == ["一班"]
    assert data["classes"][0]["count"] == 2
    # 初始 0 分契约：甲乙各有一条综合 0 → 班均 0.0（真实成绩行口径）
    assert data["classes"][0]["avg"] == 0
    assert data["heatmap"]["classes"] == ["一班"]
    # 热力图有格子：一班×综合 = 0 分
    assert data["heatmap"]["data"] == [[0, 0, 0]]


def test_summary_expanded_fields(client):
    """扩充字段：summary 含 subjects 与 bands，且与登录版端点逐字段一致。"""
    cid = client.post("/api/classes", json={"name": "三班"}).get_json()["id"]
    client.post("/api/students", json={"name": "甲"})
    client.put("/api/students/甲/class", json={"class_id": cid})
    client.post("/api/scores", json={"name": "甲", "score": 88})

    res = client.get("/api/public/summary", headers={"Authorization": ""})
    assert res.status_code == 200
    body = res.get_data(as_text=True)
    assert "甲" not in body                            # 扩充后依旧无学生姓名

    data = res.get_json()
    assert [s["name"] for s in data["subjects"]] == ["综合"]
    assert data["subjects"][0]["avg"] == 88
    assert data["bands"][0]["key"] == "fail"           # 甲 88 分在良好档；fail 档 0 人
    assert sum(b["count"] for b in data["bands"]) == 1

    # 同源验证：与登录版端点逐字段一致
    assert data["subjects"] == client.get("/api/stats/subjects").get_json()
    assert data["bands"] == client.get("/api/stats/distribution").get_json()["bands"]


def test_private_routes_still_require_auth(client):
    """私有面纹丝不动：无凭据访问学生接口 → 401。"""
    for url in ("/api/students", "/api/trash", "/api/export"):
        res = client.get(url, headers={"Authorization": ""})
        assert res.status_code == 401, url


def test_summary_matches_private_endpoints(client):
    """同源验证：公开 summary 的班级统计与登录版 /api/stats/classes 完全一致。"""
    cid = client.post("/api/classes", json={"name": "三班"}).get_json()["id"]
    client.post("/api/students", json={"name": "甲"})
    client.put("/api/students/甲/class", json={"class_id": cid})
    client.post("/api/scores", json={"name": "甲", "score": 88})

    public = client.get("/api/public/summary", headers={"Authorization": ""}).get_json()
    private = client.get("/api/stats/classes").get_json()
    assert public["classes"] == private         # 同一份查询函数，数据必须相同
