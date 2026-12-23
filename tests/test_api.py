# -*- coding: utf-8 -*-
"""
接口自动化测试：用 Flask test_client 模拟请求，覆盖全部接口和回收站流程。
铁律：测试用真实数据库的"副本"（tmp_path 临时目录），绝不污染 score.db。
"""

import base64

import pytest

import server

from conftest import clean_tables, seed_students

CREDS = ("admin", "changeme2026")  # 与 server.py 的本地默认一致
AUTH_HEADER = {
    "Authorization": "Basic "
    + base64.b64encode(f"{CREDS[0]}:{CREDS[1]}".encode()).decode()
}


@pytest.fixture()
def client(test_schema):
    clean_tables()                 # 每个测试只清数据（1 次往返），schema 整场共用
    seed_students()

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


@pytest.mark.slow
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

@pytest.mark.slow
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

@pytest.mark.slow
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

@pytest.mark.slow
def test_history_records_add_update(client):
    client.post("/api/students", json={"name": "测试同学"})
    client.post("/api/scores", json={"name": "测试同学", "score": 60})
    client.put("/api/scores/测试同学", json={"score": 90})

    h = client.get("/api/history/测试同学").get_json()
    # 倒序：最新的"更新"在前；初始 0 分契约 → 录入(0) → 覆盖更新(0→60) → 更新(60→90)
    assert [x["action"] for x in h] == ["更新", "更新", "录入"]
    # 更新：旧 60 → 新 90
    assert h[0]["old"] == 60.0 and h[0]["new"] == 90.0
    # 覆盖更新：旧 0（建学生自动挂） → 新 60
    assert h[1]["old"] == 0 and h[1]["new"] == 60.0
    # 录入：旧值为空 → 新 0
    assert h[2]["old"] is None and h[2]["new"] == 0
    # 时间戳已自动生成
    assert all(x["time"] for x in h)
    # 操作者：来自登录凭据（测试客户端用的是 admin）
    assert all(x["operator"] == "admin" for x in h)


@pytest.mark.slow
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


@pytest.mark.slow
def test_export_excel_includes_class_column(client):
    """导出内容级断言：列序与网页列表一致（姓名/班级/门数/平均分/状态/班内排名），
    分班生带班名、未分班留空；末列为班内排名（无班生独占未分班组 → 第1）。"""
    import io

    from openpyxl import load_workbook

    cid = client.post("/api/classes", json={"name": "三班"}).get_json()["id"]
    client.post("/api/students", json={"name": "分班生", "class_id": cid})
    client.post("/api/students", json={"name": "无班生"})

    r = client.get("/api/export")
    wb = load_workbook(io.BytesIO(r.data))
    ws = wb["学生成绩"]
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0] == ("姓名", "班级", "门数", "平均分", "状态", "班内排名")
    by_name = {row[0]: row for row in rows[1:]}
    assert by_name["分班生"][1] == "三班"
    assert by_name["无班生"][1] in ("", None)  # 未分班留空
    # 初始 0 分契约：没改过分的学生 = 综合 0 → 门数 1、平均 0、不及格
    assert by_name["分班生"][2] == 1
    assert by_name["分班生"][3] in (0, 0.0)
    assert by_name["分班生"][4] == "不及格"
    # 班内排名：分班生在三班独一人 → 第1；未分班组里种子甲(综合80)第1、无班生(0分)第2
    assert by_name["分班生"][5] == 1
    assert by_name["无班生"][5] == 2
    # 种子乙一条成绩都没有（平均分 NULL）→ 不进名次表 → 留空（真正的"无成绩留空"路径）
    assert by_name["种子乙"][5] in ("", None)
    # 第三个工作表"成绩明细"：一行一条成绩，本身就是可导回的模板
    ws3 = wb["成绩明细"]
    tpl = list(ws3.iter_rows(values_only=True))
    assert tpl[0] == ("姓名", "科目", "分数", "班内排名")
