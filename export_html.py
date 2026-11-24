# -*- coding: utf-8 -*-
"""
export_html.py：从 SQLite 读数据，生成 web/data.js 供前端使用。
数据库一改 → 重跑本脚本 → 网页数据全同步。
数据流：SQLite → Python → data.js → 浏览器 → app.js 渲染
"""

import json
import sqlite3

conn = sqlite3.connect("score.db")
cur = conn.cursor()

# 读学生数据：LEFT JOIN 保证没成绩的学生也在，CASE WHEN 生成状态
rows = cur.execute("""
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

students = []
for name, count, avg, status in rows:
    status_text = {"pass": "及格", "fail": "不及格", "none": "暂无成绩"}[status]
    students.append({
        "name": name,
        "count": count,
        "avg": avg,          # None 或数字，JSON 里变成 null 或数字
        "status": status,
        "statusText": status_text,
    })

# 全班统计：总人数、最高平均分、全班平均分（None 不参与计算）
avg_list = [s["avg"] for s in students if s["avg"] is not None]
class_stats = {
    "total": len(students),
    "maxAvg": max(avg_list) if avg_list else None,
    "avg": round(sum(avg_list) / len(avg_list), 1) if avg_list else None,
}
conn.close()

# json.dumps：Python 结构 → JSON 文字；ensure_ascii=False 保持中文原样
data_js = (
    "// 本文件由 export_html.py 自动生成，手改会被下次生成覆盖\n"
    "const students = "
    + json.dumps(students, ensure_ascii=False, indent=2)
    + ";\n\nconst classStats = "
    + json.dumps(class_stats, ensure_ascii=False)
    + ";\n"
)

with open("web/data.js", "w", encoding="utf-8") as f:
    f.write(data_js)

print(f"已生成 web/data.js：{class_stats['total']} 名学生，"
      f"全班平均 {class_stats['avg']}")
