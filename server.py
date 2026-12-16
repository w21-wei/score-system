# -*- coding: utf-8 -*-
"""
server.py：Flask 后端接口（第一小步：只读接口）
GET /api/students  →  返回全部学生（含统计）的 JSON
GET /api/stats     →  返回全班统计（人数/最高分/平均分）

运行：python server.py，然后浏览器访问 http://127.0.0.1:5000/api/students
"""

import io
import os
from datetime import datetime

import db  # 数据库抽象层（PostgreSQL）
import psycopg2
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory, send_file
from openpyxl import Workbook, load_workbook

load_dotenv()

app = Flask(__name__)
app.json.ensure_ascii = False  # 让中文以原样返回，而不是 \uXXXX 转义

# 启动时确保云端 PostgreSQL 的表结构就绪（幂等）
db.ensure_schema()

# 登录凭据：密码从环境变量读取（安全原则：密钥不进代码）。
# 本地默认 admin/changeme2026；云端部署时在 WSGI 文件里用
# os.environ["APP_PASSWORD"] = "真密码" 覆盖。
APP_USER = os.environ.get("APP_USER", "admin")
APP_PASSWORD = os.environ.get("APP_PASSWORD", "changeme2026")

# Excel 批量导入的文件大小上限（2MB）。做成常量：测试用 monkeypatch 改小来验证超限分支
MAX_IMPORT_SIZE = 2 * 1024 * 1024


@app.before_request
def require_basic_auth():
    """门卫钩子：每个请求进门之前先查证件。
    没带证件或证件不对 → 401 + WWW-Authenticate 标记，
    浏览器收到后会自动弹出用户名/密码框。"""
    auth = request.authorization
    if (
        auth
        and auth.username == APP_USER
        and auth.password == APP_PASSWORD
    ):
        return None  # 证件有效，放行
    return (
        jsonify({"error": "需要登录"}),
        401,
        {"WWW-Authenticate": 'Basic realm="ScoreSystem"'},
    )
DIST_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "frontend", "dist"
)


@app.route("/")
def index():
    """生产模式入口：返回 Vite 打包好的前端页面。
    前端和接口同源（同一个 5000 端口），fetch 无跨域问题。"""
    return send_from_directory(DIST_DIR, "index.html")


@app.route("/<path:filename>")
def web_files(filename):
    """托管打包产物（assets 里的 JS/CSS 等）。
    send_from_directory 会检查路径，防止 ../ 攻击。
    /api 路由优先级更高，不会被这条兜底路由截住。"""
    return send_from_directory(DIST_DIR, filename)


def get_operator():
    """从登录凭据里取当前操作者用户名（门卫验过的证件直接抄写）。"""
    auth = request.authorization
    return auth.username if auth else "anonymous"


def query_students(name_filter=None, page=1, per_page=10, class_id=None, sort="name", order="asc", subject_id=None):
    """分页查询在读学生。返回 (学生列表, 总数)。
    name_filter：按姓名模糊搜索（服务端 LIKE，配合分页使用）；
    class_id：None=全部；0=未分班（class_id IS NULL）；N=指定班级；
    subject_id：None=跨全部科目聚合；N=只算该科目的成绩（门数/平均分都按此口径）；
    sort/order：排序。核心安全设计——ORDER BY 没法参数化，用白名单映射：
    sort 只能取 SORT_MAP 里的键，取不到就回退 s.name，用户输入永远拼不进 SQL。
    LIMIT/OFFSET：第 page 页取 per_page 行。"""
    SORT_MAP = {
        "name": "s.name",
        "avg": "AVG(sc.score)",
        "count": "COUNT(sc.id)",
    }
    sort_col = SORT_MAP.get(sort, "s.name")       # 非法值 → 姓名序（白名单兜底）
    order_sql = "DESC" if order == "desc" else "ASC"
    # 暂无成绩的学生（聚合值 NULL）排最后：按值排序时始终 NULLS LAST
    nulls_sql = " NULLS LAST" if sort_col != "s.name" else ""

    conn = db.get_conn()
    where = "WHERE s.is_deleted = 0"
    where_params = []
    if name_filter:
        where += " AND s.name LIKE %s"
        where_params.append(f"%{name_filter}%")
    if class_id is not None:
        if class_id == 0:  # 约定：0 表示"未分班"（真实班级 id 从 1 开始）
            where += " AND s.class_id IS NULL"
        else:
            where += " AND s.class_id = %s"
            where_params.append(class_id)

    # 科目维度：筛科目时在 JOIN 条件里限定（聚合只算该科的成绩），
    # join 参数在 SQL 文本里出现在 where 参数之前，拼参数时要保持这个顺序
    join_sql = "LEFT JOIN scores sc ON sc.student_id = s.id"
    join_params = []
    if subject_id is not None:
        join_sql += " AND sc.subject_id = %s"
        join_params.append(subject_id)

    # 总数：外面包一层子查询，因为 GROUP BY 后每人才是一行
    total = conn.execute(
        f"SELECT COUNT(*) FROM (SELECT s.id FROM students s {join_sql} {where})",
        join_params + where_params,
    ).fetchone()[0]

    offset = (page - 1) * per_page
    rows = conn.execute(f"""
        SELECT s.name,
               COUNT(sc.id),
               AVG(sc.score),
               CASE
                   WHEN AVG(sc.score) IS NULL THEN 'none'
                   WHEN AVG(sc.score) >= 60   THEN 'pass'
                   ELSE                            'fail'
               END,
               s.class_id,
               c.name
        FROM students s
        {join_sql}
        LEFT JOIN classes c ON c.id = s.class_id
        {where}
        GROUP BY s.id, s.name, s.class_id, c.name
        ORDER BY {sort_col} {order_sql}{nulls_sql}
        LIMIT %s OFFSET %s
    """, join_params + where_params + [per_page, offset]).fetchall()

    label = {"pass": "及格", "fail": "不及格", "none": "暂无成绩"}
    students = [
        {
            "name": name,
            "count": count,
            "avg": avg,
            "status": status,
            "statusText": label[status],
            "classId": cid,
            "className": cname,
        }
        for name, count, avg, status, cid, cname in rows
    ]
    return students, total


