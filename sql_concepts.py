# -*- coding: utf-8 -*-
"""
SQL 概念实测脚本：WHERE / JOIN / GROUP BY / AVG / HAVING
每一步只多讲一个概念，运行后对照输出理解。
"""

import sqlite3

conn = sqlite3.connect("score.db")
conn.execute("PRAGMA foreign_keys = ON")
cur = conn.cursor()

# ---------- 第 0 步：造演示数据（可重复运行） ----------
demo = {"张三": [85, 95], "李四": [40]}
for name, scores in demo.items():
    # INSERT OR IGNORE：重名时跳过而不报错（幂等）
    cur.execute("INSERT OR IGNORE INTO students (name) VALUES (?)", (name,))
    cur.execute("SELECT id FROM students WHERE name = ?", (name,))
    sid = cur.fetchone()[0]
    # 该学生还没有成绩才插入，避免重复运行时成绩翻倍
    cur.execute("SELECT COUNT(*) FROM scores WHERE student_id = ?", (sid,))
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO scores (student_id, score) VALUES (?, ?)",
            [(sid, s) for s in scores],
        )
conn.commit()
print("演示数据就绪：张三[85,95]，李四[40]（外加已有的王五）\n")


def show(title, sql, params=()):
    print(f"### {title}")
    print(f"SQL: {' '.join(sql.split())}")
    cur.execute(sql, params)
    headers = [d[0] for d in cur.description]
    rows = cur.fetchall()
    print(" | ".join(headers))
    for r in rows:
        print(" | ".join(str(v) for v in r))
    print()


# ---------- 概念 1：JOIN 拼表 ----------
show("概念1 JOIN：成绩表(student_id) 拼上 学生表(name)，变成宽表", """
    SELECT s.name, sc.score
    FROM scores sc
    JOIN students s ON s.id = sc.student_id
""")

# ---------- 概念 2：WHERE 挑行 ----------
show("概念2 WHERE：先挑行，score<60 的行被扔掉（李四的40消失）", """
    SELECT s.name, sc.score
    FROM scores sc
    JOIN students s ON s.id = sc.student_id
    WHERE sc.score >= 60
""")

# ---------- 概念 3：GROUP BY 分组 + 概念 4：AVG 压值 ----------
show("概念3+4 GROUP BY 分组后 AVG 把每组多个成绩压成一行一个平均分", """
    SELECT s.name, COUNT(sc.id) AS 门数, AVG(sc.score) AS 平均分
    FROM scores sc
    JOIN students s ON s.id = sc.student_id
    GROUP BY s.id, s.name
""")

# ---------- 概念 5：HAVING 挑组 ----------
show("概念5 HAVING：分组算完平均分后，再把平均分<60的整组扔掉", """
    SELECT s.name, AVG(sc.score) AS 平均分
    FROM scores sc
    JOIN students s ON s.id = sc.student_id
    GROUP BY s.id, s.name
    HAVING AVG(sc.score) >= 60
""")

conn.close()
