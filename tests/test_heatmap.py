# -*- coding: utf-8 -*-
"""热力图·后端测试。验收场景来自 REQUIREMENTS.md《班级×科目 热力图》。
覆盖：聚合归位 / 未分班排除 / 空格子缺席。"""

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
    本文件要构造"只有指定科成绩"的场景，建完删掉那条 0。"""
    res = client.post("/api/students", json={"name": name})
    client.delete(f"/api/scores/{name}/1")   # 综合 id 恒为 1（TRUNCATE RESTART IDENTITY）
    return res


def make_class(client, name):
    return client.post("/api/classes", json={"name": name}).get_json()["id"]


def make_subject(client, name):
    return client.post("/api/subjects", json={"name": name}).get_json()["id"]


def put_score(client, name, score, subject_id):
    return client.put(f"/api/scores/{name}", json={"score": score, "subject_id": subject_id})


def transfer_to(client, name, class_id):
    return client.put(f"/api/students/{name}/class", json={"class_id": class_id})


def heatmap(client):
    return client.get("/api/stats/heatmap").get_json()


def test_heatmap_cells_in_place(client):
    """两班两科四人 → 4 格，每格平均分各归各位（坐标由 classes/subjects 索引决定）。"""
    c1 = make_class(client, "一班")
    c2 = make_class(client, "二班")
    math_id = make_subject(client, "数学")
    make_student(client, "甲"); transfer_to(client, "甲", c1)
    make_student(client, "乙"); transfer_to(client, "乙", c1)
    make_student(client, "丙"); transfer_to(client, "丙", c2)
    make_student(client, "丁"); transfer_to(client, "丁", c2)
    put_score(client, "甲", 80, math_id)
    put_score(client, "乙", 90, math_id)     # 一班数学 = (80+90)/2 = 85
    put_score(client, "丙", 60, math_id)
    put_score(client, "丁", 100, math_id)    # 二班数学 = 80

    h = heatmap(client)
    assert set(h["classes"]) == {"一班", "二班"}
    assert h["subjects"] == ["数学"]
    cells = {(h["classes"][r], h["subjects"][c]): v for r, c, v in h["data"]}
    assert cells[("一班", "数学")] == 85
    assert cells[("二班", "数学")] == 80


def test_heatmap_excludes_unassigned_and_empty_cells(client):
    """未分班学生不上图；某班没考某科 → 该格缺席（不是 0）。"""
    c1 = make_class(client, "一班")
    math_id = make_subject(client, "数学")
    art_id = make_subject(client, "美术")
    make_student(client, "甲"); transfer_to(client, "甲", c1)
    make_student(client, "乙")                       # 未分班
    put_score(client, "甲", 70, math_id)             # 一班只考了数学
    put_score(client, "乙", 95, art_id)              # 未分班考美术 → 不上图

    h = heatmap(client)
    assert h["classes"] == ["一班"]                  # 乙被排除
    assert h["subjects"] == ["数学"]                 # 美术只有未分班考 → 整科缺席
    assert h["data"] == [[0, 0, 70]]


def test_heatmap_deleted_student_not_counted(client):
    """回收站学生的成绩不进格子（is_deleted=0 在 JOIN 条件里）。"""
    c1 = make_class(client, "一班")
    math_id = make_subject(client, "数学")
    make_student(client, "甲"); transfer_to(client, "甲", c1)
    make_student(client, "乙"); transfer_to(client, "乙", c1)
    put_score(client, "甲", 80, math_id)
    put_score(client, "乙", 40, math_id)
    client.delete("/api/students/乙")                # 乙进回收站

    h = heatmap(client)
    assert h["data"] == [[0, 0, 80]]                 # 只剩甲的 80
