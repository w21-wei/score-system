# -*- coding: utf-8 -*-
"""
wsgi.py：PythonAnywhere 云端启动入口（部署时把"你的用户名"替换成注册用户名）。
平台不执行 server.py 的 app.run()，而是导入这里的 application 对象。
"""

import sys

path = '/home/gl123/score-system'  # ← 部署时替换成你的注册用户名
if path not in sys.path:
    sys.path.insert(0, path)

from server import app as application  # noqa: E402
