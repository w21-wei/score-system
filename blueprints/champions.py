# -*- coding: utf-8 -*-
"""状元榜蓝图：每科最高分得主（登录版，含学生姓名）。

分组取最值的窗口函数解法：RANK() OVER (PARTITION BY 科目 ORDER BY 分数 DESC)
——按科目分区各自排名，外层取 rk=1；同分并列天然都上（RANK 并列同号）。
对比子查询解法（WHERE score = (SELECT MAX...)）：
窗口函数一遍扫完、语义直白，且与本项目 /api/rank 的窗口函数套路一脉相承。"""

from flask import Blueprint, jsonify

import db

bp = Blueprint("champions", __name__)


@bp.route("/api/champions")
def api_champions():
    """每科状元。回收站学生不参与（is_deleted=0 在 JOIN 条件里）；
    没成绩的科目无分区行 → 自然不上榜。"""
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT subject, name, score FROM (
            SELECT sub.name AS subject,
                   s.name   AS name,
                   sc.score AS score,
                   RANK() OVER (PARTITION BY sub.id ORDER BY sc.score DESC) AS rk
            FROM scores sc
            JOIN students s ON s.id = sc.student_id AND s.is_deleted = 0
            JOIN subjects sub ON sub.id = sc.subject_id
        ) t
        WHERE rk = 1
        ORDER BY subject
    """).fetchall()
    return jsonify([{"subject": r[0], "name": r[1], "score": r[2]} for r in rows])
