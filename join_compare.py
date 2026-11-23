# -*- coding: utf-8 -*-
"""
JOIN 对比演示：INNER JOIN vs LEFT JOIN
前提：赵六在 students 表里，但 scores 表里没有他的任何行。
"""

import sqlite3

conn = sqlite3.connect("score.db")
conn.execute("PRAGMA foreign_keys = ON")

# 幂等插入：赵六（只有名字，没有成绩）
conn.execute("INSERT OR IGNORE INTO students (name) VALUES (?)", ("赵六",))
conn.commit()

print("=== INNER JOIN：赵六消失（他没成绩行可配对）===")
cur = conn.execute("""
    SELECT s.name, sc.score
    FROM students s
    JOIN scores sc ON sc.student_id = s.id
""")
for name, score in cur.fetchall():
    print(f"{name} | {score}")

print("\n=== LEFT JOIN：赵六还在，score 列是 None(NULL) ===")
cur = conn.execute("""
    SELECT s.name, sc.score
    FROM students s
    LEFT JOIN scores sc ON sc.student_id = s.id
""")
for name, score in cur.fetchall():
    print(f"{name} | {score}")

conn.close()
