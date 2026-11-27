# -*- coding: utf-8 -*-
"""
接口自动化测试：用 Flask test_client 模拟请求，覆盖全部接口和回收站流程。
铁律：测试用真实数据库的"副本"（tmp_path 临时目录），绝不污染 score.db。
"""

import base64
import shutil

import pytest

import server

CREDS = ("admin", "changeme2026")  # 与 server.py 的本地默认一致
AUTH_HEADER = {
    "Authorization": "Basic "
    + base64.b64encode(f"{CREDS[0]}:{CREDS[1]}".encode()).decode()
}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """每个测试函数都会得到一份全新的数据库副本 + 测试客户端。
    tmp_path：pytest 提供的临时目录（每个测试独立，自动清理）
    monkeypatch.setattr：临时替换 server.DB_FILE 指向副本，测试结束自动还原
    """
    test_db = tmp_path / "test_score.db"
    shutil.copy("score.db", test_db)
    monkeypatch.setattr(server, "DB_FILE", str(test_db))
    server.app.config["TESTING"] = True
    with server.app.test_client() as c:
        # 简单可靠的方案：包一层 open，让每个请求自动携带登录证件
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

def test_get_students_returns_list(client):
    r = client.get("/api/students")
    assert r.status_code == 200
    data = r.get_json()
    assert isinstance(data, list)
    assert len(data) > 0
    for item in data:
        assert {"name", "count", "avg", "status", "statusText"} <= set(item)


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
    students = client.get("/api/students").get_json()
    target = [s for s in students if s["name"] == "测试同学"][0]
    assert target["avg"] == 90.0


# ---------- 删（软删除 / 还原 / 彻底删除）----------

def test_soft_delete_restore_purge_cycle(client):
    client.post("/api/students", json={"name": "测试同学"})
    client.post("/api/scores", json={"name": "测试同学", "score": 80})

    # 软删除：从在读消失，出现在回收站
    assert client.delete("/api/students/测试同学").status_code == 200
    assert "测试同学" not in [s["name"] for s in client.get("/api/students").get_json()]
    assert "测试同学" in [s["name"] for s in client.get("/api/trash").get_json()]

    # 还原：回到在读，回收站清空
    assert client.post("/api/students/测试同学/restore").status_code == 200
    assert "测试同学" in [s["name"] for s in client.get("/api/students").get_json()]

    # 再删 → 彻底删除：两边都消失，成绩也没了
    client.delete("/api/students/测试同学")
    assert client.delete("/api/trash/测试同学").status_code == 200
    assert client.get("/api/trash").get_json() == []
    students = client.get("/api/students").get_json()
    assert "测试同学" not in [s["name"] for s in students]
    backup_check = [s for s in students if s["name"] == "测试同学"]
    assert backup_check == []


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


def test_history_records_purge(client):
    client.post("/api/students", json={"name": "测试同学"})
    client.post("/api/scores", json={"name": "测试同学", "score": 80})
    client.delete("/api/students/测试同学")
    client.delete("/api/trash/测试同学")

    h = client.get("/api/history/测试同学").get_json()
    assert h[0]["action"] == "彻底删除"
    assert h[0]["old"] == 80.0 and h[0]["new"] is None
