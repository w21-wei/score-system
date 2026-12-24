# 生产部署指南（score-system）

> 开发期用 `python server.py`（Flask 内置 debug 服务器，代码一改自动重启）。
> **生产环境禁止 debug 服务器**：单线程、无进程管理、报错页会泄漏代码。
> 本文档给出真实的 WSGI 生产启动方式。

## 0. 准备

```bash
git clone https://github.com/w21-wei/score-system.git
cd score-system
python -m venv .venv
# Linux:  source .venv/bin/activate     Windows: .venv\Scripts\activate
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..   # 前端打包（Flask 托管 dist）
```

环境变量（`.env` 或系统环境，密钥不进代码）：

| 变量 | 说明 | 示例 |
|------|------|------|
| `DATABASE_URL` | PostgreSQL 连接串（不配则回退本地 SQLite） | `postgresql://user:pass@host/db?sslmode=require` |
| `APP_USER` | 登录用户名（默认 admin） | `admin` |
| `APP_PASSWORD` | 登录密码（默认 changeme2026，**生产必须改**） | `强密码` |

> **SQLite 部署路径的回归保障**：后端测试套件双后端感知——
> `TEST_BACKEND=sqlite python -m pytest tests/` 可在不连 PG 的情况下
> 全量验证 SQLite 模式（约 4 秒，临时文件库不碰生产数据）。
> 打算不配 `DATABASE_URL` 用 SQLite 部署的，部署前先跑一遍这条。

## 1. Linux 服务器（gunicorn + systemd）

```bash
pip install gunicorn
gunicorn -c gunicorn.conf.py wsgi:application
# 监听 0.0.0.0:8000，2 个 worker，日志打到 stdout
```

开机自启 + 崩溃自动拉起（`/etc/systemd/system/score-system.service`）：

```ini
[Unit]
Description=score-system (gunicorn)
After=network.target

[Service]
User=www-data
WorkingDirectory=/opt/score-system
EnvironmentFile=/opt/score-system/.env
ExecStart=/opt/score-system/.venv/bin/gunicorn -c gunicorn.conf.py wsgi:application
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now score-system
sudo systemctl status score-system     # 确认 active (running)
```

正式对外时建议前面再挡一层 Nginx（HTTPS 终结 + 静态缓存），gunicorn 只听内网。

## 2. Windows 本机/内网（waitress）

gunicorn 在 Windows 上跑不起来（依赖 fork），用 waitress：

```bash
pip install waitress
waitress-serve --host=0.0.0.0 --port=8000 --threads=4 wsgi:application
```

## 3. 云平台（PaaS）

`wsgi.py` 暴露 `application`/`app` 两个名字，兼容常见平台的约定：

- **PythonAnywhere**：Web tab 里 Source 指向 `wsgi.py`（新版已去掉硬编码家目录）
- **Render/Railway**：Start command 填 `gunicorn -c gunicorn.conf.py wsgi:application`

## 4. 常见坑

| 坑 | 说明 |
|----|------|
| 端口被僵尸进程占住 | Flask debug 的父子进程共享继承的 socket 句柄——杀一个另一个还握着端口。先 `Get-Process python*`（或 `pkill python`）全清再启动 |
| Neon 免费额度连不上 | 连接串必须带 `?sslmode=require`；worker 数别开多（每个 worker 独立连接池） |
| 改了代码接口行为没变 | 生产不开 reload；改完要重启 systemd 服务 / gunicorn |
| 401 循环弹密码框 | `.env` 的 `APP_USER/APP_PASSWORD` 与输入不符；浏览器会缓存旧凭据，换凭据需重开浏览器 |

## 5. 部署后自检清单

- [ ] `curl -u admin:密码 http://127.0.0.1:8000/api/students?per_page=1` → 200
- [ ] 不带凭据访问 → 401
- [ ] 前端首页 200，且是 `frontend/dist` 的新构建（看页面是否含新功能）
- [ ] `systemctl status` 无 restart 循环（Linux）
