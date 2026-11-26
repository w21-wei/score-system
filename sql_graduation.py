# -*- coding: utf-8 -*-
"""
SQL 毕业双拼图：子查询 + 索引
拼图1：子查询（标量子查询 / 派生表）
拼图2：索引（CREATE INDEX + EXPLAIN QUERY PLAN 验证）
"""

import sqlite3

conn = sqlite3.connect("score.db")
cur = conn.cursor()


def show(title, sql):
    print(f"### {title}")
    print(f"SQL: {' '.join(sql.split())}")
    cur.execute(sql)
    headers = [d[0] for d in cur.description]
    rows = cur.fetchall()
    print(" | ".join(headers))
    for r in rows:
        print(" | ".join(str(v) for v in r))
    print()
    return rows


# ================= 拼图1：子查询 =================

# 标量子查询：里层返回"一个数"
avg_all = cur.execute("SELECT AVG(score) FROM scores").fetchone()[0]
print(f"### 全班平均分（标量子查询的里层）: {avg_all:.1f}\n")

# 外层拿这个数做比较：谁的平均分高于全班平均？
show("标量子查询：平均分高于全班平均的学生", """
    SELECT s.name, AVG(sc.score) AS avg_score
    FROM students s
    JOIN scores sc ON sc.student_id = s.id
    GROUP BY s.id, s.name
    HAVING AVG(sc.score) > (SELECT AVG(score) FROM scores)
""")

# 派生表：里层返回"一张临时表"，外层再筛选
show("派生表：先算每人平均分（临时表），再从中筛出 95 分以上", """
    SELECT * FROM (
        SELECT s.name, AVG(sc.score) AS avg_score
        FROM students s
        JOIN scores sc ON sc.student_id = s.id
        GROUP BY s.id, s.name
    )
    WHERE avg_score >= 95
    ORDER BY avg_score DESC
""")

# ================= 拼图2：索引 =================

plan_sql = "SELECT * FROM scores WHERE student_id = 5"

# 建索引前的查询计划
show("建索引前的查询计划", f"EXPLAIN QUERY PLAN {plan_sql}")

# 建索引：给 scores.student_id 这条"查询高频列"加目录
cur.execute("CREATE INDEX IF NOT EXISTS idx_scores_student_id ON scores(student_id)")
conn.commit()
print("### 已创建索引 idx_scores_student_id\n")

# 建索引后的查询计划
show("建索引后的查询计划", f"EXPLAIN QUERY PLAN {plan_sql}")

# 演示索引在联表查询中的价值
show("建索引后联表查询的计划", """
    EXPLAIN QUERY PLAN
    SELECT s.name, sc.score FROM scores sc
    JOIN students s ON s.id = sc.student_id
    WHERE sc.student_id = 5
""")

# 诚实的说明：当前只有几条数据，SQLite 优化器可能依然选择全表扫描
# （翻 4 行书比查目录还快）。索引的价值在千行万行时才显现。

conn.close()
