# -*- coding: utf-8 -*-
"""班级与科目蓝图：两边各是 清单/新建/删除 三件套（对称设计）。"""
from flask import Blueprint, jsonify, request

import db

bp = Blueprint("taxonomies", __name__)


@bp.route("/api/classes")
def api_list_classes():
    """班级清单：每个班带在读人数（软删除的不算）。"""
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT c.id, c.name, COUNT(s.id)
        FROM classes c
        LEFT JOIN students s ON s.class_id = c.id AND s.is_deleted = 0
        GROUP BY c.id, c.name
        ORDER BY c.name
    """).fetchall()
    return jsonify([{"id": r[0], "name": r[1], "count": r[2]} for r in rows])


@bp.route("/api/classes", methods=["POST"])
def api_create_class():
    """新建班级。body {"name": "3班"}。返回：201 / 400 名字为空 / 409 重名"""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "班级名不能为空"}), 400
    conn = db.get_conn()
    if conn.execute("SELECT id FROM classes WHERE name = %s", (name,)).fetchone():
        return jsonify({"error": f"班级 {name} 已存在"}), 409
    conn.execute("INSERT INTO classes (name) VALUES (%s)", (name,))
    new_id = conn.execute(
        "SELECT id FROM classes WHERE name = %s", (name,)
    ).fetchone()[0]
    conn.commit()
    return jsonify({"message": f"已创建班级：{name}", "id": new_id}), 201


@bp.route("/api/classes/<int:class_id>", methods=["DELETE"])
def api_delete_class(class_id):
    """删班：班里有在读学生时 409（防误删）。
    只有回收站（软删除）学生挂着引用 → 把他们的 class_id 置空后正常删班
    （恢复出来就是"未分班"，回收站里的人不该挡住班级删除）。"""
    conn = db.get_conn()
    if conn.execute("SELECT id FROM classes WHERE id = %s", (class_id,)).fetchone() is None:
        return jsonify({"error": "班级不存在"}), 404
    occupied = conn.execute(
        "SELECT COUNT(*) FROM students WHERE class_id = %s AND is_deleted = 0",
        (class_id,),
    ).fetchone()[0]
    if occupied:
        return jsonify({"error": f"班内还有 {occupied} 名学生，先转班再删"}), 409
    # 清掉引用（此刻只剩回收站里的学生会挂着这个班）：外键才放行
    conn.execute("UPDATE students SET class_id = NULL WHERE class_id = %s", (class_id,))
    conn.execute("DELETE FROM classes WHERE id = %s", (class_id,))
    conn.commit()
    return jsonify({"message": "班级已删除"})


@bp.route("/api/subjects")
def api_list_subjects():
    """科目清单：每个科目带成绩条数 + 权重（加权平均用，默认 1）。
    多出来的 weight 字段对旧客户端零波及（加字段式变更）。"""
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT sub.id, sub.name, COUNT(sc.id), sub.weight
        FROM subjects sub
        LEFT JOIN scores sc ON sc.subject_id = sub.id
        GROUP BY sub.id, sub.name, sub.weight
        ORDER BY sub.id
    """).fetchall()
    return jsonify([
        {"id": r[0], "name": r[1], "count": r[2], "weight": r[3] if r[3] is not None else 1}
        for r in rows
    ])


@bp.route("/api/subjects", methods=["POST"])
def api_create_subject():
    """新建科目。body {"name": "数学"}。返回：201 / 400 名字为空 / 409 重名"""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "科目名不能为空"}), 400
    conn = db.get_conn()
    if conn.execute("SELECT id FROM subjects WHERE name = %s", (name,)).fetchone():
        return jsonify({"error": f"科目 {name} 已存在"}), 409
    conn.execute("INSERT INTO subjects (name) VALUES (%s)", (name,))
    new_id = conn.execute(
        "SELECT id FROM subjects WHERE name = %s", (name,)
    ).fetchone()[0]
    conn.commit()
    return jsonify({"message": f"已创建科目：{name}", "id": new_id}), 201


@bp.route("/api/subjects/<int:subject_id>", methods=["DELETE"])
def api_delete_subject(subject_id):
    """删科目：三分支——
    ① 默认科目"综合" 400 拒删（它是"无科目老成绩"的承接兜底，删了兜底逻辑就断）；
    ② 科目下还有成绩 409 拒删（与班级"班内有人拒删"对称，防误删）；
    ③ 空科目正常删除。"""
    conn = db.get_conn()
    row = conn.execute(
        "SELECT name FROM subjects WHERE id = %s", (subject_id,)
    ).fetchone()
    if row is None:
        return jsonify({"error": "科目不存在"}), 404
    if row[0] == "综合":
        return jsonify({"error": "综合是默认科目，不允许删除"}), 400
    used = conn.execute(
        "SELECT COUNT(*) FROM scores WHERE subject_id = %s", (subject_id,)
    ).fetchone()[0]
    if used:
        return jsonify({"error": f"该科目下还有 {used} 条成绩，先删成绩再删科目"}), 409
    conn.execute("DELETE FROM subjects WHERE id = %s", (subject_id,))
    conn.commit()
    return jsonify({"message": "科目已删除"})


@bp.route("/api/subjects/<int:subject_id>/weight", methods=["PUT"])
def api_set_subject_weight(subject_id):
    """改科目权重（加权平均用）。body {"weight": 1.5}，合法范围 0.1~10。
    现读无缓存 → 改完全站平均分立即按新权重算。返回：200 / 400 非法 / 404 不存在"""
    data = request.get_json(silent=True) or {}
    try:
        weight = float(data.get("weight"))
    except (TypeError, ValueError):
        return jsonify({"error": "权重必须是数字"}), 400
    if not (0.1 <= weight <= 10):
        return jsonify({"error": "权重必须在 0.1~10 之间"}), 400
    conn = db.get_conn()
    row = conn.execute(
        "SELECT name FROM subjects WHERE id = %s", (subject_id,)
    ).fetchone()
    if row is None:
        return jsonify({"error": f"科目 {subject_id} 不存在"}), 404
    conn.execute("UPDATE subjects SET weight = %s WHERE id = %s", (weight, subject_id))
    conn.commit()
    return jsonify({"message": f"{row[0]} 的权重已设为 {weight}"})
