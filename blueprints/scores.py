# -*- coding: utf-8 -*-
"""成绩蓝图：加成绩/整体改分/删单科/变更历史。"""
from flask import Blueprint, jsonify, request

import psycopg2

import db
from helpers import get_operator

bp = Blueprint("scores", __name__)


@bp.route("/api/scores/<name>", methods=["PUT"])
def api_update_scores(name):
    """整体更新学生成绩：先删旧成绩，再插入新成绩（事务保护）。
    请求体 {"score": 95}。返回：200 成功 / 400 参数不合法 / 404 学生不存在"""
    data = request.get_json(silent=True) or {}
    try:
        score = float(data.get("score"))
    except (TypeError, ValueError):
        return jsonify({"error": "成绩必须是数字"}), 400
    if not (0 <= score <= 100):
        return jsonify({"error": "成绩必须在 0~100 之间"}), 400

    conn = db.get_conn()
    row = conn.execute(
        "SELECT id FROM students WHERE name = %s AND is_deleted = 0", (name,)
    ).fetchone()
    if row is None:
            return jsonify({"error": f"学生 {name} 不存在"}), 404
    try:
        # 可选科目：传了 → 只替换该科成绩（其他科目原封不动）；不传 → 维持现状（全清+综合一条）
        raw_subject = data.get("subject_id")
        if raw_subject:
            subj = conn.execute(
                "SELECT id, name FROM subjects WHERE id = %s", (raw_subject,)
            ).fetchone()
            if subj is None:
                conn.rollback()
                return jsonify({"error": f"科目 {raw_subject} 不存在"}), 400
            subject_id, subject_name = subj
            prev = conn.execute(
                "SELECT score FROM scores WHERE student_id = %s AND subject_id = %s",
                (row[0], subject_id),
            ).fetchone()
            old_score = prev[0] if prev else None
            db.record_history(conn, name, "更新", old_score, score, get_operator(),
                              new_label=subject_name)
            conn.execute(
                "DELETE FROM scores WHERE student_id = %s AND subject_id = %s",
                (row[0], subject_id),
            )
            conn.execute(
                "INSERT INTO scores (student_id, score, subject_id) VALUES (%s, %s, %s)",
                (row[0], score, subject_id),
            )
        else:
            # 审计：记录"旧平均分 → 新成绩"
            old_avg = conn.execute(
                "SELECT AVG(score) FROM scores WHERE student_id = %s", (row[0],)
            ).fetchone()[0]
            db.record_history(conn, name, "更新", old_avg, score, get_operator())
            conn.execute("DELETE FROM scores WHERE student_id = %s", (row[0],))
            # 改分=替换为单门综合成绩（一期从简）：挂上默认科目，避免掉出科目统计
            default_subject = conn.execute(
                "SELECT id FROM subjects WHERE name = '综合'"
            ).fetchone()
            conn.execute(
                "INSERT INTO scores (student_id, score, subject_id) VALUES (%s, %s, %s)",
                (row[0], score, default_subject[0] if default_subject else None),
            )
        conn.commit()
    except psycopg2.Error:
        conn.rollback()
        return jsonify({"error": "更新失败，已回滚"}), 500
    return jsonify({"message": f"{name} 的成绩已更新为 {score}"})


@bp.route("/api/scores/<name>/<int:subject_id>", methods=["DELETE"])
def api_delete_score(name, subject_id):
    """删除该生该科成绩（学生卡片操作中枢用）。
    审计记"删除"：old=被删分数，new=null，new_label=科目名（留痕可追溯）。
    学生不存在 / 科目不存在 / 该科本来就没有成绩 → 404。"""
    conn = db.get_conn()
    stu = conn.execute(
        "SELECT id FROM students WHERE name = %s AND is_deleted = 0", (name,)
    ).fetchone()
    if stu is None:
        return jsonify({"error": f"学生 {name} 不存在"}), 404
    subj = conn.execute(
        "SELECT name FROM subjects WHERE id = %s", (subject_id,)
    ).fetchone()
    if subj is None:
        return jsonify({"error": "科目不存在"}), 404
    prev = conn.execute(
        "SELECT score FROM scores WHERE student_id = %s AND subject_id = %s",
        (stu[0], subject_id),
    ).fetchone()
    if prev is None:
        return jsonify({"error": f"{name} 没有 {subj[0]} 成绩，无需删除"}), 404
    try:
        db.record_history(conn, name, "删除", prev[0], None, get_operator(),
                          new_label=subj[0])
        conn.execute(
            "DELETE FROM scores WHERE student_id = %s AND subject_id = %s",
            (stu[0], subject_id),
        )
        conn.commit()
    except psycopg2.Error:
        conn.rollback()
        return jsonify({"error": "删除失败，已回滚"}), 500
    return jsonify({"message": f"{name} 的 {subj[0]} 成绩已删除"})


