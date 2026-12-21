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


# ---------- 科目删除（科目管理界面） ----------

def test_delete_empty_subject_ok(client):
    sid = make_subject(client, "体育")
    res = client.delete(f"/api/subjects/{sid}")
    assert res.status_code == 200
    subs = client.get("/api/subjects").get_json()
    assert not any(s["id"] == sid for s in subs)


def test_delete_default_subject_rejected(client):
    zonghe = next(s for s in client.get("/api/subjects").get_json()
                  if s["name"] == "综合")
    res = client.delete(f"/api/subjects/{zonghe['id']}")
    assert res.status_code == 400
    assert "不允许删除" in res.get_json()["error"]


def test_delete_subject_with_scores_conflict(client):
    sid = make_subject(client, "数学")
    client.post("/api/students", json={"name": "分科生"})
    client.post("/api/scores", json={"name": "分科生", "score": 92, "subject_id": sid})
    res = client.delete(f"/api/subjects/{sid}")
    assert res.status_code == 409
    assert "1 条成绩" in res.get_json()["error"]
    # 拒删后科目还在
    assert any(s["id"] == sid for s in client.get("/api/subjects").get_json())


def test_delete_subject_not_found(client):
    res = client.delete("/api/subjects/99999")
    assert res.status_code == 404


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


# ---------- 二期：按科目算分 + 各科统计 ----------

@pytest.fixture()
def subject_data(client):
    """可预期布局：甲 数学90/物理60，乙 数学70（都不分班）；丙 在 三班 只考 数学80。"""
    math_id = make_subject(client, "数学")
    phy_id = make_subject(client, "物理")
    cid = client.post("/api/classes", json={"name": "三班"}).get_json()["id"]
    for name, subj, score in [("甲生", math_id, 90), ("甲生", phy_id, 60),
                              ("乙生", math_id, 70)]:
        client.post("/api/students", json={"name": name})
        client.post("/api/scores", json={"name": name, "score": score, "subject_id": subj})
    client.post("/api/students", json={"name": "丙生", "class_id": cid})
    client.post("/api/scores", json={"name": "丙生", "score": 80, "subject_id": math_id})
    return {"math": math_id, "phy": phy_id, "class": cid}


def test_subject_filter_changes_aggregation(client, subject_data):
    # 数学维度：甲=90（1门），乙=70；物理维度：甲=60，乙 没考 → null
    rows = client.get(f"/api/students?per_page=100&subject_id={subject_data['math']}").get_json()["students"]
    by = {r["name"]: r for r in rows}
    assert by["甲生"]["count"] == 1 and by["甲生"]["avg"] == 90
    assert by["乙生"]["avg"] == 70

    rows = client.get(f"/api/students?per_page=100&subject_id={subject_data['phy']}").get_json()["students"]
    by = {r["name"]: r for r in rows}
    assert by["甲生"]["avg"] == 60
    assert by["乙生"]["avg"] is None          # 物理没考过 → 暂无成绩
    assert by["乙生"]["statusText"] == "暂无成绩"


def test_no_subject_filter_aggregates_all(client, subject_data):
    # 不传 subject_id：甲 = 数学90 + 物理60 + 初始综合0 → 门数 3，均 (0+90+60)/3=50
    # （《新学生初始 0 分》契约：建学生自动挂综合 0，是真实成绩行）
    rows = client.get("/api/students?per_page=100").get_json()["students"]
    by = {r["name"]: r for r in rows}
    assert by["甲生"]["count"] == 3
    assert by["甲生"]["avg"] == 50


def test_subject_filter_combines_with_class(client, subject_data):
    # 三班 + 数学：只有 丙生（80）；甲乙不在三班
    q = f"&subject_id={subject_data['math']}&class_id={subject_data['class']}"
    rows = client.get(f"/api/students?per_page=100{q}").get_json()["students"]
    assert [(r["name"], r["avg"]) for r in rows] == [("丙生", 80)]


def test_stats_subjects_endpoint(client, subject_data):
    stats = client.get("/api/stats/subjects").get_json()
    by_name = {s["name"]: s for s in stats}
    assert by_name["数学"]["count"] == 3 and by_name["数学"]["avg"] == 80  # (90+70+80)/3
    assert by_name["物理"]["avg"] == 60
    # 按平均分降序：数学(80) 在 物理(60) 前；综合(三条初始 0) 垫底
    order = [s["name"] for s in stats]
    assert order.index("数学") < order.index("物理") < order.index("综合")
    assert by_name["综合"]["count"] == 3          # 甲乙丙各一条初始 0
    assert by_name["综合"]["avg"] == 0
