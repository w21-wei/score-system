# -*- coding: utf-8 -*-
"""公共助手：登录凭据、审计操作人、学生查询与全班统计。
被多个蓝图共用——这里不放任何路由，只放可复用的纯逻辑。"""

import hashlib
import os

from flask import request

import db

# 登录凭据：密码从环境变量读取（安全原则：密钥不进代码）。
# 本地默认 admin/changeme2026；云端部署时在 WSGI 文件里用
# os.environ["APP_PASSWORD"] = "真密码" 覆盖。
# 在线改密（契约见 REQUIREMENTS.md《密码可修改》）后，settings 表的哈希优先于此兜底值。
APP_USER = os.environ.get("APP_USER", "admin")
APP_PASSWORD = os.environ.get("APP_PASSWORD", "changeme2026")


def _sha256(text):
    """SHA-256 摘要（十六进制）。库里只存这个，不存明文。"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def get_password_hash():
    """当前生效的密码哈希：settings 表优先，没改过 → env 兜底（老行为零破坏）。
    每次现读表 = 改完立即生效，不用重启。"""
    row = db.get_conn().execute(
        "SELECT value FROM settings WHERE key = 'admin_password'"
    ).fetchone()
    return row[0] if row else _sha256(APP_PASSWORD)


def check_password(candidate):
    """校验密码：输入做同样的 SHA-256，与存储的摘要比对（库里永不存明文）。"""
    if not candidate:
        return False
    return _sha256(candidate) == get_password_hash()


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

    # 总数：外面包一层子查询，因为 GROUP BY 后每人才是一行。
    # ⚠️ 内层必须 GROUP BY s.id：LEFT JOIN scores 后一人有多条成绩行，
    # 不分组的话 COUNT 数的是（学生×成绩）对数而不是人数——
    # 初始 0 分 + 多科目上线后此 bug 显形（6 人报 32）
    total = conn.execute(
        f"SELECT COUNT(*) FROM (SELECT s.id FROM students s {join_sql} {where} GROUP BY s.id)",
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


def query_class_stats():
    """各班平均分统计（公开大屏与 /api/stats/classes 共用同一份 SQL）：
    只算真实班级（未分班不上榜），回收站学生不计，按平均分降序。"""
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT c.id, c.name, COUNT(DISTINCT s.id), AVG(sc.score)
        FROM classes c
        LEFT JOIN students s ON s.class_id = c.id AND s.is_deleted = 0
        LEFT JOIN scores sc ON sc.student_id = s.id
        GROUP BY c.id, c.name
        ORDER BY AVG(sc.score) DESC NULLS LAST
    """).fetchall()
    return [{"id": r[0], "name": r[1], "count": r[2], "avg": r[3]} for r in rows]


def query_heatmap():
    """班级×科目热力图数据（公开大屏与 /api/stats/heatmap 共用同一份 SQL）：
    INNER JOIN 三连 = 只出"有班级且有成绩"的格子，未分班/空格缺席。
    返回 echarts 坐标约定：{"classes": [...], "subjects": [...], "data": [[行,列,均分],...]}"""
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
    return {"classes": classes, "subjects": subjects, "data": data}


def query_subject_stats():
    """各科平均分统计（公开大屏与 /api/stats/subjects 共用同一份 SQL）：
    每科的成绩条数和平均分，按平均分降序（没成绩的科目垫底）。"""
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT sub.id, sub.name, COUNT(sc.id), AVG(sc.score)
        FROM subjects sub
        LEFT JOIN scores sc ON sc.subject_id = sub.id
        GROUP BY sub.id, sub.name
        ORDER BY AVG(sc.score) DESC NULLS LAST
    """).fetchall()
    return [{"id": r[0], "name": r[1], "count": r[2], "avg": r[3]} for r in rows]


def query_distribution():
    """分数段分布（公开大屏与 /api/stats/distribution 共用同一份 SQL）：
    按每个学生的平均分切五档，返回各档人数（含"暂无成绩"档）。"""
    conn = db.get_conn()
    cur = conn.execute("""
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
    """)
    counts = {"none": 0, "fail": 0, "s60": 0, "s70": 0, "s80": 0, "s90": 0}
    for band, n in cur.fetchall():
        counts[band] += n   # 累加：同档多名学生（GROUP BY 按人分组，不是按档）
    return {
        "bands": [
            {"key": "fail", "label": "不及格(<60)", "count": counts["fail"]},
            {"key": "s60",  "label": "及格(60-69)", "count": counts["s60"]},
            {"key": "s70",  "label": "中等(70-79)", "count": counts["s70"]},
            {"key": "s80",  "label": "良好(80-89)", "count": counts["s80"]},
            {"key": "s90",  "label": "优秀(90-100)", "count": counts["s90"]},
            {"key": "none", "label": "暂无成绩",     "count": counts["none"]},
        ]
    }
