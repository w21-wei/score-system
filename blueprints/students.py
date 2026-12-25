# -*- coding: utf-8 -*-
"""学生蓝图：列表/新建/删除(回收站)/恢复/彻底删/转班/各科成绩/回收站清单。"""
from flask import Blueprint, jsonify, request

import psycopg2

import db
from helpers import get_operator, query_students

bp = Blueprint("students", __name__)


@bp.route("/api/students")
def api_students():
    """分页学生列表。查询参数：
    ?page=1&per_page=10&q=关键字
    返回信封：{"students": [...], "total": 总数, "page": 当前页,
              "per_page": 每页条数, "total_pages": 总页数}"""
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    try:
        per_page = min(100, max(1, int(request.args.get("per_page", 10))))
    except ValueError:
        per_page = 10
    q = (request.args.get("q") or "").strip() or None

    # 班级筛选：?class_id=N（0 = 未分班，见 query_students 的约定）
    raw_class = request.args.get("class_id")
    if raw_class:
        try:
            class_id = int(raw_class)
        except ValueError:
            return jsonify({"error": "class_id 必须是数字"}), 400
    else:
        class_id = None

    # 排序：sort/order 的合法性由 query_students 的白名单兜底，非法值静默回退默认
    sort = (request.args.get("sort") or "name").strip().lower()
    order = (request.args.get("order") or "asc").strip().lower()

    # 科目维度：?subject_id=N → 门数/平均分只算该科目（None=跨全部科目聚合）
    raw_subject = request.args.get("subject_id")
    if raw_subject:
        try:
            subject_id = int(raw_subject)
        except ValueError:
            return jsonify({"error": "subject_id 必须是数字"}), 400
    else:
        subject_id = None

    students, total = query_students(q, page, per_page, class_id, sort, order, subject_id)
    return jsonify({
        "students": students,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": (total + per_page - 1) // per_page,  # 向上取整
    })



@bp.route("/api/students/<name>", methods=["DELETE"])
def api_delete_student(name):
    """软删除：只打标记移入回收站，不真删。
    返回：200 移入成功 / 404 学生不存在（或已在回收站）"""
    conn = db.get_conn()
    row = conn.execute(
        "SELECT id FROM students WHERE name = %s AND is_deleted = 0", (name,)
    ).fetchone()
    if row is None:
            return jsonify({"error": f"学生 {name} 不存在（或已在回收站）"}), 404
    conn.execute("UPDATE students SET is_deleted = 1 WHERE id = %s", (row[0],))
    conn.commit()
    return jsonify({"message": f"已将 {name} 移入回收站，可随时还原"})


@bp.route("/api/trash")
def api_trash():
    """回收站列表：所有被打删除标记的学生"""
    conn = db.get_conn()
    rows = conn.execute(
        "SELECT id, name FROM students WHERE is_deleted = 1 ORDER BY name"
    ).fetchall()
    return jsonify([{"id": i, "name": n} for i, n in rows])


@bp.route("/api/students/<name>/restore", methods=["POST"])
def api_restore_student(name):
    """从回收站还原。返回：200 还原成功 / 404 不在回收站 / 409 同名冲突"""
    conn = db.get_conn()
    row = conn.execute(
        "SELECT id FROM students WHERE name = %s AND is_deleted = 1", (name,)
    ).fetchone()
    if row is None:
            return jsonify({"error": f"回收站里没有 {name}"}), 404
    error = None
    try:
        conn.execute("UPDATE students SET is_deleted = 0 WHERE id = %s", (row[0],))
        conn.commit()
    except psycopg2.IntegrityError:
        conn.rollback()
        error = f"无法还原：已存在另一个 {name}"
    if error:
        return jsonify({"error": error}), 409
    return jsonify({"message": f"已还原 {name}"})


@bp.route("/api/trash/<name>", methods=["DELETE"])
def api_purge_student(name):
    """彻底删除（清空回收站时才用）。真删：先删成绩，再删人，事务保护。"""
    conn = db.get_conn()
    row = conn.execute(
        "SELECT id FROM students WHERE name = %s AND is_deleted = 1", (name,)
    ).fetchone()
    if row is None:
            return jsonify({"error": f"回收站里没有 {name}"}), 404
    try:
        # 审计：记录被彻底删除前的最后平均分（加权口径，与列表一致）
        old_avg = conn.execute("""
            SELECT SUM(sc.score * w.weight) / NULLIF(SUM(w.weight), 0)
            FROM scores sc
            LEFT JOIN subjects w ON w.id = sc.subject_id
            WHERE sc.student_id = %s
        """, (row[0],)).fetchone()[0]
        db.record_history(conn, name, "彻底删除", old_avg, None, get_operator())
        conn.execute("DELETE FROM scores WHERE student_id = %s", (row[0],))
        conn.execute("DELETE FROM students WHERE id = %s", (row[0],))
        conn.commit()
    except psycopg2.IntegrityError as e:
        conn.rollback()
        return jsonify({"error": f"删除失败，已回滚：{e}"}), 500
    return jsonify({"message": f"{name} 已彻底删除，无法再还原"})



