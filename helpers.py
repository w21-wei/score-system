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


# 加权平均（全站跨科平均的统一口径）：SUM(分数×权重) / SUM(权重)。
# - 权重全 1 时退化为算术平均（默认平滑过渡的根基）；
# - 未考科目没有成绩行 → 其权重不进分母（"没考≠0 分"的加权版）；
# - 只配单科筛选时权重在分子分母同时出现自动约掉——一套公式通吃全科/单科口径；
# - NULLIF 防"没有任何成绩行"时除零（分母为 0 时整体置 NULL，与 AVG 的 NULL 语义一致）
W_AVG = "SUM(sc.score * w.weight) / NULLIF(SUM(w.weight), 0)"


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
        "avg": W_AVG,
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
    # join 参数在 SQL 文本里出现在 where 参数之前，拼参数时要保持这个顺序。
    # ⚠️ 顺序敏感：科目筛选必须挂在 scores 的 JOIN 上——如果先拼权重表 JOIN
    # 再追加 " AND ..."，条件会挂到权重表上把筛选整个架空（本 PR 当场踩过）
    join_sql = "LEFT JOIN scores sc ON sc.student_id = s.id"
    join_params = []
    if subject_id is not None:
        join_sql += " AND sc.subject_id = %s"
        join_params.append(subject_id)
    # w = 科目权重表：加权平均的分子分母都靠它；无成绩行时 sc 全空 → w 也空，聚合为 NULL
    join_sql += " LEFT JOIN subjects w ON w.id = sc.subject_id"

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
               {W_AVG},
               CASE
                   WHEN {W_AVG} IS NULL THEN 'none'
                   WHEN {W_AVG} >= 60   THEN 'pass'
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
        SELECT c.id, c.name, COUNT(DISTINCT s.id), {W_AVG}
        FROM classes c
        LEFT JOIN students s ON s.class_id = c.id AND s.is_deleted = 0
        LEFT JOIN scores sc ON sc.student_id = s.id
        LEFT JOIN subjects w ON w.id = sc.subject_id
        GROUP BY c.id, c.name
        ORDER BY {W_AVG} DESC NULLS LAST
    """.format(W_AVG=W_AVG)).fetchall()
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
    cur = conn.execute(f"""
        SELECT
            CASE
                WHEN {W_AVG} IS NULL            THEN 'none'
                WHEN {W_AVG} < 60               THEN 'fail'
                WHEN {W_AVG} < 70               THEN 's60'
                WHEN {W_AVG} < 80               THEN 's70'
                WHEN {W_AVG} < 90               THEN 's80'
                ELSE                                       's90'
            END AS band,
            COUNT(DISTINCT s.id)
        FROM students s
        LEFT JOIN scores sc ON sc.student_id = s.id
        LEFT JOIN subjects w ON w.id = sc.subject_id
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


# 分数段档位（与 query_distribution 同一份口径：key → 展示名）。
# 班级报告按班复用这套切法，口径漂移只有一处可改
BAND_LABELS = [
    ("fail", "不及格(<60)"),
    ("s60",  "及格(60-69)"),
    ("s70",  "中等(70-79)"),
    ("s80",  "良好(80-89)"),
    ("s90",  "优秀(90-100)"),
    ("none", "暂无成绩"),
]


def query_class_report(class_id):
    """班级报告全家桶（"班级报告"板块专用）。各块口径与对应接口严格一致：
    概要/名次表 = 学生成绩表的综合口径（全科平均分 RANK，NULLS LAST）；
    分布 = query_distribution 同一切档（范围限本班）；冠军 = 并列同分都上（RANK 语义）。
    班不存在 → None（接口层转 404）。"""
    conn = db.get_conn()
    cls = conn.execute("SELECT name FROM classes WHERE id = %s", (class_id,)).fetchone()
    if cls is None:
        return None

    # 学生名次表：全科平均分 + 班内 RANK（与导出"学生成绩"表同一条口径）
    rows = conn.execute(f"""
        SELECT s.name, COUNT(sc.id), {W_AVG},
               RANK() OVER (ORDER BY {W_AVG} DESC NULLS LAST)
        FROM students s
        LEFT JOIN scores sc ON sc.student_id = s.id
        LEFT JOIN subjects w ON w.id = sc.subject_id
        WHERE s.class_id = %s AND s.is_deleted = 0
        GROUP BY s.id, s.name
        ORDER BY {W_AVG} DESC NULLS LAST, s.name
    """, (class_id,)).fetchall()
    students = [
        {"name": name, "count": cnt, "avg": avg,
         "rank": rk if avg is not None else None}   # 无成绩不排名（与导出"留空"同规则）
        for name, cnt, avg, rk in rows
    ]
    real_avgs = [s["avg"] for s in students if s["avg"] is not None]
    overall_avg = round(sum(real_avgs) / len(real_avgs), 1) if real_avgs else None

    # 各科均分 + 单科冠军：一次捞全班的（科目, 学生, 分数），Python 里聚合——
    # 数据量小（班<百人），省去每科一发 N+1 查询
    score_rows = conn.execute("""
        SELECT sub.name, s.name, sc.score
        FROM scores sc
        JOIN students s ON s.id = sc.student_id AND s.is_deleted = 0
        JOIN subjects sub ON sub.id = sc.subject_id
        WHERE s.class_id = %s
        ORDER BY sub.name, sc.score DESC
    """, (class_id,)).fetchall()
    by_sub = {}
    for sub_name, s_name, score in score_rows:
        by_sub.setdefault(sub_name, []).append((s_name, score))
    subjects = []
    for sub_name, entries in by_sub.items():
        scores_list = [e[1] for e in entries]
        top_score = max(scores_list)
        subjects.append({
            "name": sub_name,
            "count": len(scores_list),
            "avg": round(sum(scores_list) / len(scores_list), 1),
            "top_score": top_score,
            "tops": [n for n, sc in entries if sc == top_score],  # 并列冠军都上
        })
    subjects.sort(key=lambda x: -x["avg"])

    # 分数段分布：与 query_distribution 同一套 CASE 切档，范围限本班
    band_rows = conn.execute(f"""
        SELECT
            CASE
                WHEN {W_AVG} IS NULL THEN 'none'
                WHEN {W_AVG} < 60    THEN 'fail'
                WHEN {W_AVG} < 70    THEN 's60'
                WHEN {W_AVG} < 80    THEN 's70'
                WHEN {W_AVG} < 90    THEN 's80'
                ELSE                            's90'
            END AS band,
            COUNT(DISTINCT s.id)   -- 按人数：LEFT JOIN 后一人多行，COUNT(*) 会把多科学生数重
        FROM students s
        LEFT JOIN scores sc ON sc.student_id = s.id
        LEFT JOIN subjects w ON w.id = sc.subject_id
        WHERE s.is_deleted = 0 AND s.class_id = %s
        GROUP BY s.id, s.name
    """, (class_id,)).fetchall()
    counts = {key: 0 for key, _label in BAND_LABELS}
    for band, n in band_rows:
        counts[band] += n
    distribution = [
        {"key": key, "label": label, "count": counts[key]} for key, label in BAND_LABELS
    ]

    return {
        "class_name": cls[0],
        "student_count": len(students),
        "overall_avg": overall_avg,
        "subjects": subjects,
        "distribution": distribution,
        "students": students,
    }
