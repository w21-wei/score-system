# -*- coding: utf-8 -*-
"""
SQL 练习脚本 01：第一条 SELECT 查询
目标：绕开主程序菜单，直接用 SQL 和数据库对话，看清数据长什么样。
"""

import sqlite3

conn = sqlite3.connect("score.db")
cur = conn.cursor()  # 游标：负责真正执行 SQL 的"操作手"


def print_table(title, rows, cursor):
    """一个通用的小工具：把任意查询结果打印成带表头的表格。
    cursor.description 里存着本次查询的列名，一劳永逸。"""
    print(f"\n=== {title} ===")
    headers = [d[0] for d in cursor.description]
    print(" | ".join(headers))
    print("-" * 30)
    for row in rows:
        print(" | ".join(str(v) for v in row))


# 查询 1：学生表全部数据（* 表示"所有列"）
cur.execute("SELECT * FROM students")
print_table("students 表全部数据", cur.fetchall(), cur)

# 查询 2：成绩表全部数据
cur.execute("SELECT * FROM scores")
print_table("scores 表全部数据", cur.fetchall(), cur)

conn.close()