@bp.route("/api/history/<name>")
def api_history(name):
    """查询某学生的成绩/班级变更历史（审计表），按时间倒序。
    oldLabel/newLabel 是文本型变更说明（如转班的班名），数值变更时为 null。"""
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT action, old_value, new_value, changed_at, operator, old_label, new_label
        FROM score_history
        WHERE student_name = %s
        ORDER BY id DESC
    """, (name,)).fetchall()
    return jsonify([
        {"action": a, "old": o, "new": n, "time": t, "operator": op,
         "oldLabel": ol, "newLabel": nl}
        for a, o, n, t, op, ol, nl in rows
    ])



@bp.route("/api/scores", methods=["POST"])
def api_add_score():
    """录入成绩。请求体：{"name": "姓名", "score": 85}
    返回：201 成功 / 400 参数不合法 / 404 学生不存在"""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    score = data.get("score")

    # 数据校验：和 main.py 同一套规则，接口层也要拦脏数据
    try:
        score = float(score)
    except (TypeError, ValueError):
        return jsonify({"error": "成绩必须是数字"}), 400
    if not (0 <= score <= 100):
        return jsonify({"error": "成绩必须在 0~100 之间"}), 400

    conn = db.get_conn()
    row = conn.execute(
        "SELECT id FROM students WHERE name = %s", (name,)
    ).fetchone()
    if row is None:
            return jsonify({"error": f"学生 {name} 不存在，请先添加"}), 404

    # 可选科目：不传 = 默认科目"综合"（ensure_schema 保证它存在）；传了必须真实存在
    raw_subject = data.get("subject_id")
    if raw_subject:
        subj = conn.execute(
            "SELECT id, name FROM subjects WHERE id = %s", (raw_subject,)
        ).fetchone()
        if subj is None:
            return jsonify({"error": f"科目 {raw_subject} 不存在"}), 400
        subject_id, subject_name = subj
    else:
        subject_id, subject_name = conn.execute(
            "SELECT id, name FROM subjects WHERE name = '综合'"
        ).fetchone()

    # 同科覆盖（upsert）：该 (学生, 科目) 已有分（如建学生时的初始 0）
    # → 删旧插新，审计"更新 旧值→新值"；没有 → 照旧"录入"。
    # 彻底消灭同科重复行（旧行为是盲插入，会出现两条"综合"）。
    prev = conn.execute(
        "SELECT score FROM scores WHERE student_id = %s AND subject_id = %s",
        (row[0], subject_id),
    ).fetchone()
    if prev:
        old_score = prev[0]
        db.record_history(conn, name, "更新", old_score, score, get_operator(),
                          new_label=subject_name)
        conn.execute(
            "DELETE FROM scores WHERE student_id = %s AND subject_id = %s",
            (row[0], subject_id),
        )
    else:
        old_score = None
        db.record_history(conn, name, "录入", None, score, get_operator(),
                          new_label=subject_name)
    conn.execute(
        "INSERT INTO scores (student_id, score, subject_id) VALUES (%s, %s, %s)",
        (row[0], score, subject_id),
    )
    conn.commit()
    verb = "覆盖更新" if prev else "录入"
    return jsonify({"message": f"{name} 的{subject_name}成绩{verb}：{score}"}), 201
