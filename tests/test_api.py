# -*- coding: utf-8 -*-
"""
接口自动化测试：用 Flask test_client 模拟请求，覆盖全部接口和回收站流程。
铁律：测试用真实数据库的"副本"（tmp_path 临时目录），绝不污染 score.db。
"""

import base64
import os

import pytest

import db
import server

CREDS = ("admin", "changeme2026")  # 与 server.py 的本地默认一致
AUTH_HEADER = {
    "Authorization": "Basic "
    + base64.b64encode(f"{CREDS[0]}:{CREDS[1]}".encode()).decode()
}


@pytest.fixture()
def client(monkeypatch):
    """测试隔离：每个测试用独立的 PG schema。
    本地默认 score_test；CI 里通过 CI_SCHEMA 环境变量传"运行编号"后缀，
    让每次 CI 运行有自己的 schema——跨分支并行也不会互拆（run#31/#32 的教训）。"""
    schema = os.environ.get("CI_SCHEMA", "score_test")
    monkeypatch.setattr(db, "SEARCH_PATH", schema)
    db.reset_cache()               # 丢弃旧连接：下一条连接才会带上新 search_path
    setup = db.get_conn()          # SET search_path = schema
    setup.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
    setup.execute(f"CREATE SCHEMA {schema}")
    setup.commit()
    db.ensure_schema()             # 在 score_test 里建表

    # 播种稳定测试数据：测试不依赖真实库的内容，只依赖这条可控起点
    seed = db.get_conn()
    seed.execute("INSERT INTO students (name) VALUES ('种子甲'), ('种子乙')")
    seed.execute(
        "INSERT INTO scores (student_id, score)"
        " SELECT id, 80 FROM students WHERE name = '种子甲'"
    )
    seed.commit()

    server.app.config["TESTING"] = True
    with server.app.test_client() as c:
        # 包一层 open，让每个请求自动携带登录证件
        orig_open = c.open

        def open_with_auth(*args, **kwargs):
            headers = kwargs.pop("headers", None) or {}
            headers.setdefault("Authorization", AUTH_HEADER["Authorization"])
            return orig_open(*args, headers=headers, **kwargs)

        c.open = open_with_auth
        yield c


# ---------- 认证 ----------

def test_unauthenticated_request_rejected(client):
    # 显式带一个空的 Authorization（覆盖包装器的默认证件）→ 必须被 401 拒绝
    r = client.get("/api/students", headers={"Authorization": ""})
    assert r.status_code == 401
    assert "WWW-Authenticate" in r.headers


def test_wrong_password_rejected(client):
    bad = base64.b64encode(b"admin:wrongpass").decode()
    r = client.get("/api/students", headers={"Authorization": f"Basic {bad}"})
    assert r.status_code == 401


# ---------- 查（GET）----------

def test_get_students_returns_envelope(client):
    r = client.get("/api/students", query_string={"per_page": 100})
    assert r.status_code == 200
    data = r.get_json()
    assert {"students", "total", "page", "per_page", "total_pages"} <= set(data)
    assert isinstance(data["students"], list)
    assert len(data["students"]) > 0
    assert data["total"] == len(data["students"])  # 每页够大时总数=本页行数
    for item in data["students"]:
        assert {"name", "count", "avg", "status", "statusText"} <= set(item)


def test_pagination_math(client):
    # 教训：测试禁止硬编码"库里应有几人"——真实数据会变，
    # 正确做法是先动态取基线（base），断言用 base ± 增量。
    base = client.get("/api/students", query_string={"per_page": 100}).get_json()["total"]
    client.post("/api/students", json={"name": "测试同学"})
    total = base + 1
    r = client.get("/api/students", query_string={"page": 1, "per_page": 3})
    data = r.get_json()
    assert data["page"] == 1 and data["per_page"] == 3
    assert len(data["students"]) == 3
    assert data["total"] == total
    assert data["total_pages"] == (total + 2) // 3  # 5 行/每页3 → 2 页（向上取整）
    r2 = client.get("/api/students", query_string={"page": 2, "per_page": 3})
    # 第 2 页：LIMIT 3 决定最多 3 行；剩余行数可能不足 3
    assert len(r2.get_json()["students"]) == min(3, total - 3)


def test_search_q_server_side(client):
    client.post("/api/students", json={"name": "测试同学"})
    r = client.get("/api/students", query_string={"q": "测试"})
    data = r.get_json()
    assert data["total"] == 1
    assert data["students"][0]["name"] == "测试同学"


def test_get_stats(client):
    r = client.get("/api/stats")
    assert r.status_code == 200
    stats = r.get_json()
    assert {"total", "maxAvg", "avg"} <= set(stats)
    assert stats["total"] > 0


# ---------- 增（POST）----------

def test_add_student_then_duplicate_conflict(client):
    r = client.post("/api/students", json={"name": "测试同学"})
    assert r.status_code == 201
    # 重复添加 → 409 Conflict
    assert client.post("/api/students", json={"name": "测试同学"}).status_code == 409


def test_add_student_empty_name_rejected(client):
    assert client.post("/api/students", json={"name": "   "}).status_code == 400
    assert client.post("/api/students", json={}).status_code == 400


