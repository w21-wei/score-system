# -*- coding: utf-8 -*-
"""批量录分工作台测试。契约见 REQUIREMENTS.md《批量录分工作台》。
覆盖：GET 现况（整班名单+未考 null+班内排名+404）/ POST 全部合法（审计分流）/
混合合法非法（逐行容错互不拖累）/ 参数边界（空 scores、科目不存在）。"""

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


def make_class(client, name):
    return client.post("/api/classes", json={"name": name}).get_json()["id"]


def make_student(client, name, class_id=None):
    body = {"name": name}
    if class_id is not None:
        body["class_id"] = class_id
    return client.post("/api/students", json=body)


def make_subject(client, name):
    return client.post("/api/subjects", json={"name": name}).get_json()["id"]


def put_score(client, name, score, subject_id=None):
    body = {"score": score}
    if subject_id is not None:
        body["subject_id"] = subject_id
    return client.put(f"/api/scores/{name}", json=body)


def seed(client):
    """一班：甲乙；二班：丙；科目：数学。甲已有数学 80。"""
    c1 = make_class(client, "一班")
    c2 = make_class(client, "二班")
    math_id = make_subject(client, "数学")
    make_student(client, "甲", c1)
    make_student(client, "乙", c1)
    make_student(client, "丙", c2)
    put_score(client, "甲", 80, math_id)
    return c1, c2, math_id


def test_batch_get_roster(client):
    """GET 现况：整班名单齐全（未考行 score=null），已有分行带分数和班内名次。"""
    c1, _c2, math_id = seed(client)
    res = client.get(f"/api/scores/batch?class_id={c1}&subject_id={math_id}")
    assert res.status_code == 200
    rows = {r["name"]: r for r in res.get_json()}
    assert set(rows) == {"甲", "乙"}                       # 整班名单，一人不少
    assert rows["甲"]["score"] == 80
    assert rows["甲"]["class_rank"] == 1                   # 一班数学只有甲
    assert rows["乙"]["score"] is None                     # 未考 = null（不是 0）
    assert rows["乙"]["class_rank"] is None


def test_batch_get_404s(client):
    """不存在的班级/科目 → 404（对齐项目"诚实报错"惯例）。"""
    c1, _c2, math_id = seed(client)
    assert client.get(f"/api/scores/batch?class_id=999&subject_id={math_id}").status_code == 404
    assert client.get(f"/api/scores/batch?class_id={c1}&subject_id=999").status_code == 404


def test_batch_save_all_valid_and_audit(client):
    """POST 全部合法：逐行入库；审计分流（首次录入 vs 覆盖更新）。"""
    _c1, _c2, math_id = seed(client)
    res = client.post("/api/scores/batch", json={
        "subject_id": math_id,
        "scores": [{"name": "甲", "score": 85}, {"name": "乙", "score": 90}],
    })
    assert res.status_code == 200
    data = res.get_json()
    assert data == {"total": 2, "saved": 2, "failed": []}

    # 落库核对：甲 80→85 走"更新"，乙首录 90 走"录入"
    hist_a = client.get("/api/history/甲").get_json()
    assert hist_a[0]["action"] == "更新"
    assert hist_a[0]["old"] == 80 and hist_a[0]["new"] == 85
    assert hist_a[0]["newLabel"] == "数学"
    hist_b = client.get("/api/history/乙").get_json()
    assert hist_b[0]["action"] == "录入"
    assert hist_b[0]["new"] == 90

    # 再来一轮：同科再改 = 继续走"更新"（upsert 覆盖语义与单条 POST 一致）
    res2 = client.post("/api/scores/batch", json={
        "subject_id": math_id,
        "scores": [{"name": "乙", "score": 95}],
    })
    assert res2.get_json()["saved"] == 1
    hist_b2 = client.get("/api/history/乙").get_json()
    assert hist_b2[0]["action"] == "更新"
    assert hist_b2[0]["old"] == 90 and hist_b2[0]["new"] == 95


def test_batch_save_partial_failures(client):
    """混合合法/非法：合法行入库，非法行进 failed，互不拖累（逐行容错）。"""
    _c1, _c2, math_id = seed(client)
    res = client.post("/api/scores/batch", json={
        "subject_id": math_id,
        "scores": [
            {"name": "甲", "score": 85},        # 合法
            {"name": "乙", "score": 200},       # 超范围
            {"name": "赵六", "score": 50},      # 学生不存在
            {"name": "丙", "score": "abc"},     # 非数字
        ],
    })
    data = res.get_json()
    assert data["total"] == 4
    assert data["saved"] == 1                                   # 只有甲入库
    failed = {f["name"]: f["reason"] for f in data["failed"]}
    assert failed["乙"] == "分数超出 0~100"
    assert failed["赵六"] == "学生不存在或已删除"
    assert failed["丙"] == "分数不是数字"

    # 验证"互不拖累"：乙/丙库里没有数学分，甲的 85 在
    roster = client.get(f"/api/scores/batch?class_id=1&subject_id={math_id}").get_json()
    by_name = {r["name"]: r["score"] for r in roster}
    assert by_name["甲"] == 85
    assert by_name["乙"] is None


def test_batch_save_edge_cases(client):
    """空 scores / 缺 scores / 科目不存在 → 400。"""
    seed(client)
    assert client.post("/api/scores/batch", json={"subject_id": 2, "scores": []}).status_code == 400
    assert client.post("/api/scores/batch", json={"subject_id": 2}).status_code == 400
    res = client.post("/api/scores/batch", json={
        "subject_id": 999,
        "scores": [{"name": "甲", "score": 85}],
    })
    assert res.status_code == 400
