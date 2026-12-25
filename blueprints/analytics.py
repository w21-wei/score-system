# -*- coding: utf-8 -*-
"""分析蓝图：全班统计/各科统计/班级对比/分数段分布/热力图/排名列。"""
from flask import Blueprint, jsonify, request

import db
from helpers import (query_class_report, query_class_stats, query_distribution,
                     query_heatmap, query_students, query_stats, query_subject_stats)

bp = Blueprint("analytics", __name__)


@bp.route("/api/report/class/<int:class_id>")
def api_class_report(class_id):
    """班级报告全家桶（"班级报告"板块用）：概要/各科均分+冠军/分布/学生名次表，
    一条接口全包（契约见 REQUIREMENTS.md《班级报告页》）。
    班不存在 → 404（比静默出空报告诚实）。"""
    report = query_class_report(class_id)
    if report is None:
        return jsonify({"error": f"班级 {class_id} 不存在"}), 404
    return jsonify(report)


@bp.route("/api/stats/heatmap")
def api_heatmap():
    """班级×科目 平均分热力图。返回 echarts heatmap 约定的坐标格式：
    {"classes": [班名...], "subjects": [科名...], "data": [[行号, 列号, 平均分], ...]}
    INNER JOIN 三连 = 只出"有班级且有成绩"的格子——
    未分班学生（class_id NULL）被 JOIN classes 自然排除（沿用"未分班不上图"决策），
    某班某科没人考 → 该组合无聚合行 → 格子缺席（前端留白而非补 0，0 分和没考是两回事）。"""
    return jsonify(query_heatmap())


@bp.route("/api/stats")
def api_stats():
    # 统计不参与分页：per_page 取超大值拿全量
    students, _total = query_students(per_page=10 ** 9)
    return jsonify(query_stats(students))


@bp.route("/api/stats/subjects")
def api_stats_subjects():
    """各科平均分对比（柱状图数据）：每科的成绩条数和平均分，按平均分降序。"""
    return jsonify(query_subject_stats())


@bp.route("/api/stats/classes")
def api_stats_classes():
    """各班平均分对比（柱状图数据）：只统计真实班级（未分班不上图）。
    count = 班内在读学生数（排除回收站），avg = 班内全体成绩总平均。
    JOIN 条件里带 is_deleted=0，回收站学生既不进 count 也不进 avg。"""
    return jsonify(query_class_stats())


@bp.route("/api/stats/distribution")
def api_distribution():
    """分数段分布：按每个学生的平均分切五档，返回各档人数（饼图数据）。
    SQL 条件聚合：CASE WHEN 在数据库里就地分档，不在 Python 里循环。"""
    return jsonify(query_distribution())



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
    # 加权平均与 helpers.W_AVG 同一口径（跨科排名必须跟列表同权，否则同屏打架）
    w_avg = "SUM(sc.score * w.weight) / NULLIF(SUM(w.weight), 0)"
    rows = conn.execute(f"""
        SELECT name, rk FROM (
            SELECT s.name AS name,
                   {w_avg} AS avg_score,
                   RANK() OVER (ORDER BY {w_avg} DESC NULLS LAST) AS rk
            FROM students s
            LEFT JOIN scores sc ON sc.student_id = s.id{join_sql}
            LEFT JOIN subjects w ON w.id = sc.subject_id
            WHERE s.is_deleted = 0{where_extra}
            GROUP BY s.id, s.name
        ) t
        WHERE avg_score IS NOT NULL
        ORDER BY rk
    """, join_params + where_params).fetchall()
    return jsonify([{"name": r[0], "rank": r[1]} for r in rows])
