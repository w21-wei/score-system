# -*- coding: utf-8 -*-
"""成绩蓝图：加成绩/整体改分/删单科/变更历史。"""
from flask import Blueprint, jsonify, request

import psycopg2

import db
from helpers import get_operator

bp = Blueprint("scores", __name__)


def _save_one_score(conn, name, student_id, score, subject_id, subject_name):
    """单行成绩落库：审计"录入/更新"自动分流 + upsert 原子写（同学生同科永远一行）。
    单条 POST 与批量 POST 共用——同一份数据逻辑只该有一个来源（#57 单源教训）。"""
    prev = conn.execute(
        "SELECT score FROM scores WHERE student_id = %s AND subject_id = %s",
        (student_id, subject_id),
    ).fetchone()
    if prev:
        db.record_history(conn, name, "更新", prev[0], score, get_operator(),
                          new_label=subject_name)
    else:
        db.record_history(conn, name, "录入", None, score, get_operator(),
                          new_label=subject_name)
    db.upsert_score(conn, student_id, score, subject_id)
    return bool(prev)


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
            # UPSERT 原子写：同（学生,科目)永远一行，并发请求不再制造重复行
            db.upsert_score(conn, row[0], score, subject_id)
        else:
            # 审计：记录"旧平均分 → 新成绩"（加权口径，与列表一致）
            old_avg = conn.execute("""
                SELECT SUM(sc.score * w.weight) / NULLIF(SUM(w.weight), 0)
                FROM scores sc
                LEFT JOIN subjects w ON w.id = sc.subject_id
                WHERE sc.student_id = %s
            """, (row[0],)).fetchone()[0]
            db.record_history(conn, name, "更新", old_avg, score, get_operator())
            conn.execute("DELETE FROM scores WHERE student_id = %s", (row[0],))
            # 改分=替换为单门综合成绩（一期从简）：挂上默认科目，避免掉出科目统计。
            # 清空后再 UPSERT：并发 PUT 也不会攒出两条"综合"
            default_subject = conn.execute(
                "SELECT id FROM subjects WHERE name = '综合'"
            ).fetchone()
            db.upsert_score(conn, row[0], score,
                            default_subject[0] if default_subject else None)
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
    # → 审计"更新 旧值→新值"；没有 → 照旧"录入"。
    # 写入走 _save_one_score：与批量录分共用同一份落库逻辑
    verb = "覆盖更新" if _save_one_score(
        conn, name, row[0], score, subject_id, subject_name
    ) else "录入"
    conn.commit()
    return jsonify({"message": f"{name} 的{subject_name}成绩{verb}：{score}"}), 201


@bp.route("/api/scores/batch", methods=["GET"])
def api_batch_scores():
    """批量录分工作台的"整班现况"：一次 SQL 拉整班名单 + 该科已有分数 + 班内名次。
    （前端 N 个并行 fetchStudentScores 会打爆慢链路——一次往返才是正确姿势）
    score=null = 该生该科未考。班级不存在 / 科目不存在 → 404。"""
    class_id = request.args.get("class_id", type=int)
    subject_id = request.args.get("subject_id", type=int)
    conn = db.get_conn()
    if class_id is None or conn.execute(
        "SELECT 1 FROM classes WHERE id = %s", (class_id,)
    ).fetchone() is None:
        return jsonify({"error": f"班级 {class_id} 不存在"}), 404
    if subject_id is None or conn.execute(
        "SELECT 1 FROM subjects WHERE id = %s", (subject_id,)
    ).fetchone() is None:
        return jsonify({"error": f"科目 {subject_id} 不存在"}), 404
    rows = conn.execute("""
        SELECT s.name, sc.score, r.rk
        FROM students s
        LEFT JOIN scores sc ON sc.student_id = s.id AND sc.subject_id = %s
        LEFT JOIN (
            SELECT sc2.student_id, sc2.subject_id,
                   RANK() OVER (PARTITION BY sc2.subject_id, s2.class_id
                                ORDER BY sc2.score DESC) AS rk
            FROM scores sc2
            JOIN students s2 ON s2.id = sc2.student_id AND s2.is_deleted = 0
        ) r ON r.student_id = s.id AND r.subject_id = sc.subject_id
        WHERE s.is_deleted = 0 AND s.class_id = %s
        ORDER BY s.name
    """, (subject_id, class_id)).fetchall()
    return jsonify([
        {"name": n, "score": sc, "class_rank": rk} for n, sc, rk in rows
    ])


@bp.route("/api/scores/batch", methods=["POST"])
def api_batch_scores_save():
    """批量录分（整班一科）：逐行容错——合法行入库，非法行进 failed 报告。
    事务边界 = 每行独立提交（学 #2 导入的口径）：一行错不拖累其他行。
    覆盖语义与单条 POST 完全一致（走同一个 _save_one_score）。
    返回 200 {total, saved, failed:[{name, reason}]}；科目不存在/scores 空 → 400。"""
    data = request.get_json(silent=True) or {}
    rows_in = data.get("scores")
    if not isinstance(rows_in, list) or not rows_in:
        return jsonify({"error": "scores 必须是非空数组"}), 400
    conn = db.get_conn()
    subj = conn.execute(
        "SELECT id, name FROM subjects WHERE id = %s", (data.get("subject_id"),)
    ).fetchone()
    if subj is None:
        return jsonify({"error": f"科目 {data.get('subject_id')} 不存在"}), 400
    subject_id, subject_name = subj

    saved, failed = 0, []
    for item in rows_in:
        name = (str(item.get("name") or "")).strip()
        try:
            score = float(item.get("score"))
        except (TypeError, ValueError):
            failed.append({"name": name, "reason": "分数不是数字"})
            continue
        if not (0 <= score <= 100):
            failed.append({"name": name, "reason": "分数超出 0~100"})
            continue
        stu = conn.execute(
            "SELECT id FROM students WHERE name = %s AND is_deleted = 0", (name,)
        ).fetchone()
        if stu is None:
            failed.append({"name": name, "reason": "学生不存在或已删除"})
            continue
        try:
            _save_one_score(conn, name, stu[0], score, subject_id, subject_name)
            conn.commit()          # 每行落账：合法行不受后面失败行影响（逐行容错）
            saved += 1
        except psycopg2.Error:
            conn.rollback()
            failed.append({"name": name, "reason": "数据库写入失败"})
    return jsonify({"total": len(rows_in), "saved": saved, "failed": failed})
