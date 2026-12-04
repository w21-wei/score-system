# -*- coding: utf-8 -*-
"""
Excel 批量导入接口测试。验收场景来自 REQUIREMENTS.md 的清单。
技巧：测试用 openpyxl 在内存里现造 xlsx（BytesIO），不依赖磁盘上的固定文件。
铁律沿用 test_api.py：独立 score_test schema，绝不碰真数据。
"""

import base64
import io

import pytest
from openpyxl import Workbook

import db
import server

CREDS = ("admin", "changeme2026")
AUTH_HEADER = {
    "Authorization": "Basic "
    + base64.b64encode(f"{CREDS[0]}:{CREDS[1]}".encode()).decode()
}


def make_xlsx(rows):
    """在内存里造一个 xlsx：表头固定 姓名/分数，rows 是数据行列表。"""
    wb = Workbook()
    ws = wb.active
    ws.append(["姓名", "分数"])
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)  # 读完指针归零，否则 Flask 收到空文件
    return buf


def upload(client, buf, filename="test.xlsx"):
    """multipart 上传：data 里放 (文件对象, 文件名)，content_type 必须是 multipart。"""
    return client.post(
        "/api/import",
        data={"file": (buf, filename)},
        content_type="multipart/form-data",
    )


@pytest.fixture()
def client(monkeypatch):
    """与 test_api.py 完全同款的隔离 fixture（复制其模式，不即兴发挥）。"""
    monkeypatch.setattr(db, "SEARCH_PATH", "score_test")
    db.reset_cache()
    setup = db.get_conn()
    setup.execute("DROP SCHEMA IF EXISTS score_test CASCADE")
    setup.execute("CREATE SCHEMA score_test")
    setup.commit()
    db.ensure_schema()

    seed = db.get_conn()
    seed.execute("INSERT INTO students (name) VALUES ('种子甲'), ('种子乙')")
    seed.execute(
        "INSERT INTO scores (student_id, score)"
        " SELECT id, 80 FROM students WHERE name = '种子甲'"
    )
    seed.commit()

    server.app.config["TESTING"] = True
    with server.app.test_client() as c:
        orig_open = c.open

        def open_with_auth(*args, **kwargs):
            headers = kwargs.pop("headers", None) or {}
            headers.setdefault("Authorization", AUTH_HEADER["Authorization"])
            return orig_open(*args, headers=headers, **kwargs)

        c.open = open_with_auth
        yield c


# ---------- 正常导入 ----------

def test_import_inserts_new_students(client):
    buf = make_xlsx([("新学生丙", 85), ("新学生丁", 92.5)])
    res = upload(client, buf)
    assert res.status_code == 200
    body = res.get_json()
    assert body["total"] == 2
    assert body["inserted"] == 2
    assert body["updated"] == 0
    assert body["failed"] == []
    # 落库验证：列表里真的多了两个人
    listing = client.get("/api/students?per_page=100").get_json()
    names = [s["name"] for s in listing["students"]]
    assert "新学生丙" in names and "新学生丁" in names


def test_import_updates_existing_student(client):
    # 种子甲已存在且已有 80 分：导入 90 应走"覆盖更新"
    buf = make_xlsx([("种子甲", 90)])
    body = upload(client, buf).get_json()
    assert body["updated"] == 1
    assert body["inserted"] == 0
    # 历史表留痕：能看到 80 → 90 的变更，动作类型是"导入"
    hist = client.get("/api/history/种子甲").get_json()
    assert any(
        h["action"] == "导入" and h["old"] == 80 and h["new"] == 90 for h in hist
    )


def test_import_mixed_reports_failed_rows(client):
    # 行号从 xlsx 的真实行算：表头是第 1 行，第一条数据是第 2 行
    buf = make_xlsx([
        ("合法生", 77),          # 第 2 行：入库
        ("", 50),                # 第 3 行：姓名为空
        ("小数生", "abc"),       # 第 4 行：分数不是数字
        ("超纲生", 120),         # 第 5 行：分数超出 0~100
    ])
    body = upload(client, buf).get_json()
    assert body["total"] == 4
    assert body["inserted"] == 1
    assert body["updated"] == 0
    assert [(f["row"], f["name"], f["reason"]) for f in body["failed"]] == [
        (3, "", "姓名为空"),
        (4, "小数生", "分数不是数字"),
        (5, "超纲生", "分数超出 0~100"),
    ]
    # 合法行确实进了库，非法行没进
    listing = client.get("/api/students?per_page=100").get_json()
    names = [s["name"] for s in listing["students"]]
    assert "合法生" in names
    assert "小数生" not in names and "超纲生" not in names


# ---------- 文件级校验 ----------

def test_import_rejects_non_xlsx(client):
    res = upload(client, io.BytesIO(b"name,score\nx,1\n"), filename="fake.csv")
    assert res.status_code == 400
    assert "xlsx" in res.get_json()["error"]


def test_import_rejects_oversized_file(client, monkeypatch):
    # 不真造 2MB 文件：把上限常量临时改小，验证"超限拒绝"这条分支
    monkeypatch.setattr(server, "MAX_IMPORT_SIZE", 10)
    res = upload(client, make_xlsx([("甲", 60)]))
    assert res.status_code == 400


def test_import_header_only_file(client):
    buf = make_xlsx([])
    body = upload(client, buf).get_json()
    assert body["total"] == 0
    assert body["inserted"] == 0 and body["updated"] == 0 and body["failed"] == []


def test_import_requires_auth(client):
    # 显式清掉自动带的证件 → 必须 401
    res = client.post(
        "/api/import",
        data={"file": (make_xlsx([("甲", 60)]), "test.xlsx")},
        content_type="multipart/form-data",
        headers={"Authorization": ""},
    )
    assert res.status_code == 401
