# -*- coding: utf-8 -*-
"""导出升级·统计四表测试。验收场景来自 REQUIREMENTS.md《导出升级——统计四表》。
覆盖：7 张工作表齐全 / 班级统计口径 / 排名并列跳号 / 热力图矩阵空格留空。"""

import base64
import io

import pytest
from openpyxl import load_workbook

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


def make_student(client, name):
    return client.post("/api/students", json={"name": name})


def make_class(client, name):
    return client.post("/api/classes", json={"name": name}).get_json()["id"]


def make_subject(client, name):
    return client.post("/api/subjects", json={"name": name}).get_json()["id"]


def put_score(client, name, score, subject_id=None):
    body = {"score": score}
    if subject_id is not None:
        body["subject_id"] = subject_id
    return client.put(f"/api/scores/{name}", json=body)


def transfer_to(client, name, class_id):
    return client.put(f"/api/students/{name}/class", json={"class_id": class_id})


def export_wb(client):
    return _export_wb(client, "")


def _export_wb(client, query):
    res = client.get(f"/api/export{query}")
    assert res.status_code == 200
    return load_workbook(io.BytesIO(res.data))


def seed(client):
    """一班：甲(综合90+数学80=均85) 乙(综合90)；二班：丙(综合70)；丁无分未分班。"""
    c1 = make_class(client, "一班")
    c2 = make_class(client, "二班")
    math_id = make_subject(client, "数学")
    make_student(client, "甲"); transfer_to(client, "甲", c1)
    make_student(client, "乙"); transfer_to(client, "乙", c1)
    make_student(client, "丙"); transfer_to(client, "丙", c2)
    make_student(client, "丁")
    put_score(client, "甲", 90)
    put_score(client, "甲", 80, math_id)
    put_score(client, "乙", 90)
    put_score(client, "丙", 70)
    return math_id, c1, c2


def test_export_has_nine_sheets(client):
    seed(client)
    wb = export_wb(client)
    assert wb.sheetnames == ["学生成绩", "变更历史", "成绩明细", "班级统计", "科目统计", "排名",
                             "热力图", "全科目一览", "班内排名总览"]


def test_class_stats_sheet(client):
    """班级统计：平均分按成绩条数均——一班 (90+80+90)/3≈86.7；丁（未分班）不上表。"""
    seed(client)
    ws = export_wb(client)["班级统计"]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    by_name = {r[0]: (r[1], r[2]) for r in rows}
    assert by_name["一班"][0] == 2
    assert round(by_name["一班"][1], 1) == 86.7
    assert by_name["二班"] == (1, 70)
    assert "丁" not in by_name


def test_rank_sheet_tie_skips(client):
    """排名表：乙90、甲85、丙70 → 名次 1/2/3；并列场景由 rank 接口测试覆盖，
    这里验证跳号公式在导出里同样生效（再造一次 90/90/70）。"""
    seed(client)
    # 把丙提到 90：乙90、丙90 并列第 1，甲85 是第 3（跳号，不是第 2）
    zonghe_id = 1
    put_score(client, "丙", 90, zonghe_id)
    ws = export_wb(client)["排名"]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    ranks = {r[1]: r[0] for r in rows}
    assert ranks["乙"] == 1
    assert ranks["丙"] == 1
    assert ranks["甲"] == 3
    # 平均分列：甲 = (90+80)/2
    avgs = {r[1]: r[2] for r in rows}
    assert avgs["甲"] == 85
    # 初始 0 分契约：丁（API 建的学生）有综合 0 分 → 真实成绩行，上榜垫底第 4
    assert ranks["丁"] == 4
    assert avgs["丁"] == 0


