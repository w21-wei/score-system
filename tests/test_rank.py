# -*- coding: utf-8 -*-
"""排名列·后端测试。验收场景来自 REQUIREMENTS.md《列表页排名列》。
覆盖：RANK 并列跳号（1,1,3）/ 综合口径默认 / 科目过滤（无成绩不上榜）/ 非法参数 400。"""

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


def make_student(client, name):
    return client.post("/api/students", json={"name": name})


def make_subject(client, name):
    return client.post("/api/subjects", json={"name": name}).get_json()["id"]


def put_score(client, name, score, subject_id=None):
    body = {"score": score}
    if subject_id is not None:
        body["subject_id"] = subject_id
    return client.put(f"/api/scores/{name}", json=body)


def seed_scores(client):
    """播种：甲（综合 90 + 数学 80）、乙（综合 90）、丙（综合 70）、丁（无分）。"""
    for n in ("甲", "乙", "丙", "丁"):
        make_student(client, n)
    math_id = make_subject(client, "数学")
    put_score(client, "甲", 90)               # 综合
    put_score(client, "甲", 80, math_id)      # 数学
    put_score(client, "乙", 90)               # 综合
    put_score(client, "丙", 70)               # 综合
    return math_id


def rank_map(client, subject_id=None):
    url = "/api/rank" if subject_id is None else f"/api/rank?subject_id={subject_id}"
    return {r["name"]: r["rank"] for r in client.get(url).get_json()}


def test_rank_tie_skips_number(client):
    """并列跳号：综合科两人同分 90 → 都是第 1，70 分的是第 3（不是第 2）。"""
    seed_scores(client)
    zonghe_id = 1  # TRUNCATE RESTART IDENTITY 后综合的 id 恒为 1
    ranks = rank_map(client, zonghe_id)
    assert ranks["甲"] == 1
    assert ranks["乙"] == 1
    assert ranks["丙"] == 3      # RANK 的跳号特性（DENSE_RANK 才会是 2）
    assert "丁" not in ranks     # 无成绩不上榜


def test_rank_default_overall(client):
    """综合口径（缺省）：按全科平均分排。甲=(90+80)/2=85 → 乙90 第1、甲85 第2、丙70 第3。"""
    seed_scores(client)
    ranks = rank_map(client)
    assert ranks == {"乙": 1, "甲": 2, "丙": 3}


def test_rank_single_subject_only(client):
    """指定数学：只有甲有数学成绩 → 榜上只有甲，第 1；甲的综合分不掺进来。"""
    math_id = seed_scores(client)
    ranks = rank_map(client, math_id)
    assert ranks == {"甲": 1}


def test_rank_bad_subject_param(client):
    """subject_id 非数字：400 + 错误文案，不 500。"""
    res = client.get("/api/rank?subject_id=abc")
    assert res.status_code == 400
    assert "数字" in res.get_json()["error"]
