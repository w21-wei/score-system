# -*- coding: utf-8 -*-
"""
学生成绩管理系统 —— 第三阶段：SQLite 数据库版
知识点：sqlite3 模块、SQL 建表/插入/查询、主键/外键/唯一约束/CHECK 约束、
        ? 参数占位符（防 SQL 注入）、JOIN 联表、GROUP BY + AVG 聚合
"""

import sqlite3

DB_FILE = "score.db"


def get_conn():
    """建立数据库连接。
    sqlite3.connect() 能做什么：连接(没有则自动创建)一个数据库文件，
    返回的 conn 对象负责执行 SQL 和提交事务。
    """
    conn = sqlite3.connect(DB_FILE)
    # 让外键约束真正生效（SQLite 默认关闭，必须手动开启）
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn):
    """建表。IF NOT EXISTS 保证重复运行不报错。
    主键 id：每行的唯一编号，AUTOINCREMENT 自动递增
    UNIQUE：唯一约束，重复名字数据库直接拒绝
    REFERENCES：外键，声明 scores.student_id 必须是 students 里存在的 id
    CHECK：数据库层的兜底校验，即使代码写漏了检查也进不了脏数据
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT    NOT NULL UNIQUE,
            is_deleted INTEGER NOT NULL DEFAULT 0
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS scores (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            score      REAL    NOT NULL CHECK (score >= 0 AND score <= 100)
        )
    """)
    conn.commit()


def add_student(conn, name):
    """插入学生。注意：SQL 里的 ? 是参数占位符，绝不许用字符串拼接拼 SQL，
    否则会留下 SQL 注入漏洞（攻击者输入可变成 SQL 代码执行）。"""
    try:
        conn.execute("INSERT INTO students (name) VALUES (?)", (name,))
        conn.commit()  # 提交事务，数据才真正落盘
        print(f"已添加学生：{name}")
        return True
    except sqlite3.IntegrityError:
        # UNIQUE 约束被触发时数据库抛出的异常
        print(f"学生 {name} 已存在（数据库唯一约束拦截）")
        return False


def add_score(conn, name, score_str):
    """录入成绩：先按名字查到学生 id，再往 scores 表插一行。"""
    row = conn.execute(
        "SELECT id FROM students WHERE name = ?", (name,)
    ).fetchone()
    if row is None:
        print(f"找不到学生：{name}")
        return False
    student_id = row[0]

    try:
        score = float(score_str)
    except ValueError:
        print("成绩必须是数字！")
        return False
    if not (0 <= score <= 100):
        print("成绩必须在 0~100 之间！")
        return False

    try:
        conn.execute(
            "INSERT INTO scores (student_id, score) VALUES (?, ?)",
            (student_id, score),
        )
        conn.commit()  # 每次写操作后立即提交，不留悬空事务
        print(f"{name} 的新成绩：{score}")
        return True
    except sqlite3.IntegrityError:
        # CHECK 约束兜底：万一上面的 Python 校验被绕过，数据库也会拒绝
        print("数据库 CHECK 约束拒绝了这条成绩（0~100 之外）")
        return False


def show_all(conn):
    """联表聚合查询：学生 LEFT JOIN 成绩，按学生分组求平均。
    LEFT JOIN 保证还没成绩的学生也会出现在结果里。
    GROUP BY 把同一个学生的多行成绩合并成一行来做 AVG 聚合。
    CASE WHEN 在查询里直接生成及格标记，不用拉回 Python 再判断。
    """
    rows = conn.execute("""
        SELECT s.name,
               COUNT(sc.id)                       AS 门数,
               AVG(sc.score)                      AS 平均分,
               CASE
                   WHEN AVG(sc.score) IS NULL     THEN '暂无成绩'
                   WHEN AVG(sc.score) >= 60       THEN '及格'
                   ELSE                                '不及格'
               END                                AS 状态
        FROM students s
        LEFT JOIN scores sc ON sc.student_id = s.id
        GROUP BY s.id, s.name
        ORDER BY s.name
    """).fetchall()

    if not rows:
        print("还没有任何学生。")
        return
    print("-" * 46)
    for name, count, avg, status in rows:
        if avg is None:  # 没有成绩的学生 AVG 结果是 NULL
            print(f"{name}：暂无成绩")
        else:
            print(f"{name}：{count} 门课，平均分={avg:.1f}（{status}）")
    print("-" * 46)


def query_good_students(conn, min_avg):
    """演示 WHERE / HAVING 的条件查询：筛出平均分达标的努力学生。
    HAVING 是专门给聚合结果(如 AVG)加过滤条件的语法。
    """
    rows = conn.execute("""
        SELECT s.name, AVG(sc.score) AS avg_score
        FROM students s
        JOIN scores sc ON sc.student_id = s.id
        GROUP BY s.id, s.name
        HAVING AVG(sc.score) >= ?
        ORDER BY avg_score DESC
    """, (min_avg,)).fetchall()

    if not rows:
        print(f"没有平均分 ≥ {min_avg} 的学生。")
        return
    print(f"--- 平均分 ≥ {min_avg} 的学生 ---")
    for name, avg in rows:
        print(f"{name}：平均分={avg:.1f}")


def delete_student(conn, name):
    """删除学生及其全部成绩。
    顺序铁律：先删子表(scores)，再删父表(students)，
    否则外键约束抛 IntegrityError。
    两条 DELETE 在同一事务里，一条失败整体回滚。
    """
    row = conn.execute(
        "SELECT id FROM students WHERE name = ?", (name,)
    ).fetchone()
    if row is None:
        print(f"找不到学生：{name}")
        return False
    student_id = row[0]
    try:
        conn.execute("DELETE FROM scores WHERE student_id = ?", (student_id,))
        conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
        conn.commit()
        print(f"已删除学生 {name} 及其全部成绩")
        return True
    except sqlite3.IntegrityError as e:
        conn.rollback()  # 半吊子状态不允许存在
        print(f"删除失败，已回滚：{e}")
        return False


def main():
    conn = get_conn()
    init_db(conn)
    print(f"已连接数据库 {DB_FILE}（数据自动持久化，无需手动保存）")

    while True:
        print("\n===== 学生成绩管理系统（SQLite 版）=====")
        print("1. 添加学生")
        print("2. 录入成绩")
        print("3. 查看全部（SQL 联表聚合）")
        print("4. 查询平均分达标的学生（HAVING）")
        print("5. 删除学生")
        print("0. 退出")
        choice = input("请选择：").strip()

        if choice == "1":
            name = input("请输入学生姓名：").strip()
            if name:
                add_student(conn, name)
        elif choice == "2":
            name = input("请输入学生姓名：").strip()
            score = input("请输入成绩（0~100）：").strip()
            add_score(conn, name, score)
        elif choice == "3":
            show_all(conn)
        elif choice == "4":
            line = input("请输入平均分下限：").strip()
            try:
                query_good_students(conn, float(line))
            except ValueError:
                print("请输入数字！")
        elif choice == "5":
            name = input("请输入要删除的学生姓名：").strip()
            if name:
                delete_student(conn, name)
        elif choice == "0":
            conn.close()  # 关闭连接，释放数据库文件
            print("再见！")
            break
        else:
            print("无效选项，请重新输入。")


if __name__ == "__main__":
    main()
