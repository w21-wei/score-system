# -*- coding: utf-8 -*-
"""
server.py：Flask 后端接口（第一小步：只读接口）
GET /api/students  →  返回全部学生（含统计）的 JSON
GET /api/stats     →  返回全班统计（人数/最高分/平均分）

运行：python server.py，然后浏览器访问 http://127.0.0.1:5000/api/students
"""

from flask import Flask, jsonify, send_from_directory
import os

app = Flask(__name__)
app.json.ensure_ascii = False  # 让中文以原样返回，而不是 \uXXXX 转义

DB_FILE = "score.db"
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


@app.route("/")
def index():
    """访问 http://127.0.0.1:5000/ 时返回网页本体。
    网页和数据同一个来源（同源），fetch 才不会被浏览器拦截。"""
    return send_from_directory(WEB_DIR, "index.html")


@app.route("/<path:filename>")
def web_files(filename):
    """托管网页需要的其他文件：style.css / app.js / vue.global.js。
    send_from_directory 会检查路径，防止 ../ 攻击。"""
    return send_from_directory(WEB_DIR, filename)


def query_students():
    """从 SQLite 读学生数据（复用项目里已验证过的 SQL）。
    LEFT JOIN 保证没成绩的学生也在；CASE WHEN 生成状态标记。"""
    conn = sqlite3.connect(DB_FILE)
    rows = conn.execute("""
        SELECT s.name,
               COUNT(sc.id),
               AVG(sc.score),
               CASE
                   WHEN AVG(sc.score) IS NULL THEN 'none'
                   WHEN AVG(sc.score) >= 60   THEN 'pass'
                   ELSE                            'fail'
               END
        FROM students s
        LEFT JOIN scores sc ON sc.student_id = s.id
        GROUP BY s.id, s.name
        ORDER BY s.name
    """).fetchall()
    conn.close()

    label = {"pass": "及格", "fail": "不及格", "none": "暂无成绩"}
    return [
        {
            "name": name,
            "count": count,
            "avg": avg,
            "status": status,
            "statusText": label[status],
        }
        for name, count, avg, status in rows
    ]


def query_stats(students):
    """全班统计：总人数、最高平均分、全班平均分（None 不参与计算）"""
    avgs = [s["avg"] for s in students if s["avg"] is not None]
    return {
        "total": len(students),
        "maxAvg": max(avgs) if avgs else None,
        "avg": round(sum(avgs) / len(avgs), 1) if avgs else None,
    }


@app.route("/api/students")
def api_students():
    # jsonify：Python 结构 → HTTP JSON 响应（自带 Content-Type 头）
    return jsonify(query_students())


@app.route("/api/stats")
def api_stats():
    return jsonify(query_stats(query_students()))


if __name__ == "__main__":
    # debug=True：代码一改自动重启，报错直接显示在网页上（开发期专用）
    # 监听 127.0.0.1（只有本机能访问）
    app.run(debug=True, port=5000)
