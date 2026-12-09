# -*- coding: utf-8 -*-
"""分数段分布接口测试：SQL CASE 分档边界值 + 软删排除 + 播种数据参与计算。
fixture 与 test_api.py 完全同模式（score_test 独立 schema + 播种 + 自动认证）。"""

import os

import pytest

import db
import server


@pytest.fixture()
def client(monkeypatch):
    schema = os.environ.get("CI_SCHEMA", "score_test")  # CI 每次运行独立 schema
    monkeypatch.setattr(db, "SEARCH_PATH", schema)
    db.reset_cache()
    setup = db.get_conn()
    setup.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
    setup.execute(f"CREATE SCHEMA {schema}")
    setup.commit()
    db.ensure_schema()

    # 播种：种子甲 平均 80（s80 档），种子乙 无成绩（none 档）——断言必须算上它们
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
            headers.setdefault("Authorization", server_auth_header())
            return orig_open(*args, headers=headers, **kwargs)

        c.open = open_with_auth
        yield c


def server_auth_header():
    import base64
    return "Basic " + base64.b64encode(b"admin:changeme2026").decode()


def _add(client, name, score):
    client.post("/api/students", json={"name": name})
    if score is not None:
        client.post("/api/scores", json={"name": name, "score": score})


def test_distribution_bands_and_boundaries(client):
    # 边界：59.9 不及格、60 及格（含下界）、69.9 中等、70 良好……90 优秀
    for name, score in [("甲", 59.9), ("乙", 60), ("丙", 69.9), ("丁", 70),
                        ("戊", 79.9), ("己", 80), ("庚", 89.9), ("辛", 90)]:
        _add(client, name, score)
    _add(client, "空学生", None)

    body = client.get("/api/stats/distribution").get_json()
    bands = {b["key"]: b["count"] for b in body["bands"]}
    assert bands["fail"] == 1   # 甲 59.9
    assert bands["s60"] == 2    # 乙 60 + 丙 69.9（60-69 段含下界不含上界）
    assert bands["s70"] == 2    # 丁 70 + 戊 79.9（70-79 段）
    assert bands["s80"] == 3    # 己 80 + 庚 89.9 + 播种种子甲 80（80-89 段）
    assert bands["s90"] == 1    # 辛 90（90-100 段）
    assert bands["none"] == 2   # 空学生 + 播种种子乙


def test_distribution_excludes_deleted(client):
    _add(client, "临时", 75)
    client.delete("/api/students/临时")

    body = client.get("/api/stats/distribution").get_json()
    # 播种贡献：s80=1 + none=1；"临时"已软删不计
    bands = {b["key"]: b["count"] for b in body["bands"]}
    assert bands["s80"] == 1
    assert bands["none"] == 1
    assert sum(b["count"] for b in body["bands"]) == 2


def test_distribution_requires_auth(client):
    r = client.get("/api/stats/distribution", headers={"Authorization": ""})
    assert r.status_code == 401
