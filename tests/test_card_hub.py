# -*- coding: utf-8 -*-
"""学生卡片操作中枢·后端测试。验收场景来自 REQUIREMENTS.md。
覆盖：DELETE /api/scores/<name>/<subject_id> 的删除成功 + 审计留痕 + 三种 404。"""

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


def make_subject(client, name):
    return client.post("/api/subjects", json={"name": name}).get_json()["id"]


def put_score(client, name, score, subject_id=None):
    body = {"score": score}
    if subject_id is not None:
        body["subject_id"] = subject_id
    return client.put(f"/api/scores/{name}", json=body)


@pytest.mark.slow
def test_delete_score_ok_and_audited(client):
    """删除成功：接口返回 200，审计记"删除"（old=被删分数，label=科目名）。"""
    clean_tables()
    seed_students()  # 种子甲：综合 80
    subs = client.get("/api/subjects").get_json()
    zonghe_id = next(s["id"] for s in subs if s["name"] == "综合")
    res = client.delete(f"/api/scores/种子甲/{zonghe_id}")
    assert res.status_code == 200
    assert "已删除" in res.get_json()["message"]

    # 成绩真的没了
    scores = client.get("/api/students/种子甲/scores").get_json()
    assert scores == []

    # 审计留痕：删除 + old=80 + label=综合
    hist = client.get("/api/history/种子甲").get_json()
    entry = next(h for h in hist if h["action"] == "删除")
    assert entry["old"] == 80
    assert entry["new"] is None
    assert entry["newLabel"] == "综合"


def test_delete_score_student_not_found(client):
    clean_tables()
    seed_students()
    res = client.delete("/api/scores/不存在的人/1")
    assert res.status_code == 404
    assert "不存在" in res.get_json()["error"]


def test_delete_score_subject_not_found(client):
    clean_tables()
    seed_students()
    res = client.delete("/api/scores/种子甲/99999")
    assert res.status_code == 404
    assert "科目不存在" in res.get_json()["error"]


def test_delete_score_no_score_404(client):
    clean_tables()
    seed_students()  # 种子乙没有任何成绩
    subs = client.get("/api/subjects").get_json()
    zonghe_id = next(s["id"] for s in subs if s["name"] == "综合")
    res = client.delete(f"/api/scores/种子乙/{zonghe_id}")
    assert res.status_code == 404
    assert "无需删除" in res.get_json()["error"]


def test_delete_score_requires_auth(client):
    c = server.app.test_client()
    assert c.delete("/api/scores/种子甲/1").status_code == 401