def test_add_score_validation(client):
    client.post("/api/students", json={"name": "测试同学"})
    assert client.post("/api/scores", json={"name": "测试同学", "score": "abc"}).status_code == 400
    assert client.post("/api/scores", json={"name": "测试同学", "score": 999}).status_code == 400
    assert client.post("/api/scores", json={"name": "测试同学", "score": -1}).status_code == 400
    assert client.post("/api/scores", json={"name": "不存在的人", "score": 80}).status_code == 404
    assert client.post("/api/scores", json={"name": "测试同学", "score": 77}).status_code == 201


# ---------- 改（PUT）----------

def test_update_scores_replaces(client):
    client.post("/api/students", json={"name": "测试同学"})
    client.post("/api/scores", json={"name": "测试同学", "score": 60})
    r = client.put("/api/scores/测试同学", json={"score": 90})
    assert r.status_code == 200
    # 整体替换语义：平均分应变成 90 而不是 (60+90)/2
    data = client.get("/api/students", query_string={"per_page": 100}).get_json()
    target = [s for s in data["students"] if s["name"] == "测试同学"][0]
    assert target["avg"] == 90.0


# ---------- 删（软删除 / 还原 / 彻底删除）----------

def test_soft_delete_restore_purge_cycle(client):
    client.post("/api/students", json={"name": "测试同学"})
    client.post("/api/scores", json={"name": "测试同学", "score": 80})

    # 软删除：从在读消失，出现在回收站
    assert client.delete("/api/students/测试同学").status_code == 200
    names = [s["name"] for s in
             client.get("/api/students", query_string={"per_page": 100}).get_json()["students"]]
    assert "测试同学" not in names
    trash = [s["name"] for s in client.get("/api/trash").get_json()]
    assert "测试同学" in trash

    # 还原：回到在读，回收站清空
    assert client.post("/api/students/测试同学/restore").status_code == 200
    names = [s["name"] for s in
             client.get("/api/students", query_string={"per_page": 100}).get_json()["students"]]
    assert "测试同学" in names

    # 再删 → 彻底删除：两边都消失，成绩也没了
    client.delete("/api/students/测试同学")
    assert client.delete("/api/trash/测试同学").status_code == 200
    assert client.get("/api/trash").get_json() == []
    names = [s["name"] for s in
             client.get("/api/students", query_string={"per_page": 100}).get_json()["students"]]
    assert "测试同学" not in names


def test_delete_nonexistent_returns_404(client):
    assert client.delete("/api/students/不存在的人").status_code == 404


# ---------- 审计历史 ----------

def test_history_records_add_update(client):
    client.post("/api/students", json={"name": "测试同学"})
    client.post("/api/scores", json={"name": "测试同学", "score": 60})
    client.put("/api/scores/测试同学", json={"score": 90})

    h = client.get("/api/history/测试同学").get_json()
    # 倒序：最新的"更新"在前
    assert [x["action"] for x in h] == ["更新", "录入"]
    # 更新：旧 60 → 新 90
    assert h[0]["old"] == 60.0 and h[0]["new"] == 90.0
    # 录入：旧值为空 → 新 60
    assert h[1]["old"] is None and h[1]["new"] == 60.0
    # 时间戳已自动生成
    assert all(x["time"] for x in h)
    # 操作者：来自登录凭据（测试客户端用的是 admin）
    assert all(x["operator"] == "admin" for x in h)


def test_history_records_purge(client):
    client.post("/api/students", json={"name": "测试同学"})
    client.post("/api/scores", json={"name": "测试同学", "score": 80})
    client.delete("/api/students/测试同学")
    client.delete("/api/trash/测试同学")

    h = client.get("/api/history/测试同学").get_json()
    assert h[0]["action"] == "彻底删除"
    assert h[0]["old"] == 80.0 and h[0]["new"] is None


# ---------- 导出 Excel ----------

def test_export_excel(client):
    client.post("/api/students", json={"name": "测试同学"})
    r = client.get("/api/export")
    assert r.status_code == 200
    # xlsx 本质是 zip 包：合法文件前两个字节是 PK
    assert r.data[:2] == b"PK"
    assert "spreadsheetml" in r.headers["Content-Type"]
    # download_name 里有中文文件名（RFC 5987 编码），确保 attachment 语义
    assert "attachment" in r.headers["Content-Disposition"]


def test_export_excel_includes_class_column(client):
    """导出内容级断言：列序与网页列表一致（姓名/班级/门数/平均分/状态），
    分班生带班名、未分班留空。"""
    import io

    from openpyxl import load_workbook

    cid = client.post("/api/classes", json={"name": "三班"}).get_json()["id"]
    client.post("/api/students", json={"name": "分班生", "class_id": cid})
    client.post("/api/students", json={"name": "无班生"})

    r = client.get("/api/export")
    wb = load_workbook(io.BytesIO(r.data))
    ws = wb["学生成绩"]
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0] == ("姓名", "班级", "门数", "平均分", "状态")
    by_name = {row[0]: row for row in rows[1:]}
    assert by_name["分班生"][1] == "三班"
    assert by_name["无班生"][1] in ("", None)  # 未分班留空
    assert by_name["分班生"][2:] == (0, None, "暂无成绩")  # 没录成绩的学生
    # 第三个工作表"导入模板"：填上分数即可导回（round-trip 闭环）
    ws3 = wb["导入模板"]
    tpl = list(ws3.iter_rows(values_only=True))
    assert tpl[0] == ("姓名", "分数", "班级")
