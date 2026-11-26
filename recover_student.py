# -*- coding: utf-8 -*-
"""
recover_student.py：从最新备份中把指定学生（含全部成绩）恢复到当前数据库。

用法：
    python recover_student.py 学生姓名

关键原则 —— 部分恢复：
    绝不能拿备份整库覆盖当前库（会把备份之后的所有新数据冲掉）。
    正确做法：只从备份读出这个人的数据和成绩，INSERT 进当前库，
    成绩的 student_id 要映射到新生成的 id。
"""

import os
import sqlite3

from backup_db import get_latest  # 复用备份脚本里"找最新备份"的逻辑

DB_FILE = "score.db"


def recover(name):
    latest = get_latest()
    if latest is None:
        print("没有任何备份，先运行 python backup_db.py")
        return False

    # 第一步：从备份读出这个人和他的成绩
    bak = sqlite3.connect(latest)
    row = bak.execute(
        "SELECT id FROM students WHERE name = ?", (name,)
    ).fetchone()
    if row is None:
        print(f"备份 {latest} 里没有 {name}，无法恢复")
        bak.close()
        return False
    scores = bak.execute(
        "SELECT score FROM scores WHERE student_id = ?", (row[0],)
    ).fetchall()
    bak.close()

    # 第二步：检查当前库是否已有同名（避免重复插入）
    conn = sqlite3.connect(DB_FILE)
    exists = conn.execute(
        "SELECT id FROM students WHERE name = ?", (name,)
    ).fetchone()
    if exists:
        print(f"当前库里已有 {name}（id={exists[0]}），为避免重复，取消恢复")
        conn.close()
        return False

    # 第三步：插入学生，拿到新 id，再把成绩逐条挂到新 id 上
    # （备份里的 student_id 指向备份世界的 id，不能照抄，要映射到当前库）
    cur = conn.execute("INSERT INTO students (name) VALUES (?)", (name,))
    new_id = cur.lastrowid
    for (score,) in scores:
        conn.execute(
            "INSERT INTO scores (student_id, score) VALUES (?, ?)",
            (new_id, score),
        )
    conn.commit()
    conn.close()
    print(f"恢复成功：{name} 已从 {latest} 救回（新 id={new_id}，{len(scores)} 条成绩）")
    return True


if __name__ == "__main__":
    if len(os.sys.argv) < 2:
        print("用法: python recover_student.py 学生姓名")
    else:
        recover(os.sys.argv[1])
