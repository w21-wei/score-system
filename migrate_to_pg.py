# -*- coding: utf-8 -*-
"""一次性迁移脚本：SQLite（score.db）→ PostgreSQL（Neon）。
保留原 id（identity 列用 BY DEFAULT 定义，允许显式插入），
迁移后校准序列，避免新插入时 id 冲突。"""

import sqlite3

import db

print("读取 SQLite ...")
sq = sqlite3.connect("score.db")
students = sq.execute(
    "SELECT id, name, is_deleted FROM students ORDER BY id"
).fetchall()
scores = sq.execute(
    "SELECT id, student_id, score FROM scores ORDER BY id"
).fetchall()
# 新旧 schema 兼容：老库可能没有 operator 列（服务未在列添加后运行过）
hist_cols = [r[1] for r in sq.execute("PRAGMA table_info(score_history)")]
if "operator" in hist_cols:
    history = sq.execute("""
        SELECT student_name, action, old_value, new_value, operator, changed_at
        FROM score_history ORDER BY id
    """).fetchall()
else:
    print("  （老 schema：无 operator 列，以 NULL 迁移）")
    history = [
        (n, a, o, nw, None, t)
        for (n, a, o, nw, t) in sq.execute("""
            SELECT student_name, action, old_value, new_value, changed_at
            FROM score_history ORDER BY id
        """).fetchall()
    ]
print(f"  学生 {len(students)} / 成绩 {len(scores)} / 审计 {len(history)}")

print("建表（Neon）...")
db.ensure_schema()

print("迁移数据 ...")
pg = db.get_conn()
cur = pg.cursor()
for sid, name, deleted in students:
    cur.execute(
        "INSERT INTO students (id, name, is_deleted) VALUES (%s, %s, %s)",
        (sid, name, deleted),
    )
for sid, student_id, score in scores:
    cur.execute(
        "INSERT INTO scores (id, student_id, score) VALUES (%s, %s, %s)",
        (sid, student_id, score),
    )
for name, action, old, new, operator, changed_at in history:
    cur.execute(
        "INSERT INTO score_history (student_name, action, old_value, new_value, operator, changed_at)"
        " VALUES (%s, %s, %s, %s, %s, %s)",
        (name, action, old, new, operator, changed_at),
    )
pg.commit()

print("校准 id 序列 ...")
for table in ("students", "scores", "score_history"):
    cur.execute(
        f"SELECT setval(pg_get_serial_sequence('{table}', 'id'),"
        f" COALESCE((SELECT MAX(id) FROM {table}), 1))"
    )
pg.commit()

print("验证 ...")
cur.execute("SELECT COUNT(*) FROM students")
print(f"  PG 学生数: {cur.fetchone()[0]}")
cur.execute("SELECT COUNT(*) FROM scores")
print(f"  PG 成绩数: {cur.fetchone()[0]}")
cur.execute("SELECT COUNT(*) FROM score_history")
print(f"  PG 审计数: {cur.fetchone()[0]}")
pg.close()
print("迁移完成！")
