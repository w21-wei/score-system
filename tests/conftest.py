# -*- coding: utf-8 -*-
"""共享测试设施（pytest 自动加载，所有测试文件可直接用）。

提速核心（2026-12-10）：整个测试会话只重建一次数据库（session 作用域），
每个测试只做一次清表（1 次往返）——
原来的"每个测试 DROP+CREATE 整套 schema"要 6+ 次往返，55 个测试全是浪费。

双后端（2026-12-24）：PG 走独立 schema，SQLite 走临时文件库。
测试文件零改动——fixture 名 test_schema 保留，清表函数内部分支。"""

import os
import tempfile

import pytest


# 双后端开关：TEST_BACKEND=sqlite 时强制走 SQLite。
# 必须在 import db 之前动手——db.py 一被 import 就读 DATABASE_URL 定终身。
# 手法：预置一个"空值"环境变量，dotenv 的 load_dotenv(override=False)
# 看到键已存在就不会再从 .env 加载云库连接串，db.BACKEND 于是落到 sqlite。
if os.environ.get("TEST_BACKEND") == "sqlite":
    os.environ["DATABASE_URL"] = ""

import db  # noqa: E402  (必须在 TEST_BACKEND 预置之后导入)


@pytest.fixture(scope="session")
def test_schema():
    """整场测试共用一个独立数据库：
    PG = 独立 schema（CI 里名字带运行编号，跨分支并行也安全）；
    SQLite = 临时文件库（不碰项目目录里可能存在的真实 score.db）。
    fixture 名保留 test_schema 不改——22 个测试文件一行都不用动。"""
    if db.BACKEND == "sqlite":
        fd, path = tempfile.mkstemp(suffix=".db", prefix="score_test_")
        os.close(fd)  # 只要路径当文件名，句柄立刻还给系统
        old_path = db.SQLITE_PATH
        db.SQLITE_PATH = path
        db.reset_cache()               # 旧连接指向老路径，丢弃
        db.ensure_schema()
        yield path
        db.SQLITE_PATH = old_path      # 会话结束还原，不污染其他环境
        db.reset_cache()
        try:
            os.remove(path)            # 临时库用完即焚
        except OSError:
            pass
        return
    # —— 以下 PG 分支，原样保留 ——
    schema = os.environ.get("CI_SCHEMA", "score_test")
    old_path = db.SEARCH_PATH
    db.SEARCH_PATH = schema
    db.reset_cache()               # 旧连接不带新 search_path，丢弃
    setup = db.get_conn()
    setup.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
    setup.execute(f"CREATE SCHEMA {schema}")
    setup.commit()
    db.ensure_schema()
    yield schema
    db.SEARCH_PATH = old_path      # 会话结束还原，不污染其他环境
    db.reset_cache()


def clean_tables():
    """清空全部业务表并重置自增 id（一次往返）。各文件的 client fixture 调用。
    subjects 也被清，所以补种默认科目"综合"（录分接口不传科目时要查它）。
    顺带重置登录限速与验证缓存（测试同 IP，不重置会互相污染）。"""
    import helpers

    helpers.login_reset()
    helpers._verify_cache.clear()
    conn = db.get_conn()
    if db.BACKEND == "sqlite":
        # SQLite 没有 TRUNCATE，用 DELETE 逐表清。顺序讲究：
        # 外键开着（ensure_schema 里 PRAGMA foreign_keys=ON），
        # 必须先删子表再删父表（scores→students→classes）
        for table in ("scores", "students", "classes", "subjects",
                      "score_history", "settings"):
            conn.execute(f"DELETE FROM {table}")
        # 重置自增：对齐 PG 的 RESTART IDENTITY——老测试断言
        # "综合科目 id 恒为 1" 依赖这个语义。sqlite_sequence 表要等
        # 第一次自增插入后才诞生，没有就说明无需重置
        seq = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
            " AND name='sqlite_sequence'"
        ).fetchone()
        if seq:
            conn.execute("DELETE FROM sqlite_sequence")
        conn.commit()
        conn.execute("INSERT INTO subjects (name) VALUES ('综合')")
        conn.commit()
        return
    conn.execute(
        "TRUNCATE students, scores, score_history, classes, subjects, settings RESTART IDENTITY CASCADE"
    )
    conn.execute("INSERT INTO subjects (name) VALUES ('综合')")
    conn.commit()


def seed_students():
    """播种基础数据：种子甲(80分，综合科) / 种子乙(无分)。"""
    conn = db.get_conn()
    conn.execute("INSERT INTO students (name) VALUES ('种子甲'), ('种子乙')")
    conn.execute(
        "INSERT INTO scores (student_id, score, subject_id)"
        " SELECT id, 80, (SELECT id FROM subjects WHERE name = '综合')"
        " FROM students WHERE name = '种子甲'"
    )
    conn.commit()
