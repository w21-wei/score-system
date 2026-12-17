# -*- coding: utf-8 -*-
"""
wsgi.py：生产环境通用入口。

WSGI 服务器（gunicorn / waitress / mod_wsgi / PythonAnywhere 等）
不执行 server.py 的 app.run()，而是导入这里的 application 对象。

本地启动方式见 DEPLOY.md；开发期仍然 `python server.py`（debug 热重载）。
"""

import os
import sys

# 让脚本在任何工作目录/部署布局下都能找到同目录的模块（server/helpers/blueprints/db）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from server import app as application  # noqa: E402

# PythonAnywhere 等平台兼容：有些平台要的是 app 这个名字
app = application
