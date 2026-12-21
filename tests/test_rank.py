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
    """建学生并剥离自动挂的综合 0（初始 0 分契约）。
    本文件要构造"无成绩学生"场景（如丁），建完删掉那条 0。"""
    res = client.post("/api/students", json={"name": name})
    client.delete(f"/api/scores/{name}/1")   # 综合 id 恒为 1（TRUNCATE RESTART IDENTITY）
    return res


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


def rank_map_with_class(client, class_id, subject_id=None):
    """带班级口径的排名映射：class_id 必传（0=未分班），subject_id 可选。"""
    params = [f"class_id={class_id}"]
    if subject_id is not None:
        params.append(f"subject_id={subject_id}")
    return {r["name"]: r["rank"] for r in client.get("/api/rank?" + "&".join(params)).get_json()}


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


def make_class(client, name):
    return client.post("/api/classes", json={"name": name}).get_json()["id"]


def transfer_to(client, name, class_id):
    return client.put(f"/api/students/{name}/class", json={"class_id": class_id})


@pytest.mark.slow
def test_rank_within_class(client):
    """班内排名：三班两人 + 二班一人，class_id=三班 → 只在三班内部排名。"""
    seed_scores(client)   # 甲=综合90, 乙=综合90, 丙=综合70
    san = make_class(client, "三班")
    er = make_class(client, "二班")
    transfer_to(client, "甲", san)
    transfer_to(client, "丙", er)   # 丙去二班，乙留未分班

    assert rank_map(client, None) is not None  # 冒烟：综合口径不炸
    in_class = rank_map_with_class(client, san)
    assert in_class == {"甲": 1}               # 三班只有甲有分，班内第 1
    overall = rank_map(client)
    assert overall == {"乙": 1, "甲": 2, "丙": 3}   # 跨班总榜不受班级参数影响


@pytest.mark.slow
def test_rank_undecided_class(client):
    """class_id=0 = 未分班口径：乙（未分班）上榜，分到班的甲丙不出现。"""
    seed_scores(client)
    san = make_class(client, "三班")
    transfer_to(client, "甲", san)
    transfer_to(client, "丙", san)

    ranks = rank_map_with_class(client, 0)
    assert ranks == {"乙": 1}


@pytest.mark.slow
def test_rank_class_and_subject_combo(client):
    """科目×班级组合：数学×三班——只有甲有数学分且在三班 → 甲第 1。"""
    seed_scores(client)
    san = make_class(client, "三班")
    math_id = next(s["id"] for s in client.get("/api/subjects").get_json() if s["name"] == "数学")
    transfer_to(client, "甲", san)
    transfer_to(client, "乙", san)   # 乙也在三班，但没数学分 → 不上榜

    ranks = rank_map_with_class(client, san, subject_id=math_id)
    assert ranks == {"甲": 1}


def test_rank_bad_class_param(client):
    """class_id 非数字：400。"""
    res = client.get("/api/rank?class_id=xyz")
    assert res.status_code == 400
    assert "数字" in res.get_json()["error"]
