# -*- coding: utf-8 -*-
"""共享测试设施（pytest 自动加载，所有测试文件可直接用）。

提速核心（2026-12-10）：整个测试会话只重建一次 schema（session 作用域），
每个测试只做一次 TRUNCATE 清数据（1 次网络往返）——
原来的"每个测试 DROP+CREATE 整套 schema"要 6+ 次往返，55 个测试全是浪费。"""

import os

import pytest

import db


@pytest.fixture(scope="session")
def test_schema():
    """整场测试共用一个独立 schema（CI 里名字带运行编号，跨分支并行也安全）。"""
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
    """清空全部业务表并重置自增 id（一次网络往返）。各文件的 client fixture 调用。
    subjects 也被清，所以补种默认科目"综合"（录分接口不传科目时要查它）。"""
    conn = db.get_conn()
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
