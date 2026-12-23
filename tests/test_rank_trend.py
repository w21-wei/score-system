# -*- coding: utf-8 -*-
"""名次趋势（历史回放）测试。契约见 REQUIREMENTS.md《名次趋势图》。
覆盖：逐变动点名次 / 并列跳号 / 对手删除退出比较池 / 未分班组 / 404 / 科目参数。"""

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


def make_subject(client, name):
    return client.post("/api/subjects", json={"name": name}).get_json()["id"]


def make_student(client, name, class_id=None):
    body = {"name": name}
    if class_id is not None:
        body["class_id"] = class_id
    return client.post("/api/students", json=body)


def put_score(client, name, score, subject_id=None):
    body = {"score": score}
    if subject_id is not None:
        body["subject_id"] = subject_id
    return client.put(f"/api/scores/{name}", json=body)


def trend(client, name, query=""):
    res = client.get(f"/api/students/{name}/rank-trend{query}")
    assert res.status_code == 200
    return res.get_json()


def test_rank_trend_replay(client):
    """回放主线：每个变动点一个名次，RANK 语义（并列同号、跳号），删除退出比较池。"""
    c1 = make_class(client, "一班")
    for n in ("甲", "乙", "丙"):
        make_student(client, n, c1)
    # 建学生各挂"录入 0"（综合）：三人都是 0 → 每人首个点并列第 1
    put_score(client, "甲", 90)          # 甲点：乙丙还是 0 → 第 1
    put_score(client, "乙", 90)          # 乙点：与甲并列第 1
    put_score(client, "丙", 70)          # 丙点：甲乙都 90 在上 → 第 3（跳号，没有第 2！）
    put_score(client, "甲", 80)          # 甲点：乙 90 在上 → 从第 1 掉到第 2
    # 删掉乙的综合分 → 乙退出比较池 → 甲下次变动回升
    assert client.delete("/api/scores/乙/1").status_code == 200
    put_score(client, "甲", 95)          # 甲点：只剩丙 70 → 回到第 1

    data = trend(client, "甲")
    assert data["subject"] == "综合"
    seq = [(p["score"], p["rank"]) for p in data["points"]]
    assert seq == [(0, 1), (90, 1), (80, 2), (95, 1)]
    # 丙的趋势独立可查：建学生的"录入 0"（当时并列第1）+ 后来的 70（甲乙都 90 → 第3）
    assert [(p["score"], p["rank"]) for p in trend(client, "丙")["points"]] == [(0, 1), (70, 3)]
    # 时间戳升序（折线的 x 轴必须单调）
    times = [p["time"] for p in data["points"]]
    assert times == sorted(times)


def test_rank_trend_unassigned_and_subject(client):
    """未分班学生在未分班组内比较；subject_id 切科目；label 不匹配的事件不掺和。"""
    math_id = make_subject(client, "数学")
    make_student(client, "丁")           # 未分班，自动综合 0
    make_student(client, "戊")           # 未分班
    put_score(client, "丁", 80, math_id)
    put_score(client, "戊", 90, math_id)
    put_score(client, "丁", 85, math_id)  # 戊进 90 后丁再变动 → 这次才轮到"被压到第 2"
    # 丁的数学趋势：戊 90 在上 → 第 2；综合 0 的事件（label=综合）不得混入数学趋势
    data = trend(client, "丁", f"?subject_id={math_id}")
    assert data["subject"] == "数学"
    assert [(p["score"], p["rank"]) for p in data["points"]] == [(80, 1), (85, 2)]
    # 戊：第 1
    assert [(p["score"], p["rank"]) for p in
            trend(client, "戊", f"?subject_id={math_id}")["points"]] == [(90, 1)]


def test_rank_trend_errors(client):
    make_student(client, "甲")
    # 学生不存在 → 404
    assert client.get("/api/students/不存在/rank-trend").status_code == 404
    # 科目不存在 → 400（比静默画空图诚实）
    assert client.get("/api/students/甲/rank-trend?subject_id=999").status_code == 400
