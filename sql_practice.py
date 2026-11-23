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

# 查询 3：WHERE 精确匹配 —— 按名字找学生
# ? 占位符传参：值和 SQL 分离，杜绝注入风险
cur.execute("SELECT * FROM students WHERE name = ?", ("王五",))
print_table("WHERE：名字叫 王五 的学生", cur.fetchall(), cur)

# 查询 4：WHERE 数值过滤 + JOIN 联表 —— 查 80 分以上的是谁
# JOIN 把 scores 表的 student_id 对回 students 表的 id，成绩旁就能带上姓名
cur.execute("""
    SELECT s.name, sc.score
    FROM scores sc
    JOIN students s ON s.id = sc.student_id
    WHERE sc.score >= 80
""")
print_table("WHERE：80 分以上的成绩（联表带姓名）", cur.fetchall(), cur)

# 查询 5：WHERE 查不存在的数据 —— fetchone 返回 None 的现场演示
cur.execute("SELECT * FROM students WHERE name = ?", ("不存在的人",))
row = cur.fetchone()
print(f"\n=== fetchone 演示 ===")
print(f"查询'不存在的人'的结果：{row}（None 表示没查到，代码里要用 if row is None 防御）")

conn.close()
