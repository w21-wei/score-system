# -*- coding: utf-8 -*-
"""进出蓝图：Excel 导出 + xlsx 批量导入（含列定位/建班/建科小助手）。"""
import io
import re
from datetime import datetime

import psycopg2
from flask import Blueprint, jsonify, request, send_file
from openpyxl import Workbook, load_workbook

import db
from helpers import get_operator, query_students

bp = Blueprint("transfer", __name__)

# Excel 批量导入的文件大小上限（2MB）。做成常量：测试用 monkeypatch 改小来验证超限分支
MAX_IMPORT_SIZE = 2 * 1024 * 1024


@bp.route("/api/export")
def api_export():
    """导出 Excel：内存生成 .xlsx（两个工作表），以附件形式发给浏览器下载。
    xlsx 本质是 zip 包 —— 合法文件的前两个字节是 PK。"""
    # 可选按班筛选（契约见 REQUIREMENTS.md《导出按班筛选》）：缺省=全量，
    # 0=未分班，N=指定班。query_students 原生支持同一套约定，直接复用。
    cls_filter = request.args.get("class_id", type=int)
    cls_name = None
    if cls_filter is not None:
        if cls_filter == 0:
            cls_name = "未分班"
        else:
            cls_row = db.get_conn().execute(
                "SELECT name FROM classes WHERE id = %s", (cls_filter,)
            ).fetchone()
            if cls_row is None:                # 不存在的班：404 诚实报错，不静默导空表
                return jsonify({"error": f"班级 {cls_filter} 不存在"}), 404
            cls_name = cls_row[0]
    # 可选按科目筛选（契约见 REQUIREMENTS.md《导出按科目筛选》）：缺省=全量。
    # 与班筛正交可叠加（同传 = 该班该科）。不存在的科目 404——
    # 对齐班筛的"诚实报错，不静默导空表"
    sub_filter = request.args.get("subject_id", type=int)
    sub_name = None
    if sub_filter is not None:
        sub_row = db.get_conn().execute(
            "SELECT name FROM subjects WHERE id = %s", (sub_filter,)
        ).fetchone()
        if sub_row is None:
            return jsonify({"error": f"科目 {sub_filter} 不存在"}), 404
        sub_name = sub_row[0]
    students, _total = query_students(
        per_page=10 ** 9, class_id=cls_filter, subject_id=sub_filter
    )

    conn = db.get_conn()
    student_names = {s["name"] for s in students}
    hist = conn.execute("""
        SELECT student_name, action, old_value, new_value, changed_at
        FROM score_history ORDER BY id DESC
    """).fetchall()
    if cls_filter is not None:                     # 筛班时变更历史只留该班学生的
        hist = [h for h in hist if h[0] in student_names]

    # 成绩明细查询提前到这里：ws1 的单科排名列、ws3 明细、ws8/ws9 都要用它的结果
    detail_sql = """
        SELECT s.name, sub.name, sc.score, r.rk
        FROM scores sc
        JOIN students s ON s.id = sc.student_id
        LEFT JOIN subjects sub ON sub.id = sc.subject_id
        LEFT JOIN (
            SELECT sc2.student_id, sc2.subject_id,
                   RANK() OVER (PARTITION BY sc2.subject_id, s2.class_id
                                ORDER BY sc2.score DESC) AS rk
            FROM scores sc2
            JOIN students s2 ON s2.id = sc2.student_id AND s2.is_deleted = 0
        ) r ON r.student_id = sc.student_id AND r.subject_id = sc.subject_id
        ORDER BY s.name, sub.id
    """
    # 班/科两个筛选条件拼成一条 WHERE（正交叠加）；锚点 replace 只做一次，
    # 避免两个筛选各自 replace 时第二个找不到锚点或拼出双 WHERE
    where_bits = []
    detail_params = []
    if cls_filter is not None:
        where_bits.append("s.class_id IS NULL" if cls_filter == 0 else "s.class_id = %s")
        if cls_filter != 0:
            detail_params.append(cls_filter)
    if sub_filter is not None:
        where_bits.append("sc.subject_id = %s")
        detail_params.append(sub_filter)
    if where_bits:
        detail_sql = detail_sql.replace(
            "ORDER BY s.name, sub.id",
            "WHERE " + " AND ".join(where_bits) + " ORDER BY s.name, sub.id",
        )
    detail = conn.execute(detail_sql, detail_params).fetchall()
    # (学生, 科目) → 班内名次；科目名空值兜底与 ws3 显示口径一致
    rank_map = {(d_name, d_subject or "综合"): d_rank
                for d_name, d_subject, _s, d_rank in detail}

    wb = Workbook()
    ws1 = wb.active
    ws1.title = "学生成绩"
    ws1.append(["姓名", "班级", "门数", "平均分", "状态", "班内排名"])
    # 综合口径班内排名：全科平均分在本班的 RANK 名次（与卡片名次一览同源思路；
    # NULLS LAST 老坑：DESC 默认 NULLS FIRST，无成绩学生会霸占第 1——
    # 先 NULLS LAST 再 WHERE avg IS NOT NULL，无成绩学生不在名次表 → 留空）
    # 加权平均（与 helpers.W_AVG 同口径）：综合排名/均分列跟列表同权
    w_avg = "SUM(sc.score * w.weight) / NULLIF(SUM(w.weight), 0)"
    overall_rank = conn.execute(f"""
        SELECT name, rk FROM (
            SELECT s.name AS name,
                   {w_avg} AS avg_score,
                   RANK() OVER (PARTITION BY s.class_id ORDER BY {w_avg} DESC NULLS LAST) AS rk
            FROM students s
            LEFT JOIN scores sc ON sc.student_id = s.id
            LEFT JOIN subjects w ON w.id = sc.subject_id
            WHERE s.is_deleted = 0
            GROUP BY s.id, s.name, s.class_id
        ) t
        WHERE avg_score IS NOT NULL
    """).fetchall()
    rank_by_name = {n: rk for n, rk in overall_rank}
    for s in students:
        # 列序与网页列表一致；未分班班级列留空（空 = 导入时"未指定"，不会误建班）
        if sub_filter is not None:
            # 科目筛选：排名列切到该科口径（与明细 rk 同源）——所见即所排（#49 教训）
            rank_cell = rank_map.get((s["name"], sub_name), "") if s["avg"] is not None else ""
        else:
            rank_cell = rank_by_name.get(s["name"], "") if s["avg"] is not None else ""
        ws1.append([s["name"], s["className"] or "", s["count"], s["avg"], s["statusText"],
                    rank_cell])

    ws2 = wb.create_sheet("变更历史")
    ws2.append(["姓名", "动作", "旧值", "新值", "时间"])
    for name, action, old, new, changed_at in hist:
        ws2.append([name, action, old, new, changed_at])

    # 第三个工作表：成绩明细（一行一条成绩记录）。它本身就是可导回的模板——
    # 用"批量导入"导回时按（学生，科目）覆盖，改完分数直接导回即可
    ws3 = wb.create_sheet("成绩明细")
    ws3.append(["姓名", "科目", "分数", "班内排名"])
    for d_name, d_subject, d_score, d_rank in detail:
        ws3.append([d_name, d_subject or "综合", d_score, d_rank])

    # ---- 统计四表：让 Excel 成为离线版"图表分析 + 排名"报告 ----
    # 口径与对应接口严格一致（班级/科目统计、rank、heatmap 的 SQL 原样照搬），
    # 同一份指标在网页和 Excel 里必须是同一个数。

    ws4 = wb.create_sheet("班级统计")
    ws4.append(["班级", "人数", "平均分"])
    cls_rows = conn.execute(f"""
        SELECT c.name, COUNT(DISTINCT s.id), {w_avg}
        FROM classes c
        LEFT JOIN students s ON s.class_id = c.id AND s.is_deleted = 0
        LEFT JOIN scores sc ON sc.student_id = s.id
        LEFT JOIN subjects w ON w.id = sc.subject_id
        GROUP BY c.id, c.name
        ORDER BY {w_avg} DESC NULLS LAST
    """).fetchall()
    for c_name, c_count, c_avg in cls_rows:
        ws4.append([c_name, c_count, c_avg])

    ws5 = wb.create_sheet("科目统计")
    ws5.append(["科目", "成绩条数", "平均分"])
    sub_rows = conn.execute("""
        SELECT sub.name, COUNT(sc.id), AVG(sc.score)
        FROM subjects sub
        LEFT JOIN scores sc ON sc.subject_id = sub.id
        GROUP BY sub.id, sub.name
        ORDER BY AVG(sc.score) DESC NULLS LAST
    """).fetchall()
    for s_name, s_count, s_avg in sub_rows:
        ws5.append([s_name, s_count, s_avg])

    ws6 = wb.create_sheet("排名")
    ws6.append(["名次", "姓名", "平均分"])
    # 综合口径（跨科目平均），与 GET /api/rank 缺省行为一致：RANK 并列跳号，
    # NULLS LAST 防无成绩学生霸占第 1（PG 的 DESC 默认 NULLS FIRST）
    rank_rows = conn.execute(f"""
        SELECT rk, name, avg_score FROM (
            SELECT s.name AS name,
                   {w_avg} AS avg_score,
                   RANK() OVER (ORDER BY {w_avg} DESC NULLS LAST) AS rk
            FROM students s
            LEFT JOIN scores sc ON sc.student_id = s.id
            LEFT JOIN subjects w ON w.id = sc.subject_id
            WHERE s.is_deleted = 0
            GROUP BY s.id, s.name
        ) t
        WHERE avg_score IS NOT NULL
        ORDER BY rk
    """).fetchall()
    for rk, r_name, r_avg in rank_rows:
        ws6.append([rk, r_name, r_avg])

    ws7 = wb.create_sheet("热力图")
    # 矩阵形态：首行 = 科目名，首列 = 班级名，格子 = 该班该科平均分。
    # 空格留空（不补 0）——0 分和没考是两回事，与 /api/stats/heatmap 同一语义
    heat_rows = conn.execute("""
        SELECT c.name, sub.name, AVG(sc.score)
        FROM scores sc
        JOIN students s ON s.id = sc.student_id AND s.is_deleted = 0
        JOIN classes c ON c.id = s.class_id
        JOIN subjects sub ON sub.id = sc.subject_id
        GROUP BY c.name, sub.name
        ORDER BY c.name, sub.name
    """).fetchall()
    classes, subjects = [], []
    for h_cls, h_sub, _avg in heat_rows:
        if h_cls not in classes:
            classes.append(h_cls)
        if h_sub not in subjects:
            subjects.append(h_sub)
    matrix = {(h_cls, h_sub): h_avg for h_cls, h_sub, h_avg in heat_rows}
    ws7.append(["班级"] + subjects)
    for c_name in classes:
        ws7.append([c_name] + [matrix.get((c_name, s), "") for s in subjects])

    # ---- 第 8 表：全科目一览（界面卡片的 Excel 版） ----
    # 行=全部在读学生，列=全部科目，格子=真实分数或 0（没考显示 0，与界面一致）。
    # 这是"录入视图"——统计表（热力图/排名）不受影响
    ws8 = wb.create_sheet("全科目一览")
    all_students = students          # 复用已按班/科筛选的名单（筛选时第 8/9 表跟着筛）
    if sub_filter is None:
        all_subjects = conn.execute("SELECT id, name FROM subjects ORDER BY id").fetchall()
    else:
        # 科目筛选：一览表缩为"名单 × 该科一列"（录入视图的该科专版）
        all_subjects = [(sub_filter, sub_name)]
    detail_map = {(d_name, d_subject): d_score for d_name, d_subject, d_score, _rk in detail}

    ws8.append(["姓名"] + [s_name for _sid, s_name in all_subjects])
    for stu in all_students:
        ws8.append(
            [stu["name"]]
            + [detail_map.get((stu["name"], s_name), 0) for _sid, s_name in all_subjects]
        )

    # ---- 第 9 表：班内排名总览（班级区块式，契约见 REQUIREMENTS.md） ----
    # 一个班一个区块：班名标题行 + 表头行 + 学生名次矩阵。格子 = 单科口径班内名次，
    # 与成绩明细「班内排名」列/卡片徽章同一条 SQL（上面的 detail 已带 rk，直接复用）。
    # 未考留空（名次没意义，不写 0）；未分班学生归入"未分班"区块（PARTITION NULL 同组）。
    ws9 = wb.create_sheet("班内排名总览")
    subject_names = [s_name for _sid, s_name in all_subjects]

    class_rows = conn.execute("SELECT id, name FROM classes ORDER BY id").fetchall()
    # 学生按班级归堆；className 为空 = 未分班，单独成堆排最后
    groups = {c_name: [] for _cid, c_name in class_rows}
    groups["未分班"] = []
    for stu in all_students:
        groups[stu["className"] or "未分班"].append(stu)

    for g_name in [c_name for _cid, c_name in class_rows] + ["未分班"]:
        members = groups[g_name]
        if not members:                     # 没有学生的班不出区块（省得只剩标题的空壳）
            continue
        ws9.append([g_name])
        ws9.append(["姓名"] + subject_names)
        # 区块内按当前口径的单科名次升序（缺省 = 综合科；科目筛选时 = 该科——
        # 所见即所排；并列同号相邻），没名次的排最后、再按姓名
        sort_subject = sub_name if sub_filter is not None else "综合"
        def sort_key(st):
            rk = rank_map.get((st["name"], sort_subject))
            return (rk is None, rk or 0, st["name"])

        members.sort(key=sort_key)
        for st in members:
            ws9.append(
                [st["name"]]
                + [rank_map.get((st["name"], sub), "") for sub in subject_names]
            )

    # 写进内存缓冲区（不落盘），指针拨回开头后整体发给浏览器
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    stamp = datetime.now().strftime('%Y%m%d-%H%M')
    # 文件名带上筛选范围（班名/科目名，可同时带）；非法字符替换同老规则
    scope = "-".join(n for n in (cls_name, sub_name) if n)
    if scope:
        safe_name = re.sub(r'[\\/:*?"<>|]', "_", scope)
        fname = f"成绩导出-{safe_name}-{stamp}.xlsx"
    else:
        fname = f"成绩导出-{stamp}.xlsx"
    return send_file(
        buf,
        as_attachment=True,
        download_name=fname,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )



