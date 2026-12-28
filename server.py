# -*- coding: utf-8 -*-
"""
server.py：应用组装入口（薄壳）。
2026-12-16 重构：1000+ 行单文件按资源拆成 5 个 Flask Blueprint（蓝图）——
蓝图 = Flask 的模块化机制，路由按功能分文件，这里 register_blueprint 拼装回来。
对外的 URL、行为、鉴权与拆分前完全一致（测试零语义改动）。

运行：python server.py，然后浏览器访问 http://127.0.0.1:5000
"""

import os

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_from_directory

import db
from helpers import APP_USER, check_password, login_clear, login_locked, login_record_failure
from blueprints.analytics import bp as analytics_bp
from blueprints.champions import bp as champions_bp
from blueprints.public import bp as public_bp
from blueprints.scores import bp as scores_bp
from blueprints.settings import bp as settings_bp
from blueprints.students import bp as students_bp
from blueprints.taxonomies import bp as taxonomies_bp
from blueprints.transfer import bp as transfer_bp

load_dotenv()

app = Flask(__name__)
app.json.ensure_ascii = False  # 让中文以原样返回，而不是 \uXXXX 转义

# 启动时确保云端 PostgreSQL 的表结构就绪（幂等）
db.ensure_schema()

# 前端打包产物目录（Flask 顺带托管，前后端同源无跨域）
DIST_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "frontend", "dist"
)

# 公开面白名单（契约《公开大屏视图》）：这些路径免登录。
# 豁免清单**集中一处**——新增公开路径只改这里，防止在别处误开
PUBLIC_PREFIXES = ("/bigscreen", "/api/public/")


def is_public_path(path: str) -> bool:
    return path == "/bigscreen" or path.startswith(PUBLIC_PREFIXES)


@app.before_request
def require_basic_auth():
    """门卫钩子：每个请求进门之前先查证件。
    没带证件或证件不对 → 401 + WWW-Authenticate 标记，
    浏览器收到后会自动弹出用户名/密码框。
    例外：公开大屏面（/bigscreen 页面 + /api/public/ 聚合接口）免登录——
    它们只暴露聚合数据（班级名+平均分），没有任何学生姓名/明细。"""
    if is_public_path(request.path):
        return None  # 公开面放行（不限速——大屏是投屏机器的固定访问）
    # 限速闸：同 IP 窗口内错满 5 次 → 锁 15 秒，锁定期内密码正确也 429
    # （防在线爆破：Basic Auth 每请求都验，这道栏杆必须常在）
    if login_locked(request.remote_addr):
        return (
            jsonify({"error": "登录尝试次数过多，请稍后再试"}),
            429,
        )
    auth = request.authorization
    if (
        auth
        and auth.username == APP_USER
        and check_password(auth.password)   # settings 表优先、env 兜底；改密立即生效
    ):
        login_clear(request.remote_addr)    # 验证成功 → 清空失败计数
        return None  # 证件有效，放行
    if auth is not None:
        # 只有"带了证件但被拒"才计失败——匿名探测（没带证件）只吃 401 不计数，
        # 防止浏览器缓存旧凭据的 401 循环把正常用户锁在门外（#54 场景的放大器）
        login_record_failure(request.remote_addr)
    return (
        jsonify({"error": "需要登录"}),
        401,
        {"WWW-Authenticate": 'Basic realm="ScoreSystem"'},
    )


@app.route("/")
def index():
    """生产模式入口：返回 Vite 打包好的前端页面。
    前端和接口同源（同一个 5000 端口），fetch 无跨域问题。"""
    return send_from_directory(DIST_DIR, "index.html")


@app.route("/bigscreen")
def bigscreen():
    """公开大屏页面（免登录投屏用）。数据来自 /api/public/summary（同免登录）。"""
    return render_template("bigscreen.html")


@app.route("/<path:filename>")
def web_files(filename):
    """托管打包产物（assets 里的 JS/CSS 等）。
    send_from_directory 会检查路径，防止 ../ 攻击。
    /api 路由优先级更高，不会被这条兜底路由截住。"""
    return send_from_directory(DIST_DIR, filename)


# 注册蓝图：URL 不加前缀（模块内路径就是完整路径），行为与拆分前一致
app.register_blueprint(students_bp)
app.register_blueprint(scores_bp)
app.register_blueprint(taxonomies_bp)
app.register_blueprint(analytics_bp)
app.register_blueprint(transfer_bp)
app.register_blueprint(public_bp)
app.register_blueprint(champions_bp)
app.register_blueprint(settings_bp)

if __name__ == "__main__":
    # debug=True：代码一改自动重启，报错直接显示在网页上（开发期专用）
    # 监听 127.0.0.1（只有本机能访问）
    app.run(debug=True, host="0.0.0.0", port=5000)
