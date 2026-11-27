# 云部署手册（PythonAnywhere 免费平台）

> 目标：让系统获得一个 24 小时在线的公网地址 `https://你的用户名.pythonanywhere.com`
> 原理：平台在云端运行 `server.py`（WSGI 方式），SQLite + 打包前端全部随之上云

## ✅ 部署记录（2026-11-27 已上线）

- 线上地址：`https://gl123.pythonanywhere.com`
- 上线过程踩坑两个（均已记入下方常见问题）：
  1. Windows Compress-Archive 反斜杠 zip 路径 → Linux 解压出怪文件名（已改用 python zipfile 重建）
  2. 相对路径 `score.db` 依赖工作目录 → 云端 CWD 不同导致 500（已改绝对路径，见 DEBUG_HANDBOOK 案例七）
- 公网写入实测：通过公网新增学生成功，全链路验证通过

## 上传清单（已打好在 deploy.zip）

| 文件 | 作用 |
|------|------|
| `server.py` | Flask 后端（6 个接口 + 托管打包前端） |
| `score.db` | 数据库（含你的全部真实数据） |
| `frontend/dist/` | Vite 打包好的前端页面 |
| `wsgi.py` | 云端启动入口（上传后改一处用户名） |

## 部署步骤

### 1. 注册（你操作）
- 打开 https://www.pythonanywhere.com → Sign up → 选 **Beginner 免费**套餐
- 记住用户名：它就是你的网址（`用户名.pythonanywhere.com`）

### 2. 上传部署包（你操作）
- 登录后进 **Files** 页 → Upload 上传 `deploy.zip`（在项目根目录）
- 打开 **Consoles** 页 → Bash，执行：
  ```bash
  mkdir ~/score-system
  python -m zipfile -e ~/deploy.zip ~/score-system/
  ls ~/score-system   # 应看到 server.py、score.db、wsgi.py、frontend/dist
  ```

### 3. 修改 wsgi.py 的用户名（你操作）
- Files 页打开 `~/score-system/wsgi.py` → 把 `你的用户名` 替换成注册用户名 → 保存

### 4. 创建 Web 应用（你操作）
- **Web** 页 → Add a new web app → Next
- 选 **Manual configuration**（不要选 Flask 向导，它会新建虚拟环境反而麻烦）
- Python 版本选 **Python 3.10**
- Source code 填：`/home/你的用户名/score-system`
- Working directory 填：`/home/你的用户名/score-system`

### 5. 编辑平台的 WSGI 配置（关键一步，你操作）
- Web 页找到 **WSGI configuration file** 链接点进去
- 清空模板内容，粘贴以下两行：
  ```python
  from wsgi import application
  ```
  等等 —— 平台的 WSGI 文件和我们的 wsgi.py 不同名，直接粘我们 wsgi.py 的内容更稳：
  ```python
  import sys
  path = '/home/你的用户名/score-system'
  if path not in sys.path:
      sys.path.insert(0, path)
  from server import app as application
  ```
- Save

### 6. 重载并访问
- Web 页点绿色 **Reload** 按钮
- 浏览器访问 `https://你的用户名.pythonanywhere.com/` —— 应看到完整系统！

## 常见问题

| 现象 | 处理 |
|------|------|
| Error loading WSGI script | 看平台显示的报错日志，九成是 path 里用户名没改对 |
| ImportError: flask | Consoles 页 Bash 执行 `pip3 install --user flask`，然后 Reload |
| 页面 404 / 解压后无 frontend 目录、出现带 `\` 的怪文件名 | Windows 打包工具用反斜杠写 zip 内路径，Linux 按字面解析成怪文件名。已改用 python zipfile 重建 deploy.zip；旧包可手动 mkdir -p frontend/dist/assets 后 mv 迁移 |
| 网页版日志查看器卡死 | 日志大时网页渲染假死，改用 Bash：`tail -10 /var/log/你的域名.error.log` |
| 改了前端代码，云上网页没变化 | 忘了重新打包：前端源码改动后必须先 `cd frontend && npm run build`，再重建 deploy.zip 上传（本地开发有热更新，云端读的是打包快照 —— 两套节奏） |
| 数据偶尔没保存 | 免费版多进程的 SQLite 小坑，教学可接受；正式用换 PostgreSQL |

## 安全须知
- 公网任何人可访问（你已确认接受）
- 免费版 HTTPS 自动开启
- 想下线：Web 页 Run → 勾选 "disabled" 即可
