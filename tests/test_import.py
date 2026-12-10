# -*- coding: utf-8 -*-
"""
Excel 批量导入接口测试。验收场景来自 REQUIREMENTS.md 的清单。
技巧：测试用 openpyxl 在内存里现造 xlsx（BytesIO），不依赖磁盘上的固定文件。
铁律沿用 test_api.py：独立 score_test schema，绝不碰真数据。
"""

import base64
import io
import os

import pytest
from openpyxl import Workbook

import db
import server

CREDS = ("admin", "changeme2026")
AUTH_HEADER = {
    "Authorization": "Basic "
    + base64.b64encode(f"{CREDS[0]}:{CREDS[1]}".encode()).decode()
}


def make_xlsx(rows, header=("姓名", "分数", "班级")):
    """在内存里造一个 xlsx：默认导入模板表头，header 参数可换（如导出格式）。
    rows 是数据行列表，每行的格子数可以少于表头（缺的列=空）。"""
    wb = Workbook()
    ws = wb.active
    ws.append(list(header))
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
    schema = os.environ.get("CI_SCHEMA", "score_test")  # CI 每次运行独立 schema
    monkeypatch.setattr(db, "SEARCH_PATH", schema)
    db.reset_cache()
    setup = db.get_conn()
    setup.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
    setup.execute(f"CREATE SCHEMA {schema}")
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


# ---------- 班级列扩展（契约见 REQUIREMENTS.md：可选第三列） ----------

def test_import_with_class_column_new_students(client):
    # 三列模板：新学生直接分班
    buf = make_xlsx([("班级生", 77, "三班"), ("自由生", 66, "")])
    body = upload(client, buf).get_json()
    assert body["inserted"] == 2
    assert body["classesCreated"] == 1  # "三班"不存在 → 自动建班，只建一次
    rows = client.get("/api/students?per_page=100").get_json()["students"]
    by_name = {r["name"]: r for r in rows}
    assert by_name["班级生"]["className"] == "三班"
    assert by_name["自由生"]["className"] is None  # 空班级单元格 → 未分班


def test_import_existing_student_class_blank_keeps_original(client):
    # 老学生：Excel 班级单元格为空 → 保留原班级，只更新成绩
    cid = client.post("/api/classes", json={"name": "原班"}).get_json()["id"]
    # 先把种子甲分进原班（fixture 里他是未分班状态，得先建立"有班"的前提）
    conn = db.get_conn()
    conn.execute("UPDATE students SET class_id = %s WHERE name = '种子甲'", (cid,))
    conn.commit()
    buf = make_xlsx([("种子甲", 95, "")])
    body = upload(client, buf).get_json()
    assert body["updated"] == 1
    assert body["classesCreated"] == 0
    rows = client.get("/api/students?per_page=100").get_json()["students"]
    me = next(r for r in rows if r["name"] == "种子甲")
    assert me["className"] == "原班"


def test_import_existing_student_transfer_with_audit(client):
    # 老学生换班：class_id 覆盖 + 审计表留痕（action="转班"）
    cid_old = client.post("/api/classes", json={"name": "旧班"}).get_json()["id"]
    client.post("/api/students", json={"name": "转班生", "class_id": cid_old})
    buf = make_xlsx([("转班生", 88, "新班")])
    body = upload(client, buf).get_json()
    assert body["updated"] == 1
    assert body["classesCreated"] == 1  # "新班"自动创建
    rows = client.get("/api/students?per_page=100").get_json()["students"]
    me = next(r for r in rows if r["name"] == "转班生")
    assert me["className"] == "新班"
    hist = client.get("/api/history/转班生").get_json()
    assert any(h["action"] == "转班" and h["oldLabel"] == "旧班" and h["newLabel"] == "新班"
               for h in hist)


def test_import_same_class_multiple_rows_creates_once(client):
    # 同班多行：只自动建一次
    buf = make_xlsx([("学生一", 60, "大班"), ("学生二", 70, "大班"), ("学生三", 80, "大班")])
    body = upload(client, buf).get_json()
    assert body["inserted"] == 3
    assert body["classesCreated"] == 1
    classes = client.get("/api/classes").get_json()
    assert [c["name"] for c in classes if c["name"] == "大班"].count("大班") == 1


def test_import_two_column_old_template_still_works(client):
    # 兼容性回归：两列老模板（表头只有 姓名/分数），行为与从前一致
    buf = make_xlsx([("老模板生", 55)], header=("姓名", "分数"))
    body = upload(client, buf).get_json()
    assert body["inserted"] == 1
    assert body["classesCreated"] == 0
    rows = client.get("/api/students?per_page=100").get_json()["students"]
    me = next(r for r in rows if r["name"] == "老模板生")
    assert me["className"] is None


# ---------- 表头智能匹配：导出格式直接导回 ----------

def test_import_accepts_export_format(client):
    """导出文件的学生表（姓名/门数/平均分/状态/班级）直接导入：
    按表头名匹配列，平均分作为成绩录入，班级生效。"""
    buf = make_xlsx([
        ("导回生", 2, 88.5, "及格", "三班"),
        ("导回无班生", 1, 66, "及格", ""),
    ], header=("姓名", "门数", "平均分", "状态", "班级"))
    body = upload(client, buf).get_json()
    assert body["inserted"] == 2
    assert body["classesCreated"] == 1
    rows = client.get("/api/students?per_page=100").get_json()["students"]
    by_name = {r["name"]: r for r in rows}
    assert by_name["导回生"]["className"] == "三班"
    # 平均分 88.5 成了录入成绩
    assert by_name["导回生"]["avg"] == 88.5
    assert by_name["导回无班生"]["className"] is None


def test_import_unrecognized_header_falls_back_to_position(client):
    # 表头完全对不上 → 按老位置（0=姓名, 1=分数, 2=班级）兜底
    buf = make_xlsx([
        ("随便", "啥", "哪"),
        ("位置生", 73, ""),
    ])
    body = upload(client, buf).get_json()
    assert body["inserted"] == 1
    rows = client.get("/api/students?per_page=100").get_json()["students"]
    me = next(r for r in rows if r["name"] == "位置生")
    assert me["avg"] == 73
