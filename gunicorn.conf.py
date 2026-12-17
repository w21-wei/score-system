# -*- coding: utf-8 -*-
"""gunicorn 生产配置（Linux 服务器用：gunicorn -c gunicorn.conf.py wsgi:application）。

要点：
- workers：CPU 核数 × 2 + 1 的经典公式；这个小系统 2 个 worker 足够，
  每个 worker 独立持数据库连接池，太多反而把 Neon 免费额度占满
- timeout：Neon 跨境网络偶尔慢，120 秒兜底防"慢请求被掐"
- 不开 reload：热重载是开发期专属（debug 服务器特性），生产改代码要重启服务
"""

bind = "0.0.0.0:8000"
workers = 2
timeout = 120
accesslog = "-"
errorlog = "-"
