# -*- coding: utf-8 -*-
"""科目权重加权平均测试。契约见 REQUIREMENTS.md《科目权重加权平均分》。
核心回归证据：权重全 1 时既有测试零改动全绿（加权=算术）；本文件验证权重真正生效后的口径。"""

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


def make_class(client, name):
    return client.post("/api/classes", json={"name": name}).get_json()["id"]


def make_student(client, name, class_id=None):
    body = {"name": name}
    if class_id is not None:
        body["class_id"] = class_id
    return client.post("/api/students", json=body)


def make_subject(client, name):
    return client.post("/api/subjects", json={"name": name}).get_json()["id"]


def put_score(client, name, score, subject_id=None):
    body = {"score": score}
    if subject_id is not None:
        body["subject_id"] = subject_id
    return client.put(f"/api/scores/{name}", json=body)


def set_weight(client, subject_id, weight):
    return client.put(f"/api/subjects/{subject_id}/weight", json={"weight": weight})


def subject_id_of(client, name):
    subs = client.get("/api/subjects").get_json()
    return next(s["id"] for s in subs if s["name"] == name)


def seed(client):
    """一班：甲(综合60+数学90，算术均75) 乙(综合84，未考数学)。返回数学 id。"""
    c1 = make_class(client, "一班")
    math_id = make_subject(client, "数学")
    make_student(client, "甲", c1)
    make_student(client, "乙", c1)
    put_score(client, "甲", 60)             # 综合固定 id=1
    put_score(client, "甲", 90, math_id)
    put_score(client, "乙", 84)
    return c1, math_id


def test_subjects_have_weight_default_one(client):
    """迁移：科目清单带 weight 字段，老科目/新建科目默认 1。"""
    seed(client)
    subs = client.get("/api/subjects").get_json()
    assert all(s["weight"] == 1 for s in subs)


def test_weight_full_one_equals_arithmetic(client):
    """权重全 1：加权 = 算术（甲 (60+90)/2 = 75）。"""
    _c1, _m = seed(client)
    rows = client.get("/api/students?per_page=10").get_json()["students"]
    by_name = {r["name"]: r for r in rows}
    assert by_name["甲"]["avg"] == 75
    assert by_name["乙"]["avg"] == 84


def test_weighted_average_applies(client):
    """数学权重 2：甲 = (60 + 90×2) / (1+2) = 80；乙未考数学 → 分母只有综合的 1，仍是 84。"""
    _c1, math_id = seed(client)
    assert set_weight(client, math_id, 2).status_code == 200
    rows = client.get("/api/students?per_page=10").get_json()["students"]
    by_name = {r["name"]: r for r in rows}
    assert round(by_name["甲"]["avg"], 6) == 80
    assert by_name["乙"]["avg"] == 84        # 未考科目权重不进分母（不是 84×? 也不是 28）


def test_weight_flips_rank(client):
    """排名随权重翻转：算术口径乙(84) > 甲(75)；数学权重 5 后甲 (60+450)/6=85 反超登顶。"""
    _c1, math_id = seed(client)
    rank_names = lambda: [r["name"] for r in
                          client.get("/api/rank").get_json()]
    assert rank_names() == ["乙", "甲"]
    assert set_weight(client, math_id, 5).status_code == 200
    assert rank_names() == ["甲", "乙"]      # 口径变了，名次跟着翻


def test_single_subject_views_immune(client):
    """单科视图免疫：数学权重改不改，数学自身的平均分（科目统计/热力图）一个数不变。"""
    _c1, math_id = seed(client)
    stats_before = next(s["avg"] for s in client.get("/api/stats/subjects").get_json()
                        if s["name"] == "数学")
    heat_before = client.get("/api/stats/heatmap").get_json()
    assert set_weight(client, math_id, 5).status_code == 200
    stats_after = next(s["avg"] for s in client.get("/api/stats/subjects").get_json()
                       if s["name"] == "数学")
    heat_after = client.get("/api/stats/heatmap").get_json()
    assert stats_before == stats_after == 90
    assert heat_before == heat_after         # 热力图逐格相等


def test_set_weight_validation(client):
    """PUT 权重边界：正常 200 / 超范围 400 / 非数字 400 / 科目不存在 404。"""
    _c1, math_id = seed(client)
    assert set_weight(client, math_id, 1.5).status_code == 200
    assert set_weight(client, math_id, 0.05).status_code == 400    # < 0.1
    assert set_weight(client, math_id, 11).status_code == 400      # > 10
    assert set_weight(client, math_id, "abc").status_code == 400
    assert set_weight(client, 999, 2).status_code == 404
    # 非法请求不落库：权重仍是 1.5
    subs = client.get("/api/subjects").get_json()
    assert next(s["weight"] for s in subs if s["id"] == math_id) == 1.5


def test_distribution_and_class_stats_weighted(client):
    """分布与大屏班级统计同源切换。
    注意班级统计的既有口径：整班成绩行直接平均（不是先算每人再平均）——
    权重全 1 时 = (60+90+84)/3 = 78；数学权重 5 后 = (60+90×5+84)/(1+5+1) = 594/7。"""
    c1, math_id = seed(client)
    # 真·改前快照：分布与班级统计都要在 set_weight 之前取（变量名曾名不副实被测试自己抓出来）
    cls_before = {c["name"]: c["avg"] for c in client.get("/api/stats/classes").get_json()}
    dist_before = {b["key"]: b["count"] for b in client.get("/api/stats/distribution").get_json()["bands"]}
    assert round(cls_before["一班"], 6) == 78.0
    assert dist_before["s70"] == 1 and dist_before["s80"] == 1   # 甲75中等 / 乙84良好
    assert set_weight(client, math_id, 5).status_code == 200
    cls_after = {c["name"]: c["avg"] for c in client.get("/api/stats/classes").get_json()}
    # PG 的 REAL 是 4 字节单精度（594/7 → 84.85714），SQLite 是双精度（84.857143）——
    # 断言用容差比较，不写死小数位（跨方言精度差异 ≠ 口径差异）
    assert cls_after["一班"] == pytest.approx(594 / 7, abs=1e-3)
    # 加权后：甲 (60+90×5)/6=85 → 升入 s80；乙 84 仍在 s80
    dist_after = {b["key"]: b["count"] for b in client.get("/api/stats/distribution").get_json()["bands"]}
    assert dist_after["s70"] == 0 and dist_after["s80"] == 2