@bp.route("/api/import", methods=["POST"])
def api_import():
    """Excel 批量导入成绩（契约见 REQUIREMENTS.md）。
    请求：multipart/form-data，字段 file（.xlsx，≤2MB）
    策略：逐行容错（合法行入库、非法行进 failed 报告）；同名学生覆盖更新。
    返回：200 {total, inserted, updated, failed:[{row,name,reason}]} / 400 文件不合法"""
    f = request.files.get("file")
    if f is None:
        return jsonify({"error": "缺少文件字段 file"}), 400
    if not (f.filename or "").lower().endswith(".xlsx"):
        return jsonify({"error": "仅支持 .xlsx 文件"}), 400
    blob = f.read()
    if len(blob) > MAX_IMPORT_SIZE:
        return jsonify({"error": "文件超过 2MB 上限"}), 400

    try:
        wb = load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    except Exception:
        return jsonify({"error": "无法解析的 xlsx 文件"}), 400
    all_rows = list(wb.active.iter_rows(values_only=True))
    wb.close()
    if not all_rows:
        return jsonify({"total": 0, "inserted": 0, "updated": 0,
                        "classesCreated": 0, "failed": []})

    # 按表头名匹配列（不认位置）：既支持导入模板（姓名/分数/班级），
    # 也直接认得导出文件的格式（姓名/门数/平均分/状态/班级，取平均分作成绩）。
    # 表头缺姓名或分数列时回退老位置（0/1/2），兼容最老的模板。
    header = all_rows[0]
    rows = all_rows[1:]
    hmap = {str(h).strip(): i for i, h in enumerate(header) if h is not None}

    def col_of(*names):
        for n in names:
            if n in hmap:
                return hmap[n]
        return None

    name_i = col_of("姓名", "名字")
    score_i = col_of("分数", "平均分")
    class_i = col_of("班级")
    subject_i = col_of("科目")
    if name_i is None or score_i is None:
        name_i, score_i, class_i, subject_i = 0, 1, 2, None

    conn = db.get_conn()
    inserted = updated = 0
    classes_created = 0
    subjects_created = 0
    class_cache = {}  # 班名 → id 的本次导入内缓存：同名班只查/建一次
    subject_cache = {}

    default_subject = conn.execute(
        "SELECT id, name FROM subjects WHERE name = '综合'"
    ).fetchone()
    default_subject_id = default_subject[0] if default_subject else None

    def get_or_create_class(cname):
        """班名 → 班级 id。库里没有就自动建（本次导入内同班只建一次）。"""
        nonlocal classes_created
        if cname in class_cache:
            return class_cache[cname]
        row = conn.execute(
            "SELECT id FROM classes WHERE name = %s", (cname,)
        ).fetchone()
        if row is None:
            conn.execute("INSERT INTO classes (name) VALUES (%s)", (cname,))
            row = conn.execute(
                "SELECT id FROM classes WHERE name = %s", (cname,)
            ).fetchone()
            classes_created += 1
        class_cache[cname] = row[0]
        return row[0]

    def resolve_subject(sname):
        """科目名 → (id, name)。空名 = 默认"综合"；不存在自动建（对称于自动建班）。"""
        nonlocal subjects_created
        if not sname:
            return default_subject_id, "综合"
        if sname in subject_cache:
            return subject_cache[sname]
        row = conn.execute(
            "SELECT id, name FROM subjects WHERE name = %s", (sname,)
        ).fetchone()
        if row is None:
            conn.execute("INSERT INTO subjects (name) VALUES (%s)", (sname,))
            row = conn.execute(
                "SELECT id, name FROM subjects WHERE name = %s", (sname,)
            ).fetchone()
            subjects_created += 1
        subject_cache[sname] = row
        return row[0], row[1]

    failed = []

    for row_no, r in enumerate(rows, start=2):  # 行号按 xlsx 真实行号：首条数据是第 2 行
        # 空行（两个格子都空）静默跳过：Excel 拖动常带出尾部空行，不算错误
        if r is None or (r[0] is None and len(r) < 2) or all(c is None for c in r):
            continue
        name = str(r[name_i]).strip() if len(r) > name_i and r[name_i] is not None else ""
        raw_score = r[score_i] if len(r) > score_i else None
        # 可选班级列：空单元格/缺列 = 未指定（新学生未分班，老学生保留原班）
        raw_class = r[class_i] if class_i is not None and len(r) > class_i else None
        excel_class = str(raw_class).strip()[:30] if raw_class is not None else ""
        excel_class = excel_class or None
        # 可选科目列：空 = 综合科；不存在的科目自动创建
        raw_subject = r[subject_i] if subject_i is not None and len(r) > subject_i else None
        excel_subject = str(raw_subject).strip()[:30] if raw_subject is not None else ""
        excel_subject = excel_subject or None

        if not name:
            failed.append({"row": row_no, "name": "", "reason": "姓名为空"})
            continue
        try:
            score = float(raw_score)
        except (TypeError, ValueError):
            failed.append({"row": row_no, "name": name, "reason": "分数不是数字"})
            continue
        if not (0 <= score <= 100):
            failed.append({"row": row_no, "name": name, "reason": "分数超出 0~100"})
            continue

        try:
            existing = conn.execute("""
                SELECT s.id, s.class_id, c.name
                FROM students s LEFT JOIN classes c ON c.id = s.class_id
                WHERE s.name = %s AND s.is_deleted = 0
            """, (name,)).fetchone()
            if existing:
                sid, cur_class_id, cur_class_name = existing
                # 班级覆盖 + 转班审计：Excel 给了班且和当前不同 → 更新并留痕
                new_class_id = cur_class_id
                if excel_class and excel_class != cur_class_name:
                    new_class_id = get_or_create_class(excel_class)
                    db.record_history(
                        conn, name, "转班", None, None, get_operator(),
                        old_label=cur_class_name or "未分班",
                        new_label=excel_class,
                    )
                    conn.execute(
                        "UPDATE students SET class_id = %s WHERE id = %s",
                        (new_class_id, sid),
                    )
                # 按（学生，科目）覆盖成绩：只动这一科，其他科目原封不动。
                # UPSERT 原子写：同科永远一行（与 /api/scores 同一道栏杆）
                subj_id, subj_name = resolve_subject(excel_subject)
                prev = conn.execute(
                    "SELECT score FROM scores WHERE student_id = %s AND subject_id = %s",
                    (sid, subj_id),
                ).fetchone()
                old_score = prev[0] if prev else None
                db.record_history(conn, name, "导入", old_score, score, get_operator(),
                                  new_label=subj_name)
                db.upsert_score(conn, sid, score, subj_id)
                updated += 1
            else:
                new_class_id = get_or_create_class(excel_class) if excel_class else None
                conn.execute(
                    "INSERT INTO students (name, class_id) VALUES (%s, %s)",
                    (name, new_class_id),
                )
                new_id = conn.execute(
                    "SELECT id FROM students WHERE name = %s", (name,)
                ).fetchone()[0]
                subj_id, subj_name = resolve_subject(excel_subject)
                db.upsert_score(conn, new_id, score, subj_id)
                db.record_history(conn, name, "录入", None, score, get_operator(),
                                  new_label=subj_name)
                inserted += 1
            conn.commit()  # 每行落账：前面的行不受后面失败的影响
        except psycopg2.Error:
            conn.rollback()
            failed.append(
                {"row": row_no, "name": name, "reason": "数据库写入失败"}
            )

    return jsonify(
        {"total": len(rows), "inserted": inserted, "updated": updated,
         "classesCreated": classes_created, "subjectsCreated": subjects_created,
         "failed": failed}
    )