@bp.route("/api/students/<name>/scores")
def api_student_scores(name):
    """一人各科成绩明细（档案弹窗用）：综合固定第一，其余按科目名排序；
    每行带 class_rank = 该科在本班的 RANK 名次（PARTITION BY 科目, 班级——
    未分班的 NULL 自成一组；同分并列同名次；回收站学生不参与分区）。
    学生不存在或已进回收站 → 404。"""
    conn = db.get_conn()
    stu = conn.execute(
        "SELECT id, class_id FROM students WHERE name = %s AND is_deleted = 0", (name,)
    ).fetchone()
    if stu is None:
        return jsonify({"error": f"学生 {name} 不存在"}), 404
    rows = conn.execute("""
        SELECT sub.id, sub.name, sc.score, r.rk
        FROM scores sc
        JOIN subjects sub ON sub.id = sc.subject_id
        LEFT JOIN (
            SELECT sc2.student_id, sc2.subject_id,
                   RANK() OVER (PARTITION BY sc2.subject_id, s2.class_id
                                ORDER BY sc2.score DESC) AS rk
            FROM scores sc2
            JOIN students s2 ON s2.id = sc2.student_id AND s2.is_deleted = 0
        ) r ON r.student_id = sc.student_id AND r.subject_id = sc.subject_id
        WHERE sc.student_id = %s
        ORDER BY (sub.name = '综合') DESC, sub.name
    """, (stu[0],)).fetchall()
    return jsonify([
        {"subject_id": sid, "subject": sname, "score": score, "class_rank": rk}
        for sid, sname, score, rk in rows
    ])


@bp.route("/api/students/<name>/rank-trend")
def api_rank_trend(name):
    """名次趋势（档案弹窗折线用）：回放 score_history，还原该生某科每次
    分数变动后的班内名次。契约见 REQUIREMENTS.md《名次趋势图》。

    时光机原理：名次是"比出来的"——要知道当时排第几，得把全班当时的分都复原。
    逐条应用审计事件维护"当前各人分数"，目标学生每条有效事件算一次名次：
    rank = 1 + 比他分高的人数（RANK 并列同号跳号语义）。
    事件范围：action ∈ {录入,导入,更新,删除}；new_label = 科目名（无 label 的
    老式"更新"= 综合科）；转班/彻底删除等非分数事件不参与。
    比较池 = 与目标学生当前同班的人（未分班 NULL 自成一组）；删除后退出直到再录入。
    v1 边界：按当前班级组队，不回溯转班前所在班级。"""
    conn = db.get_conn()
    stu = conn.execute(
        "SELECT id, class_id FROM students WHERE name = %s AND is_deleted = 0", (name,)
    ).fetchone()
    if stu is None:
        return jsonify({"error": f"学生 {name} 不存在"}), 404

    raw_subject = request.args.get("subject_id", type=int)
    if raw_subject:
        subj = conn.execute(
            "SELECT id, name FROM subjects WHERE id = %s", (raw_subject,)
        ).fetchone()
        if subj is None:
            return jsonify({"error": f"科目 {raw_subject} 不存在"}), 400
        _sid, subject_name = subj
    else:
        subject_name = "综合"                      # 缺省画综合科

    # 同班同学的历史事件（IS NOT DISTINCT FROM 让未分班 NULL 正确归组）。
    # 只取"同班"这批人的审计，天然构成比较池——别人的分与我们无关
    rows = conn.execute("""
        SELECT h.student_name, h.action, h.new_value, h.new_label, h.changed_at, h.id
        FROM score_history h
        JOIN students s ON s.name = h.student_name AND s.is_deleted = 0
        WHERE s.class_id IS NOT DISTINCT FROM %s
        ORDER BY h.changed_at, h.id
    """, (stu[1],)).fetchall()

    score_actions = {"录入", "导入", "更新", "删除"}
    events = [
        (r_name, r_action, r_new, r_time)
        for r_name, r_action, r_new, r_label, r_time, _r_id in rows
        if r_action in score_actions
        and (r_label == subject_name or (r_label is None and subject_name == "综合"))
    ]

    current = {}                                   # 姓名 -> 当前分（None = 没分，退出比较）
    points = []
    for ev_name, ev_action, ev_new, ev_time in events:
        if ev_action == "删除" or ev_new is None:
            current.pop(ev_name, None)             # 删除 → 退出比较池
        else:
            current[ev_name] = float(ev_new)
        if ev_name == name and ev_new is not None:  # 目标学生的每次有效变动 = 一个点
            rank = 1 + sum(1 for v in current.values() if v > float(ev_new))
            points.append({
                "time": ev_time.isoformat() if hasattr(ev_time, "isoformat") else str(ev_time),
                "score": float(ev_new),
                "rank": rank,
            })

    return jsonify({"subject": subject_name, "points": points})



