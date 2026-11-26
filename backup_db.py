# -*- coding: utf-8 -*-
"""
backup_db.py：数据库备份与恢复
用法：
    python backup_db.py            备份一次（保留最近 10 份，自动清理更老的）
    python backup_db.py restore    恢复演练：把最新备份恢复成 restored_test.db 并验证
"""

import os
import shutil
import sqlite3
from datetime import datetime

DB_FILE = "score.db"
BACKUP_DIR = "backups"
KEEP = 10  # 保留最近几份备份


def backup():
    """做一次一致性快照。
    关键：不用 shutil.copy 直接复制文件——服务器正在写入时复制，
    可能拿到"半截"损坏状态。sqlite3 的 backup API 由数据库引擎
    保证快照完整一致。"""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(BACKUP_DIR, f"score-{ts}.db")

    src = sqlite3.connect(DB_FILE)
    dst = sqlite3.connect(dest)
    with dst:
        src.backup(dst)  # 官方在线备份 API
    dst.close()
    src.close()
    print(f"已备份: {dest}（{os.path.getsize(dest)} 字节）")
    return dest


def cleanup(keep=KEEP):
    """保留最近 keep 份，清理更老的。文件名含时间戳，排序即时间排序。"""
    files = sorted(
        f for f in os.listdir(BACKUP_DIR)
        if f.startswith("score-") and f.endswith(".db")
    )
    for old in files[:-keep]:
        os.remove(os.path.join(BACKUP_DIR, old))
        print(f"清理过期备份: {old}")


def get_latest():
    """找最新的那份备份"""
    files = sorted(
        f for f in os.listdir(BACKUP_DIR)
        if f.startswith("score-") and f.endswith(".db")
    )
    return os.path.join(BACKUP_DIR, files[-1]) if files else None


def restore_drill():
    """恢复演练：把最新备份恢复成独立文件，验证里面的数据可读。
    演练不碰真实 score.db —— 恢复能力必须被验证，而不是想当然。"""
    latest = get_latest()
    if latest is None:
        print("还没有任何备份，先运行 python backup_db.py")
        return
    target = "restored_test.db"
    shutil.copy2(latest, target)

    conn = sqlite3.connect(target)
    students = conn.execute(
        "SELECT name FROM students WHERE is_deleted = 0"
    ).fetchall()
    scores = conn.execute("SELECT COUNT(*) FROM scores").fetchone()[0]
    conn.close()

    print(f"恢复演练成功：{latest} → {target}")
    print(f"  备份里有 {len(students)} 名在读学生：{[s[0] for s in students]}")
    print(f"  共 {scores} 条成绩记录")
    print("验证完毕，清理演练文件")
    os.remove(target)


if __name__ == "__main__":
    if len(os.sys.argv) > 1 and os.sys.argv[1] == "restore":
        restore_drill()
    else:
        backup()
        cleanup()
