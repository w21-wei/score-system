# -*- coding: utf-8 -*-
"""分析蓝图：全班统计/各科统计/班级对比/分数段分布/热力图/排名列。"""
from flask import Blueprint, jsonify, request

import db
from helpers import query_students, query_stats

bp = Blueprint("analytics", __name__)


@bp.route("/api/stats/heatmap")
def api_heatmap():
    """班级×科目 平均分热力图。返回 echarts heatmap 约定的坐标格式：
    {"classes": [班名...], "subjects": [科名...], "data": [[行号, 列号, 平均分], ...]}
    INNER JOIN 三连 = 只出"有班级且有成绩"的格子——
    未分班学生（class_id NULL）被 JOIN classes 自然排除（沿用"未分班不上图"决策），
    某班某科没人考 → 该组合无聚合行 → 格子缺席（前端留白而非补 0，0 分和没考是两回事）。"""
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT c.name, sub.name, AVG(sc.score)
        FROM scores sc
        JOIN students s ON s.id = sc.student_id AND s.is_deleted = 0
        JOIN classes c ON c.id = s.class_id
        JOIN subjects sub ON sub.id = sc.subject_id
        GROUP BY c.name, sub.name
        ORDER BY c.name, sub.name
    """).fetchall()

    classes, subjects, data = [], [], []
    for cname, subname, avg in rows:
        if cname not in classes:
            classes.append(cname)
        if subname not in subjects:
            subjects.append(subname)
        data.append([classes.index(cname), subjects.index(subname), avg])
    return jsonify({"classes": classes, "subjects": subjects, "data": data})


@bp.route("/api/stats")
def api_stats():
    # 统计不参与分页：per_page 取超大值拿全量
    students, _total = query_students(per_page=10 ** 9)
    return jsonify(query_stats(students))


@bp.route("/api/stats/subjects")
def api_stats_subjects():
    """各科平均分对比（柱状图数据）：每科的成绩条数和平均分，按平均分降序。"""
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT sub.id, sub.name, COUNT(sc.id), AVG(sc.score)
        FROM subjects sub
        LEFT JOIN scores sc ON sc.subject_id = sub.id
        GROUP BY sub.id, sub.name
        ORDER BY AVG(sc.score) DESC NULLS LAST
    """).fetchall()
    return jsonify([
        {"id": r[0], "name": r[1], "count": r[2], "avg": r[3]} for r in rows
    ])


@bp.route("/api/stats/classes")
def api_stats_classes():
    """各班平均分对比（柱状图数据）：只统计真实班级（未分班不上图）。
    count = 班内在读学生数（排除回收站），avg = 班内全体成绩总平均。
    JOIN 条件里带 is_deleted=0，回收站学生既不进 count 也不进 avg。"""
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT c.id, c.name, COUNT(DISTINCT s.id), AVG(sc.score)
        FROM classes c
        LEFT JOIN students s ON s.class_id = c.id AND s.is_deleted = 0
        LEFT JOIN scores sc ON sc.student_id = s.id
        GROUP BY c.id, c.name
        ORDER BY AVG(sc.score) DESC NULLS LAST
    """).fetchall()
    return jsonify([
        {"id": r[0], "name": r[1], "count": r[2], "avg": r[3]} for r in rows
    ])


@bp.route("/api/stats/distribution")
def api_distribution():
    """分数段分布：按每个学生的平均分切五档，返回各档人数（饼图数据）。
    SQL 条件聚合：CASE WHEN 在数据库里就地分档，不在 Python 里循环。"""
    conn = db.get_conn()
    cur = conn.execute(
        """
        SELECT
            CASE
                WHEN AVG(sc.score) IS NULL            THEN 'none'
                WHEN AVG(sc.score) < 60               THEN 'fail'
                WHEN AVG(sc.score) < 70               THEN 's60'
                WHEN AVG(sc.score) < 80               THEN 's70'
                WHEN AVG(sc.score) < 90               THEN 's80'
                ELSE                                       's90'
            END AS band,
            COUNT(*)
        FROM students s
        LEFT JOIN scores sc ON sc.student_id = s.id
        WHERE s.is_deleted = 0
        GROUP BY s.id, s.name
        """
    )
    counts = {"none": 0, "fail": 0, "s60": 0, "s70": 0, "s80": 0, "s90": 0}
    for band, n in cur.fetchall():
        counts[band] += n   # 累加：同档多名学生（GROUP BY 按人分组，不是按档）
    return jsonify({
        "bands": [
            {"key": "fail", "label": "不及格(<60)", "count": counts["fail"]},
            {"key": "s60",  "label": "及格(60-69)", "count": counts["s60"]},
            {"key": "s70",  "label": "中等(70-79)", "count": counts["s70"]},
            {"key": "s80",  "label": "良好(80-89)", "count": counts["s80"]},
            {"key": "s90",  "label": "优秀(90-100)", "count": counts["s90"]},
            {"key": "none", "label": "暂无成绩",     "count": counts["none"]},
        ]
    })



@bp.route("/api/rank")
def api_rank():
    """排名列数据。?subject_id=N 指定科目维度（缺省 = 综合口径：跨科目平均分）；
    ?class_id=M 指定班级维度（缺省 = 跨班总榜，0 = 未分班，N = 班内排名）——
    两参数正交组合，班级口径与列表筛选一致（同 query_students 的 0/IS NULL 约定）。
    核心 SQL：聚合子查询先把每人压成一行（name + 平均分），再套
    RANK() OVER (ORDER BY avg DESC NULLS LAST) 窗口函数发名次——
    窗口函数 = 不折叠行、按排序给每行算一个值；RANK 同分并列后跳号（1,1,3）；
    NULLS LAST 必须显式写：PG 的 DESC 默认 NULLS FIRST，无成绩学生会霸占第 1。
    只返回该口径下有成绩的学生（平均分 NULL 的被外层 WHERE 滤掉）。"""
    raw_subject = request.args.get("subject_id")
    if raw_subject:
        try:
            subject_id = int(raw_subject)
        except ValueError:
            return jsonify({"error": "subject_id 必须是数字"}), 400
    else:
        subject_id = None

    raw_class = request.args.get("class_id")
    if raw_class:
        try:
            class_id = int(raw_class)
        except ValueError:
            return jsonify({"error": "class_id 必须是数字"}), 400
    else:
        class_id = None

    join_sql = ""
    where_extra = ""
    join_params = []
    where_params = []
    if subject_id is not None:
        # 科目限定放 JOIN 条件（与 query_students 同套路）：
        # 没该科成绩的学生聚合出来是 NULL，被外层滤掉，不会错误上榜
        join_sql = " AND sc.subject_id = %s"
        join_params.append(subject_id)
    if class_id is not None:
        # 班级维度：0 = 未分班（IS NULL），N = 指定班；与列表筛选同一套约定
        if class_id == 0:
            where_extra = " AND s.class_id IS NULL"
        else:
            where_extra = " AND s.class_id = %s"
            where_params.append(class_id)

    conn = db.get_conn()
    rows = conn.execute(f"""
        SELECT name, rk FROM (
            SELECT s.name AS name,
                   AVG(sc.score) AS avg_score,
                   RANK() OVER (ORDER BY AVG(sc.score) DESC NULLS LAST) AS rk
            FROM students s
            LEFT JOIN scores sc ON sc.student_id = s.id{join_sql}
            WHERE s.is_deleted = 0{where_extra}
            GROUP BY s.id, s.name
        ) t
        WHERE avg_score IS NOT NULL
        ORDER BY rk
    """, join_params + where_params).fetchall()
    return jsonify([{"name": r[0], "rank": r[1]} for r in rows])