@bp.route("/api/students", methods=["POST"])
def api_add_student():
    """新增学生。请求体：{"name": "姓名", "class_id": 3（可选，不传=未分班）}
    返回：201 创建成功 / 400 参数不合法 / 409 已存在"""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "姓名不能为空"}), 400

    # 可选班级：传了就必须真实存在（0 或不传 = 未分班）
    raw_class = data.get("class_id")
    if raw_class:
        conn0 = db.get_conn()
        if conn0.execute(
            "SELECT id FROM classes WHERE id = %s", (raw_class,)
        ).fetchone() is None:
            return jsonify({"error": f"班级 {raw_class} 不存在"}), 400

    conn = db.get_conn()
    existing = conn.execute(
        "SELECT id, is_deleted FROM students WHERE name = %s", (name,)
    ).fetchone()
    if existing:
        if existing[1] == 1:
            # 同名的人在回收站里：自动还原，而不是报错
            conn.execute(
                "UPDATE students SET is_deleted = 0 WHERE id = %s", (existing[0],)
            )
            conn.commit()
            return jsonify({"message": f"{name} 原本在回收站，已自动还原"}), 200
        return jsonify({"error": f"学生 {name} 已存在"}), 409

    conn.execute(
        "INSERT INTO students (name, class_id) VALUES (%s, %s)",
        (name, raw_class or None),
    )
    # 初始 0 分（契约《新学生初始 0 分》）：挂一条综合 0，让"加学生"之后
    # 只需要"改"而不需要先"加"。审计记"录入 0"，0 分是真实成绩行
    # （门数 1、平均分 0、状态不及格）。
    zonghe = conn.execute(
        "SELECT id, name FROM subjects WHERE name = '综合'"
    ).fetchone()
    if zonghe:
        sid = conn.execute(
            "SELECT id FROM students WHERE name = %s", (name,)
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO scores (student_id, score, subject_id) VALUES (%s, %s, %s)",
            (sid, 0, zonghe[0]),
        )
        db.record_history(conn, name, "录入", None, 0, get_operator(),
                          new_label=zonghe[1])
    conn.commit()
    return jsonify({"message": f"已添加学生：{name}（综合初始 0 分）"}), 201  # Created


@bp.route("/api/students/<name>/class", methods=["PUT"])
def api_transfer_class(name):
    """学生转班。body {"class_id": N}：N≥1 转入指定班，0=转回未分班。
    转班在审计表留痕（old_label/new_label 存班名文本）。
    返回：200 成功（或"已在该班"提示）/ 400 班级不存在 / 404 学生不存在"""
    data = request.get_json(silent=True) or {}
    try:
        class_id = int(data.get("class_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "class_id 必须是数字"}), 400

    conn = db.get_conn()
    row = conn.execute("""
        SELECT s.id, s.class_id, c.name
        FROM students s LEFT JOIN classes c ON c.id = s.class_id
        WHERE s.name = %s AND s.is_deleted = 0
    """, (name,)).fetchone()
    if row is None:
        return jsonify({"error": f"学生 {name} 不存在"}), 404
    sid, cur_class_id, cur_class_name = row

    if class_id != 0:
        target = conn.execute(
            "SELECT name FROM classes WHERE id = %s", (class_id,)
        ).fetchone()
        if target is None:
            return jsonify({"error": f"班级 {class_id} 不存在"}), 400
        target_name = target[0]
    else:
        target_name = None  # 未分班

    new_class_id = class_id if class_id != 0 else None
    if cur_class_id == new_class_id:
        return jsonify({"message": f"{name} 已在该班，无需转班"})

    db.record_history(
        conn, name, "转班", None, None, get_operator(),
        old_label=cur_class_name or "未分班",
        new_label=target_name or "未分班",
    )
    conn.execute("UPDATE students SET class_id = %s WHERE id = %s", (new_class_id, sid))
    conn.commit()
    return jsonify({"message": f"{name} 已转入 {target_name or '未分班'}"})
