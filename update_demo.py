# -*- coding: utf-8 -*-
"""
UPDATE 与事务演示：
第一幕：带 WHERE 的正常修改（commit 永久生效）
第二幕：忘写 WHERE 的灾难（rollback 后悔药救回）
"""

import sqlite3

conn = sqlite3.connect("score.db")
cur = conn.cursor()


def show_scores(title):
    print(f"--- {title} ---")
    rows = cur.execute("""
        SELECT s.name, sc.score
        FROM students s LEFT JOIN scores sc ON sc.student_id = s.id
        ORDER BY s.name
    """).fetchall()
    for name, score in rows:
        print(f"{name} | {score}")
    print()


# ========== 第一幕：正常的 UPDATE（带 WHERE）==========
cur.execute("SELECT id FROM students WHERE name = ?", ("李四",))
sid = cur.fetchone()[0]
cur.execute("UPDATE scores SET score = ? WHERE student_id = ?", (55, sid))
conn.commit()  # 永久落盘，此后 rollback 也救不回
show_scores("第一幕：李四 40 → 55（带 WHERE，已 commit）")

# ========== 第二幕：忘写 WHERE 的灾难 ==========
cur.execute("UPDATE scores SET score = 0")  # 危险！没有 WHERE，扫射全表
show_scores("第二幕：忘写 WHERE，全表被清 0（尚未 commit）")

conn.rollback()  # 后悔药：撤销本次事务的所有改动
show_scores("第二幕：rollback 之后，全部恢复（李四还是 55）")

conn.close()