def query_stats(students):
    """全班统计：总人数、最高平均分、全班平均分（None 不参与计算）"""
    avgs = [s["avg"] for s in students if s["avg"] is not None]
    return {
        "total": len(students),
        "maxAvg": max(avgs) if avgs else None,
        "avg": round(sum(avgs) / len(avgs), 1) if avgs else None,
    }


@app.route("/api/students")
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


@app.route("/api/rank")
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


@app.route("/api/classes")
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


@app.route("/api/classes", methods=["POST"])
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


@app.route("/api/classes/<int:class_id>", methods=["DELETE"])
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


@app.route("/api/subjects")
def api_list_subjects():
    """科目清单：每个科目带成绩条数（学生成绩表里挂在该科下的记录数）。"""
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT sub.id, sub.name, COUNT(sc.id)
        FROM subjects sub
        LEFT JOIN scores sc ON sc.subject_id = sub.id
        GROUP BY sub.id, sub.name
        ORDER BY sub.id
    """).fetchall()
    return jsonify([{"id": r[0], "name": r[1], "count": r[2]} for r in rows])


@app.route("/api/subjects", methods=["POST"])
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


@app.route("/api/subjects/<int:subject_id>", methods=["DELETE"])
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


@app.route("/api/students/<name>", methods=["DELETE"])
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


@app.route("/api/trash")
def api_trash():
    """回收站列表：所有被打删除标记的学生"""
    conn = db.get_conn()
    rows = conn.execute(
        "SELECT id, name FROM students WHERE is_deleted = 1 ORDER BY name"
    ).fetchall()
    return jsonify([{"id": i, "name": n} for i, n in rows])


@app.route("/api/students/<name>/restore", methods=["POST"])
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


@app.route("/api/trash/<name>", methods=["DELETE"])
def api_purge_student(name):
    """彻底删除（清空回收站时才用）。真删：先删成绩，再删人，事务保护。"""
    conn = db.get_conn()
    row = conn.execute(
        "SELECT id FROM students WHERE name = %s AND is_deleted = 1", (name,)
    ).fetchone()
    if row is None:
            return jsonify({"error": f"回收站里没有 {name}"}), 404
    try:
        # 审计：记录被彻底删除前的最后平均分
        old_avg = conn.execute(
            "SELECT AVG(score) FROM scores WHERE student_id = %s", (row[0],)
        ).fetchone()[0]
        db.record_history(conn, name, "彻底删除", old_avg, None, get_operator())
        conn.execute("DELETE FROM scores WHERE student_id = %s", (row[0],))
        conn.execute("DELETE FROM students WHERE id = %s", (row[0],))
        conn.commit()
    except psycopg2.IntegrityError as e:
        conn.rollback()
        return jsonify({"error": f"删除失败，已回滚：{e}"}), 500
    return jsonify({"message": f"{name} 已彻底删除，无法再还原"})


@app.route("/api/scores/<name>", methods=["PUT"])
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


@app.route("/api/scores/<name>/<int:subject_id>", methods=["DELETE"])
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


@app.route("/api/history/<name>")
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


@app.route("/api/students/<name>/scores")
def api_student_scores(name):
    """一人各科成绩明细（档案弹窗用）：综合固定第一，其余按科目名排序。
    学生不存在或已进回收站 → 404。"""
    conn = db.get_conn()
    stu = conn.execute(
        "SELECT id FROM students WHERE name = %s AND is_deleted = 0", (name,)
    ).fetchone()
    if stu is None:
        return jsonify({"error": f"学生 {name} 不存在"}), 404
    rows = conn.execute("""
        SELECT sub.id, sub.name, sc.score
        FROM scores sc
        JOIN subjects sub ON sub.id = sc.subject_id
        WHERE sc.student_id = %s
        ORDER BY (sub.name = '综合') DESC, sub.name
    """, (stu[0],)).fetchall()
    return jsonify([
        {"subject_id": sid, "subject": sname, "score": score}
        for sid, sname, score in rows
    ])


@app.route("/api/export")
def api_export():
    """导出 Excel：内存生成 .xlsx（两个工作表），以附件形式发给浏览器下载。
    xlsx 本质是 zip 包 —— 合法文件的前两个字节是 PK。"""
    students, _total = query_students(per_page=10 ** 9)

    conn = db.get_conn()
    hist = conn.execute("""
        SELECT student_name, action, old_value, new_value, changed_at
        FROM score_history ORDER BY id DESC
    """).fetchall()

    wb = Workbook()
    ws1 = wb.active
    ws1.title = "学生成绩"
    ws1.append(["姓名", "班级", "门数", "平均分", "状态"])
    for s in students:
        # 列序与网页列表一致；未分班班级列留空（空 = 导入时"未指定"，不会误建班）
        ws1.append([s["name"], s["className"] or "", s["count"], s["avg"], s["statusText"]])

    ws2 = wb.create_sheet("变更历史")
    ws2.append(["姓名", "动作", "旧值", "新值", "时间"])
    for name, action, old, new, changed_at in hist:
        ws2.append([name, action, old, new, changed_at])

    # 第三个工作表：成绩明细（一行一条成绩记录）。它本身就是可导回的模板——
    # 用"批量导入"导回时按（学生，科目）覆盖，改完分数直接导回即可
    ws3 = wb.create_sheet("成绩明细")
    ws3.append(["姓名", "科目", "分数"])
    detail = conn.execute("""
        SELECT s.name, sub.name, sc.score
        FROM scores sc
        JOIN students s ON s.id = sc.student_id
        LEFT JOIN subjects sub ON sub.id = sc.subject_id
        ORDER BY s.name, sub.id
    """).fetchall()
    for d_name, d_subject, d_score in detail:
        ws3.append([d_name, d_subject or "综合", d_score])

    # 写进内存缓冲区（不落盘），指针拨回开头后整体发给浏览器
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    fname = f"成绩导出-{datetime.now().strftime('%Y%m%d-%H%M')}.xlsx"
    return send_file(
        buf,
        as_attachment=True,
        download_name=fname,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.route("/api/stats")
def api_stats():
    # 统计不参与分页：per_page 取超大值拿全量
    students, _total = query_students(per_page=10 ** 9)
    return jsonify(query_stats(students))


@app.route("/api/stats/subjects")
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


@app.route("/api/stats/classes")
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


@app.route("/api/stats/distribution")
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


@app.route("/api/students", methods=["POST"])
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
    conn.commit()
    return jsonify({"message": f"已添加学生：{name}"}), 201  # Created


@app.route("/api/students/<name>/class", methods=["PUT"])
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


@app.route("/api/scores", methods=["POST"])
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

    conn.execute(
        "INSERT INTO scores (student_id, score, subject_id) VALUES (%s, %s, %s)",
        (row[0], score, subject_id),
    )
    # 审计：录入（旧值为空 → 新成绩），label 带上科目名
    db.record_history(conn, name, "录入", None, score, get_operator(),
                      new_label=subject_name)
    conn.commit()
    return jsonify({"message": f"{name} 的新成绩：{score}（{subject_name}）"}), 201


@app.route("/api/import", methods=["POST"])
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
                # 按（学生，科目）覆盖成绩：只动这一科，其他科目原封不动
                subj_id, subj_name = resolve_subject(excel_subject)
                prev = conn.execute(
                    "SELECT score FROM scores WHERE student_id = %s AND subject_id = %s",
                    (sid, subj_id),
                ).fetchone()
                old_score = prev[0] if prev else None
                db.record_history(conn, name, "导入", old_score, score, get_operator(),
                                  new_label=subj_name)
                conn.execute(
                    "DELETE FROM scores WHERE student_id = %s AND subject_id = %s",
                    (sid, subj_id),
                )
                conn.execute(
                    "INSERT INTO scores (student_id, score, subject_id) VALUES (%s, %s, %s)",
                    (sid, score, subj_id),
                )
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
                conn.execute(
                    "INSERT INTO scores (student_id, score, subject_id) VALUES (%s, %s, %s)",
                    (new_id, score, subj_id),
                )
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


if __name__ == "__main__":
    # debug=True：代码一改自动重启，报错直接显示在网页上（开发期专用）
    # 监听 127.0.0.1（只有本机能访问）
    app.run(debug=True, host="0.0.0.0", port=5000)
