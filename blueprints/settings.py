# -*- coding: utf-8 -*-
"""设置蓝图：在线修改登录密码（契约见 REQUIREMENTS.md《密码可修改》）。

流程三步：验旧密码（401）→ 查新密码强度（400）→ 存新哈希（立即生效）。
settings 表 key-value 存哈希，库里永不落明文。新密码一律 bcrypt 加盐慢哈希
（安全加强包契约）；遗留 SHA-256 哈希由 check_password 兼容并透明升级。"""
from flask import Blueprint, jsonify, request

import db
from helpers import check_password, get_operator, hash_password

bp = Blueprint("settings", __name__)


@bp.route("/api/password", methods=["PUT"])
def api_change_password():
    """在线修改登录密码。请求体：{"current": "旧密码", "new": "新密码"}
    返回：200 成功（提示重新登录）/ 401 当前密码错 / 400 新密码不合法"""
    data = request.get_json(silent=True) or {}
    current = data.get("current") or ""
    new = (data.get("new") or "").strip()

    # 第一关：旧密码必须对——不然任何能打开页面的人都能改密码
    if not check_password(current):
        return jsonify({"error": "当前密码不正确"}), 401
    # 第二关：强度下限（≥8 位）。真实生产可再加复杂度规则
    if len(new) < 8:
        return jsonify({"error": "新密码至少需要 8 位"}), 400

    conn = db.get_conn()
    # UPSERT：键已存在（改过）就更新，不存在（首次改）就插入
    conn.execute("""
        INSERT INTO settings (key, value) VALUES ('admin_password', %s)
        ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
    """, (hash_password(new),))
    conn.commit()
    return jsonify({
        "message": f"密码已修改（操作人 {get_operator()}），请用新密码重新登录",
        "notice": "浏览器缓存了旧凭据，下一步请求会弹出登录框——输入新密码即可",
    })
