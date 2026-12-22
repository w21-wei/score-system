# -*- coding: utf-8 -*-
"""公开大屏蓝图：免登录的只读聚合数据（教室投屏用）。

安全边界（契约《公开大屏视图》）：
- 只暴露聚合数据（班级名 + 平均分），**无任何学生姓名/明细**
- 与登录面共用 helpers 里的同一份查询函数——大屏和登录页数据同源
- 路径白名单豁免见 server.py 的门卫钩子（集中一处，防误开）"""

from flask import Blueprint, jsonify

from helpers import (query_class_stats, query_distribution, query_heatmap,
                     query_subject_stats)

bp = Blueprint("public", __name__)


@bp.route("/api/public/summary")
def api_public_summary():
    """大屏数据：班级排名 + 热力图 + 各科排行 + 分数段分布（纯聚合，无学生明细）。
    故意不返回 students 列表——公开面上每一个字段都必须是"可以贴墙上"的。"""
    return jsonify({
        "classes": query_class_stats(),
        "heatmap": query_heatmap(),
        "subjects": query_subject_stats(),
        "bands": query_distribution()["bands"],
    })