def test_heatmap_sheet_matrix_with_blank(client):
    """热力图表：矩阵形态（行=班级，列=科目）；一班没考美术 → 该格留空不补 0。"""
    seed(client)
    make_subject(client, "美术")
    art_id = 3   # TRUNCATE RESTART 后：综合1 数学2 美术3
    put_score(client, "丙", 60, art_id)   # 二班考美术；一班美术没人考
    ws = export_wb(client)["热力图"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    assert header[0] == "班级"
    assert set(header[1:]) == {"数学", "综合", "美术"} or set(header[1:]) >= {"数学", "综合", "美术"}
    grid = {r[0]: dict(zip(header[1:], r[1:])) for r in rows[1:]}
    # 一班数学只有甲的 80（乙的 90 挂在综合科下，不掺进数学）
    assert grid["一班"]["数学"] == 80
    assert grid["二班"]["美术"] == 60
    assert grid["二班"]["数学"] in (None, "")   # 二班没人考数学 → 留空
    # 一班美术没人考 → 留空（None 或 ""），绝不补 0
    yiban_art = grid["一班"]["美术"]
    assert yiban_art in (None, "")
    assert yiban_art != 0


def test_all_subject_matrix_sheet(client):
    """全科目一览：行=全部学生（含无成绩的丁），列=全部科目，没考写 0。"""
    seed(client)
    wb = export_wb(client)
    assert wb.sheetnames[-2] == "全科目一览"    # 第 8 张（末位现在属于"班内排名总览"）
    assert len(wb.sheetnames) == 9              # 第 9 张 = 班内排名总览

    ws = wb["全科目一览"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    assert header[0] == "姓名"
    assert set(header[1:]) == {"综合", "数学"}
    grid = {r[0]: dict(zip(header[1:], r[1:])) for r in rows[1:]}
    assert set(grid) == {"甲", "乙", "丙", "丁"}        # 无成绩的丁也在（录入视图要全覆盖）
    assert grid["甲"]["综合"] == 90
    assert grid["甲"]["数学"] == 80
    assert grid["乙"]["数学"] == 0                      # 乙没考数学 → 0（用户决策：0 就是 0）
    assert grid["丁"]["综合"] == 0                      # 丁有建学生自动挂的综合 0
    assert grid["丁"]["数学"] == 0                      # 丁没考数学 → 0


def test_export_rank_columns(client):
    """两张表加班内排名列：明细单科口径与卡片 class_rank 一致；学生成绩综合口径。"""
    seed(client)   # 一班：甲(均85) 乙(综合90)；二班：丙(综合70)；丁无成绩未分班
    # 班内口径：一班 乙90 第1、甲85 第2；二班只有丙一人 → 他在自己班就是第1；
    # 丙没被甲乙挤到后面，恰好证明 PARTITION BY class_id 真的把班级隔开了。
    # 丁：建学生自动挂综合 0 分 → 平均分 0 不是 NULL，照样有名次；
    # 未分班（class_id NULL）自成一个分区，组里只有他 → 第 1
    ws1 = export_wb(client)["学生成绩"]
    rows1 = {r[0]: r for r in list(ws1.iter_rows(values_only=True))[1:]}
    assert rows1["乙"][5] == 1
    assert rows1["甲"][5] == 2
    assert rows1["丙"][5] == 1                          # 二班独一人 → 班内第1
    assert rows1["丁"][5] == 1                          # 未分班组独一人 + 综合0分

    ws3 = export_wb(client)["成绩明细"]
    rows3 = list(ws3.iter_rows(values_only=True))
    assert rows3[0] == ("姓名", "科目", "分数", "班内排名")
    detail_map = {(r[0], r[1]): (r[2], r[3]) for r in rows3[1:]}
    # 单科口径（按科目+班级分区）：综合一班 甲90 乙90 并列第1；
    # 丙在二班独占第1；甲数学 80 一班数学独占第 1
    assert detail_map[("甲", "综合")] == (90, 1)
    assert detail_map[("乙", "综合")] == (90, 1)
    assert detail_map[("丙", "综合")] == (70, 1)
    assert detail_map[("甲", "数学")] == (80, 1)
    assert detail_map[("丁", "综合")] == (0, 1)         # 自动挂的0分也进明细，未分班组第1


def test_rank_column_import_back_compat(client):
    """导回兼容：带排名列的成绩明细重新导入，成绩照常入库。"""
    seed(client)
    wb = export_wb(client)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    res = client.post("/api/import", data={"file": (io.BytesIO(buf.getvalue()), "back.xlsx")},
                      content_type="multipart/form-data")
    assert res.status_code == 200
    data = res.get_json()
    assert data["total"] > 0
    assert len(data["failed"]) == 0                    # 排名列被按表头忽略，不报错


def test_rank_overview_sheet(client):
    """第 9 表「班内排名总览」：班级区块式——每班一块（班名标题+表头+名次矩阵），
    未分班归"未分班"区块；单科口径与明细一致；未考留空；块内按综合名次升序。"""
    seed(client)   # 一班：甲(综合90+数学80) 乙(综合90)；二班：丙(综合70)；丁未分班(综合0)
    rows = list(export_wb(client)["班内排名总览"].iter_rows(values_only=True))
    # openpyxl 读回时把短行补齐到整表最大列数 → 单格标题行带尾随 None
    # 一班区块：按综合科单科名次排序（与综合列一致）——甲乙综合并列第1，
    # 并列按姓名码点序（"乙"U+4E59 < "甲"U+7532，不是拼音序！）→ 乙在前；
    # 数学只有甲考 → 甲独占第1，乙没考 → 留空
    assert rows[0] == ("一班", None, None)
    assert rows[1] == ("姓名", "综合", "数学")
    assert rows[2] == ("乙", 1, None)
    assert rows[3] == ("甲", 1, 1)
    # 二班区块：丙综合第1；数学没考 → 留空
    assert rows[4] == ("二班", None, None)
    assert rows[5] == ("姓名", "综合", "数学")
    assert rows[6] == ("丙", 1, None)
    # 未分班区块排最后：丁综合0分在未分班组内第1
    assert rows[7] == ("未分班", None, None)
    assert rows[8] == ("姓名", "综合", "数学")
    assert rows[9] == ("丁", 1, None)


def test_class_filter_export(client):
    """按班筛选导出：5 张明细表只含该班学生，4 张统计表保持全校口径；文件名带班名。"""
    _math, c1, _c2 = seed(client)   # 一班：甲乙；二班：丙；未分班：丁
    wb = _export_wb(client, f"?class_id={c1}")
    names_in = lambda ws: {r[0] for r in list(ws.iter_rows(values_only=True))[1:]}
    # 明细跟筛：学生成绩/全科目一览/成绩明细只含一班（甲、乙）
    assert names_in(wb["学生成绩"]) == {"甲", "乙"}
    assert names_in(wb["全科目一览"]) == {"甲", "乙"}
    assert {r[0] for r in list(wb["成绩明细"].iter_rows(values_only=True))[1:]} <= {"甲", "乙"}
    assert ("甲", "数学") in {(r[0], r[1]) for r in list(wb["成绩明细"].iter_rows(values_only=True))[1:]}
    # 变更历史只留一班学生的记录（seed 里丙丁的录入/分班动作不出现）
    assert {r[0] for r in list(wb["变更历史"].iter_rows(values_only=True))[1:]} <= {"甲", "乙"}
    # 排名总览只有一班区块（无二班/未分班块）
    overview_titles = [r[0] for r in wb["班内排名总览"].iter_rows(values_only=True)
                       if r[1] is None]
    assert overview_titles == ["一班"]
    # 统计保持全局：班级统计仍有二班，热力图仍含两个班，排名表仍全校
    assert "二班" in names_in(wb["班级统计"])
    assert {r[0] for r in list(wb["热力图"].iter_rows(values_only=True))[1:]} == {"一班", "二班"}
    assert {"丙", "丁"} <= {r[1] for r in list(wb["排名"].iter_rows(values_only=True))[1:]}  # 排名表首列是名次，姓名在第 2 列


def test_class_filter_edge_cases(client):
    """class_id=0 只导未分班；文件名带班名；不存在的班 404。"""
    seed(client)
    wb = _export_wb(client, "?class_id=0")
    assert {r[0] for r in list(wb["学生成绩"].iter_rows(values_only=True))[1:]} == {"丁"}
    assert [r[0] for r in wb["班内排名总览"].iter_rows(values_only=True) if r[1] is None] == ["未分班"]

    res = client.get("/api/export?class_id=999")
    assert res.status_code == 404

    res = client.get("/api/export?class_id=1")
    from urllib.parse import unquote
    assert "一班" in unquote(res.headers["Content-Disposition"])   # 文件名带班名


# ---- 按科目筛选导出（契约见 REQUIREMENTS.md《导出按科目筛选》） ----

def test_subject_filter_export(client):
    """按科目筛选：明细五表跟筛（该科口径），统计四表保持全局。
    seed 里数学只有甲考（80 分，一班独一人 → 单科班内第 1）。"""
    math_id, _c1, _c2 = seed(client)
    wb = _export_wb(client, f"?subject_id={math_id}")

    # 成绩明细：只有甲·数学一行
    detail = list(wb["成绩明细"].iter_rows(values_only=True))
    assert detail[0] == ("姓名", "科目", "分数", "班内排名")
    assert [tuple(r) for r in detail[1:]] == [("甲", "数学", 80, 1)]

    # 学生成绩表：人员名单口径（没考的也在名单），门数/平均分切该科，排名列切该科口径
    rows1 = {r[0]: r for r in list(wb["学生成绩"].iter_rows(values_only=True))[1:]}
    assert set(rows1) == {"甲", "乙", "丙", "丁"}       # 名单不缩水
    assert rows1["甲"][2] == 1                          # 门数 = 1（只算数学）
    assert rows1["甲"][3] == 80                         # 平均分 = 数学分
    assert rows1["甲"][5] == 1                          # 班内排名 = 数学第 1（单科口径）
    assert rows1["乙"][5] in ("", None)                 # 乙没考数学 → 无名次
    assert rows1["丁"][5] in ("", None)                 # 丁的综合 0 分不算数学

    # 全科目一览：缩为"名单 × 该科一列"，没考写 0（0 就是 0 的老决策）
    rows8 = list(wb["全科目一览"].iter_rows(values_only=True))
    assert rows8[0] == ("姓名", "数学")
    grid8 = {r[0]: r[1] for r in rows8[1:]}
    assert grid8 == {"甲": 80, "乙": 0, "丙": 0, "丁": 0}

    # 排名总览：区块仍在（名单没变），每块只剩该科一列，块内按该科名次排（所见即所排）
    rows9 = list(wb["班内排名总览"].iter_rows(values_only=True))
    assert rows9[0] == ("一班", None)
    assert rows9[1] == ("姓名", "数学")
    assert rows9[2] == ("甲", 1)                        # 甲数学第 1 → 块首
    assert rows9[3] == ("乙", None)                     # 乙没名次排后面
    assert rows9[4] == ("二班", None)
    assert rows9[5] == ("姓名", "数学")
    assert rows9[6] == ("丙", None)                     # 丙没考数学 → 留空
    assert rows9[7] == ("未分班", None)
    assert rows9[8] == ("姓名", "数学")
    assert rows9[9] == ("丁", None)

    # 统计四表保持全局：科目统计仍有综合+数学，排名表仍是全科综合口径
    sub_rows = {r[0] for r in list(wb["科目统计"].iter_rows(values_only=True))[1:]}
    assert sub_rows == {"综合", "数学"}
    rank_names = {r[1] for r in list(wb["排名"].iter_rows(values_only=True))[1:]}
    assert {"甲", "乙", "丙", "丁"} <= rank_names       # 排名表首列是名次，姓名在第 2 列


def test_subject_filter_combined_with_class(client):
    """班 + 科叠加：只出该班该科；文件名带班名与科目名。"""
    math_id, c1, _c2 = seed(client)
    wb = _export_wb(client, f"?class_id={c1}&subject_id={math_id}")
    detail = [tuple(r) for r in list(wb["成绩明细"].iter_rows(values_only=True))[1:]]
    assert detail == [("甲", "数学", 80, 1)]
    assert {r[0] for r in list(wb["学生成绩"].iter_rows(values_only=True))[1:]} == {"甲", "乙"}
    # 区块标题检测不能再用 r[1] is None（单科布局缩到 2 列，没考的学生行
    # 第二格也是 None，会跟标题行混淆）——直接按班名集合匹配首列
    overview_titles = [r[0] for r in wb["班内排名总览"].iter_rows(values_only=True)
                       if r[0] in ("一班", "二班", "未分班")]
    assert overview_titles == ["一班"]                  # 只剩一班区块

    from urllib.parse import unquote
    res = client.get(f"/api/export?class_id={c1}&subject_id={math_id}")
    cd = unquote(res.headers["Content-Disposition"])
    assert "一班" in cd and "数学" in cd                # 文件名带双重范围


def test_subject_filter_edge_cases(client):
    """不存在的科目 404（对齐班筛的诚实报错）；缺省不带参数的老行为由既有测试锁死。"""
    seed(client)
    assert client.get("/api/export?subject_id=999").status_code == 404
