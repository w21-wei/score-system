# -*- coding: utf-8 -*-
"""学习科目一期测试。验收场景来自 REQUIREMENTS.md。
设施来自 tests/conftest.py（会话级 schema + TRUNCATE 清数据）。
迁移类用例（老成绩划归"综合"）直接用 SQL 造"无科目的老成绩"来复现。"""

import base64

import pytest

import db
import server
from conftest import clean_tables  # conftest 的普通函数要显式导入（fixture 才自动注入）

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


def legacy_score(client, student_name, score):
    """模拟"老成绩"：直接 SQL 插一条没有科目的成绩（迁移前的世界）。"""
    conn = db.get_conn()
    conn.execute("INSERT INTO students (name) VALUES (%s)", (student_name,))
    conn.execute(
        "INSERT INTO scores (student_id, score) VALUES (%s, %s)",
        (conn.execute("SELECT id FROM students WHERE name=%s",
                      (student_name,)).fetchone()[0], score),
    )
    conn.commit()


# ---------- 迁移 ----------

def test_migration_assigns_legacy_scores_to_default(client):
    # 直接 SQL 造老成绩（无科目）→ ensure_schema 已在 fixture 里跑过，
    # 这里再显式调一次验证幂等 + 划归
    legacy_score(client, "老生甲", 88)
    db.ensure_schema()
    # 综合科目存在，老成绩挂在它名下
    subs = client.get("/api/subjects").get_json()
    zonghe = next(s for s in subs if s["name"] == "综合")
    assert zonghe["count"] == 1


def test_ensure_schema_idempotent(client):
    # 重复执行：不重复建"综合"、不报错
    db.ensure_schema()
    db.ensure_schema()
    subs = client.get("/api/subjects").get_json()
    assert [s["name"] for s in subs if s["name"] == "综合"].count("综合") == 1


# ---------- 科目 CRUD ----------

def test_create_subject_and_list(client):
    sid = make_subject(client, "数学")
    subs = client.get("/api/subjects").get_json()
    assert any(s["id"] == sid and s["name"] == "数学" and s["count"] == 0
               for s in subs)


def test_duplicate_subject_conflict(client):
    make_subject(client, "数学")
    res = client.post("/api/subjects", json={"name": "数学"})
    assert res.status_code == 409


def test_create_subject_empty_name_rejected(client):
    res = client.post("/api/subjects", json={"name": "  "})
    assert res.status_code == 400


# ---------- 录分带科目 ----------

def test_add_score_with_subject(client):
    sid = make_subject(client, "数学")
    client.post("/api/students", json={"name": "分科生"})
    res = client.post("/api/scores", json={"name": "分科生", "score": 92, "subject_id": sid})
    assert res.status_code == 201
    # 审计 label 带科目名
    hist = client.get("/api/history/分科生").get_json()
    assert any(h["action"] == "录入" and h["newLabel"] == "数学" for h in hist)


def test_add_score_without_subject_goes_to_default(client):
    client.post("/api/students", json={"name": "默认科生"})
    client.post("/api/scores", json={"name": "默认科生", "score": 75})
    subs = client.get("/api/subjects").get_json()
    zonghe = next(s for s in subs if s["name"] == "综合")
    assert zonghe["count"] == 1


def test_add_score_nonexistent_subject(client):
    client.post("/api/students", json={"name": "某生"})
    res = client.post("/api/scores", json={"name": "某生", "score": 80, "subject_id": 999})
    assert res.status_code == 400
