# -*- coding: utf-8 -*-
"""班级报告全家桶测试。契约见 REQUIREMENTS.md《班级报告页》。
seed（手算稿）：
  一班：甲(综合90+数学80, 均分85, 第2) 乙(综合90, 均分90, 第1)
        丙(综合70, 均分70, 第3) —— 全班均分 (85+90+70)/3 = 81.7
  二班：丁(综合0, 均分0)  戊(未分班, 综合0)
  各科：综合 = 甲90 乙90 丙70 丁0 戊0 → 一班均分 (90+90+70)/3≈83.3，冠军甲乙并列90
        数学 = 甲80 → 一班数学均分 80，冠军甲
  分布（按人均分切档）：乙90→优秀 甲85→良好 丙70→中等（<80 → 中等70-79？70 分 = <80 → s70）
        一班分布：优秀1 良好1 中等1；其他档 0"""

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


def _seed(client):
    c1 = client.post("/api/classes", json={"name": "一班"}).get_json()["id"]
    math_id = client.post("/api/subjects", json={"name": "数学"}).get_json()["id"]
    for n in ("甲", "乙", "丙"):
        client.post("/api/students", json={"name": n})
        client.put(f"/api/students/{n}/class", json={"class_id": c1})
    client.put("/api/scores/甲", json={"score": 90})
    client.put("/api/scores/甲", json={"score": 80, "subject_id": math_id})
    client.put("/api/scores/乙", json={"score": 90})
    client.put("/api/scores/丙", json={"score": 70})
    return c1, math_id


def test_class_report_full(client):
    """全家桶：概要/各科均分+并列冠军/分布/名次表，逐字段断言。"""
    c1, math_id = _seed(client)
    res = client.get(f"/api/report/class/{c1}")
    assert res.status_code == 200
    data = res.get_json()
    assert data["class_name"] == "一班"
    assert data["student_count"] == 3
    assert data["overall_avg"] == 81.7            # (85+90+70)/3
    # 各科：综合均分 83.3 冠军甲乙并列 90；数学均分 80 冠军甲独占
    by_name = {s["name"]: s for s in data["subjects"]}
    assert by_name["综合"]["avg"] == 83.3
    assert sorted(by_name["综合"]["tops"]) == ["乙", "甲"] or sorted(by_name["综合"]["tops"]) == ["甲", "乙"]
    assert by_name["综合"]["top_score"] == 90
    assert by_name["数学"] == {"name": "数学", "count": 1, "avg": 80,
                              "top_score": 80, "tops": ["甲"]}
    # 分布：优秀1（乙90） 良好1（甲85） 中等1（丙70），其余 0
    dist = {d["key"]: d["count"] for d in data["distribution"]}
    assert dist == {"fail": 0, "s60": 0, "s70": 1, "s80": 1, "s90": 1, "none": 0}
    # 名次表：乙第1 甲第2 丙第3；rank 字段 = 名次
    ranks = {s["name"]: (s["avg"], s["rank"]) for s in data["students"]}
    assert ranks["乙"] == (90.0, 1)
    assert ranks["甲"] == (85.0, 2)
    assert ranks["丙"] == (70.0, 3)


def test_distribution_counts_students_not_rows(client):
    """回归（全球分布版）：多科学生分布只数一次——COUNT(*) 老坑，
    甲（综合90+数学80）曾把"良好"档数成 2，班级报告的测试当场揪出老函数同款问题。"""
    _seed(client)
    dist = client.get("/api/stats/distribution").get_json()["bands"]
    d = {b["key"]: b["count"] for b in dist}
    assert d == {"fail": 0, "s60": 0, "s70": 1, "s80": 1, "s90": 1, "none": 0}


def test_class_report_errors_and_isolation(client):
    """404：班不存在；班级隔离：二班/未分班学生的数据不掺进一班报告。"""
    c1, _math = _seed(client)
    # 404
    assert client.get("/api/report/class/999").status_code == 404
    # 班级隔离：建一个未分班的丁——一班报告里不该出现他
    client.post("/api/students", json={"name": "丁"})
    data = client.get(f"/api/report/class/{c1}").get_json()
    names = {s["name"] for s in data["students"]}
    assert "丁" not in names
    assert data["student_count"] == 3
