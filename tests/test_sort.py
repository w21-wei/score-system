# -*- coding: utf-8 -*-
"""
列表排序接口测试。验收场景来自 REQUIREMENTS.md。
重点：ORDER BY 白名单（非法值回退默认，绝不注入）、NULLS LAST。
fixture 模式复制自 test_api.py（独立 schema，绝不碰真数据）。
"""

import base64
import os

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
    seed_students()  # 甲=80 分，乙=无分数：排序断言的基准数据

    server.app.config["TESTING"] = True
    with server.app.test_client() as c:
        orig_open = c.open

        def open_with_auth(*args, **kwargs):
            headers = kwargs.pop("headers", None) or {}
            headers.setdefault("Authorization", AUTH_HEADER["Authorization"])
            return orig_open(*args, headers=headers, **kwargs)

        c.open = open_with_auth
        yield c


def add_scored_student(client, name, scores):
    """辅助：建学生并录入若干成绩（多门就多次调接口）。"""
    client.post("/api/students", json={"name": name})
    for s in scores:
        client.post("/api/scores", json={"name": name, "score": s})


def strip_zero(client, name):
    """剥离建学生自动挂的综合 0（《新学生初始 0 分》契约）——
    本文件要构造"无成绩"场景（NULLS LAST 的验证对象）。"""
    client.delete(f"/api/scores/{name}/1")


def names_of(client, query=""):
    rows = client.get(f"/api/students?per_page=100{query}").get_json()["students"]
    return [r["name"] for r in rows]


@pytest.fixture()
def graded(client):
    """可预期的成绩布局：A=90, 甲=80, B=70, C=55；乙 和 无成绩生 没有分数。"""
    add_scored_student(client, "学生A", [90])
    add_scored_student(client, "学生B", [70])
    add_scored_student(client, "学生C", [55])
    client.post("/api/students", json={"name": "无成绩生"})
    strip_zero(client, "无成绩生")
    return client


# ---------- 平均分排序 ----------

def test_sort_avg_desc_nulls_last(graded):
    names = names_of(graded, "&sort=avg&order=desc")
    assert names[:4] == ["学生A", "种子甲", "学生B", "学生C"]  # 90,80,70,55
    assert set(names[4:]) == {"种子乙", "无成绩生"}            # 无分数垫底


def test_sort_avg_asc_nulls_still_last(graded):
    names = names_of(graded, "&sort=avg&order=asc")
    assert names[:4] == ["学生C", "学生B", "种子甲", "学生A"]  # 55,70,80,90
    assert set(names[4:]) == {"种子乙", "无成绩生"}            # NULLS LAST 对升序也生效


def test_sort_count_desc(client, graded):
    # 学生A 录第二门（数学）→ count=2，排最前；并列和 NULL 的内部次序 SQL 不保证 → 用集合断言
    math_id = client.post("/api/subjects", json={"name": "数学"}).get_json()["id"]
    client.post("/api/scores", json={"name": "学生A", "score": 85, "subject_id": math_id})
    names = names_of(client, "&sort=count&order=desc")
    assert names[0] == "学生A"
    assert set(names[-2:]) == {"种子乙", "无成绩生"}


# ---------- 白名单：非法值回退默认 ----------

def test_invalid_sort_falls_back_to_name(client, graded):
    # 注入串必须被白名单挡下：排序结果与合法 sort=name 的对照组完全一致
    # （不直接断言 Ann/种子甲 谁前谁后——那取决于数据库 collation，测试不该依赖它）
    client.post("/api/students", json={"name": "Ann"})
    client.post("/api/scores", json={"name": "Ann", "score": 70})
    client.post("/api/students", json={"name": "Ben"})
    client.post("/api/scores", json={"name": "Ben", "score": 90})

    control = names_of(client, "&sort=name&order=desc")
    injected = names_of(client, "&sort=DROP TABLE students;--&order=desc")
    assert injected == control
    assert set(injected) >= {"Ann", "Ben"}  # 表没被"删"：注入被挡下了


def test_invalid_order_falls_back_to_asc(graded):
    names = names_of(graded, "&sort=avg&order=sideways")
    assert names[:4] == ["学生C", "学生B", "种子甲", "学生A"]  # 回退升序


# ---------- 与其他参数叠加 ----------

def test_sort_combines_with_search(client, graded):
    client.post("/api/students", json={"name": "好生"})
    client.post("/api/scores", json={"name": "好生", "score": 90})
    client.post("/api/students", json={"name": "差生"})
    client.post("/api/scores", json={"name": "差生", "score": 55})
    names = names_of(client, "&sort=avg&order=desc&q=%E5%A5%BD")  # q=好（唯一命中"好生"）
    assert names == ["好生"]
