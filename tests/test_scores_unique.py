# -*- coding: utf-8 -*-
"""（学生, 科目）唯一约束 + UPSERT 幂等测试。
背景：2026-12-23 真实事故——并发重复请求挤过"先查后插"竞态，孙七·英语攒出
7 行重复，班内名次被撑到"第 11 名（全班才 6 人）"。契约见 REQUIREMENTS.md。"""

import base64

import pytest

import db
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


def _ids(conn, name):
    sid = conn.execute("SELECT id FROM students WHERE name = %s", (name,)).fetchone()[0]
    sub = conn.execute("SELECT id FROM subjects WHERE name = '综合'").fetchone()[0]
    return sid, sub


def test_migration_dedupes_and_blocks(client):
    """迁移幂等：拆掉索引 → 造重复行 → 重跑迁移 → 只剩最新一行 + 索引拦新重复。"""
    conn = db.get_conn()
    # 建学生（自动挂综合 0 分，也一并参与去重——保留最新行的规则对它一视同仁）
    assert client.post("/api/students", json={"name": "种子甲"}).status_code == 201
    sid, sub = _ids(conn, "种子甲")
    # 拆栏杆，模拟"约束上线前的旧库"：同（学生,科目）塞两行
    conn.execute("DROP INDEX IF EXISTS ux_scores_student_subject")
    conn.execute("INSERT INTO scores (student_id, score, subject_id) VALUES (%s, 50, %s)", (sid, sub))
    conn.execute("INSERT INTO scores (student_id, score, subject_id) VALUES (%s, 80, %s)", (sid, sub))
    conn.commit()

    db.dedupe_and_constrain_scores(conn)
    conn.commit()

    # 只剩一行，且保留的是最新（id 最大 → 80 分）
    rows = conn.execute(
        "SELECT score FROM scores WHERE student_id = %s AND subject_id = %s", (sid, sub)
    ).fetchall()
    assert len(rows) == 1 and rows[0][0] == 80
    # 栏杆真的会拦：再插重复 → IntegrityError
    with pytest.raises(Exception):
        conn.execute(
            "INSERT INTO scores (student_id, score, subject_id) VALUES (%s, 60, %s)", (sid, sub)
        )
    conn.rollback()


def test_write_paths_leave_single_row(client):
    """三条写路径（POST 录入 / PUT 更新 / 导入）各自反复写，同科永远只有一行。"""
    client.post("/api/students", json={"name": "测试生"})
    # POST 同科连发两次（模拟连点）→ 一行，后写覆盖
    assert client.post("/api/scores", json={"name": "测试生", "score": 80}).status_code == 201
    assert client.post("/api/scores", json={"name": "测试生", "score": 90}).status_code == 201
    # PUT 再改两次 → 还是一行
    assert client.put("/api/scores/测试生", json={"score": 70}).status_code == 200
    assert client.put("/api/scores/测试生", json={"score": 85}).status_code == 200

    conn = db.get_conn()
    sid, sub = _ids(conn, "测试生")
    rows = conn.execute(
        "SELECT score FROM scores WHERE student_id = %s AND subject_id = %s", (sid, sub)
    ).fetchall()
    assert len(rows) == 1 and rows[0][0] == 85

    # 导入同科两次 → 仍是一行
    import io
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(["姓名", "科目", "分数"])
    ws.append(["测试生", "综合", 66])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    res = client.post("/api/import", data={"file": (buf, "r.xlsx")},
                      content_type="multipart/form-data")
    assert res.status_code == 200 and res.get_json()["failed"] == []
    rows = conn.execute(
        "SELECT score FROM scores WHERE student_id = %s AND subject_id = %s", (sid, sub)
    ).fetchall()
    assert len(rows) == 1 and rows[0][0] == 66
    conn.commit()
