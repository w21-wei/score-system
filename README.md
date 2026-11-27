# 学生成绩管理系统（训练项目）

一个贯穿式学习项目：从命令行程序起步，逐步进化为「Python + SQLite + HTML/CSS/JS + Vue」的完整小系统。
开发全程采用「每轮 3 选 1、小步操作、每步讲解」的互动训练法。

## 功能一览

- 命令行程序：添加学生、录入成绩（含校验）、删除学生、统计视图、平均分筛选（完整 CRUD）
- 数据存储：SQLite 数据库（主键/外键/UNIQUE/CHECK 约束 + 事务）
- 后端接口：Flask 提供 REST API（GET 查询 + POST 写入，状态码 201/400/404/409）
- 网页界面：Vue 3 渲染成绩表格与统计卡片，支持排序、实时搜索、网页表单直接写数据库、**行内编辑修改成绩**（PUT）
- 软删除回收站：删除 = 移入回收站，可还原、可彻底删除 —— 误删数据可补救
- 工程化前端：Vite + 单文件组件（`frontend/`），增删改查全部功能已迁移，组件化架构（AddForm/StudentList/TrashPanel）
- 自动化测试：pytest + 10 个接口测试（test_client + 隔离副本数据库，0.2 秒全量回归）
- 访问认证：HTTP Basic Auth 全站门卫（before_request 钩子 + 环境变量密码，公网 401 实测通过）
- 审计历史：score_history 追加式日志表（录入/更新/彻底删除自动留痕）+ 界面历史查询（HistoryPanel 组件）
- 分页：LIMIT/OFFSET + 服务端搜索 q + 分页信封 + 前端页码控件（防抖 + 页边界自动修正）
- 导出 Excel：openpyxl 内存生成双工作表（学生成绩 + 变更历史），send_file 附件下载
- 操作者记录：审计表 operator 列（幂等 ALTER 迁移），登录用户自动写入历史
- 数据流：浏览器 fetch() ↔ Flask 接口 ↔ SQLite，实时读写，无需手动同步

## 如何运行

### 1. 网页版（生产模式，推荐）

```bash
cd frontend
npm run build                 # 前端有改动时重新打包（产物在 frontend/dist/）
python server.py              # 启动：一个端口（5000）同时提供页面和接口
# 浏览器打开 http://localhost:5000/
# 局域网设备访问 http://<本机IP>:5000/（server.py 已监听 0.0.0.0）
```

开发前端时才需要 Vite 开发服务器：`cd frontend && npm run dev` → http://localhost:5173（带热更新）。

### 2. 命令行程序（需要 Python 3）

```bash
python main.py
```

### 3. 质量检查（改代码后必跑）

```bash
python -m pytest tests/ -v    # 8 个接口测试，0.2 秒全量回归
```

### 4. 数据安全工具

```bash
python backup_db.py           # 备份数据库（保留最近 10 份）
python backup_db.py restore   # 恢复演练
python recover_student.py 姓名 # 从备份精确救回指定学生
```

### 5. 已退役方案

- `export_html.py` 生成 `data.js` 静态数据的旧流程：代码保留作教学
- `web/` CDN 版网页：已删除，完整代码在 Git 历史（`git log -- web/` 可查）
- ⚠️ 生产提示：`python server.py` 启动时的 Werkzeug 开发服务器警告，指明真实上线应换 gunicorn/waitress 等生产级服务器（局域网自用无碍）

## 技术栈版图

| 层 | 技术 | 已覆盖知识点 |
|----|------|-------------|
| 语言 | Python 3 | 基础语法、函数、异常、文件/JSON、sqlite3 |
| 数据 | SQL | CRUD、约束、JOIN/GROUP BY/AVG/HAVING、事务、防注入 |
| 后端 | Flask | 路由、jsonify、request、REST 风格、状态码 201/400/404/409、静态托管 |
| 界面 | HTML/CSS/JS | 表格骨架、盒模型/flex、DOM、事件、排序/筛选 |
| 框架 | Vue 3 | createApp、响应式、v-for/v-model/@click/:class/v-if/v-else、computed、生命周期 mounted、fetch 异步、props 父传子、单文件组件 .vue |
| 前端工程 | Node/npm/Vite | package.json、依赖安装、开发代理、HMR 热更新、node_modules 排除 |
| 工程 | Git | init/commit/branch/merge/log/diff、分支生命周期 |
| 测试 | pytest | test_client、fixture/monkeypatch/tmp_path、断言、测试隔离（副本数据库） |
| 审计 | 数据库设计 | append-only 日志表、事务内留痕、id 映射式部分恢复、历史查询接口 |
| 报表 | openpyxl | 内存生成 xlsx、多工作表、send_file 附件下载、PK 魔数验证 |
| 排错 | Debug 方法论 | 三层排错武器库，见 [DEBUG_HANDBOOK.md](DEBUG_HANDBOOK.md) |

## 文件结构

```
score-system/
├── main.py            # 命令行主程序（CRUD + SQLite）
├── server.py          # Flask 后端：纯 REST API（6 接口）
├── backup_db.py       # 数据库备份 / 恢复演练
├── recover_student.py # 从备份精确救回指定学生（部分恢复 + id 映射）
├── export_html.py     # （已退役）旧方案脚本，教学保留
├── frontend/          # ⭐ Vite 工程版前端（组件化，功能完全体）
│   ├── package.json   #    依赖清单（vue/vite）
│   ├── vite.config.js #    Vue 插件 + /api 开发代理
│   ├── index.html     #    挂载点
│   └── src/
│       ├── main.js    #    应用入口
│       ├── App.vue    #    根组件（编排：取数/搜索/接口调用）
│       └── components/
│           ├── AddForm.vue      # 增：表单（POST）
│           ├── StudentList.vue  # 查/改：表格 + 行内编辑
│           └── TrashPanel.vue   # 删：回收站
├── sql_practice.py    # SQL 练习（SELECT/WHERE/JOIN/排行榜）
├── sql_concepts.py    # 概念实测脚本（JOIN/WHERE/GROUP BY/AVG/HAVING）
├── join_compare.py    # INNER JOIN vs LEFT JOIN 对比演示
├── update_demo.py     # UPDATE + 事务回滚演示
└── DEBUG_HANDBOOK.md  # 全栈 Debug 手册（7 案例 + 数据安全预案）
```

## 训练阶段回顾

1. **第一阶段**：命令行版（Python 基础 + Git 起步）
2. **第二阶段**：Debug 实战第一轮（语法/运行时/逻辑三案）
3. **第三阶段**：JSON → SQLite（SQL 主线开启）
4. **第四阶段**：SQL 概念巩固 + 数据库 Debug 轮（外键/commit/注入三案）
5. **第五阶段**：前端三件套启动（静态页 → JS 渲染 → CSS 卡片）
6. **第六阶段**：Python 生成网页数据（技术栈会师）
7. **第七阶段**：Vue 化（数据绑定/搜索/Debug 两案）+ 全栈手册沉淀
8. **第八阶段**：Flask 后端接口上线（GET/POST + 网页表单直写数据库，端到端亲手实测）
9. **第九阶段**：软删除回收站（is_deleted 标记 / trash-restore-purge 接口 / 前端回收站面板 / 数据安全四道防线）
10. **第十阶段**：网页端 CRUD 完全体（PUT 行内编辑 + backup_db.py 自动备份 + 恢复演练）
11. **第十一阶段**：Vite 工程化毕业（npm/Vite 脚手架、HMR 热更新、SFC 单文件组件、props/emits 组件通信、完整迁移 + 旧版退役）
12. **第十二阶段**：部署上线（0.0.0.0 局域网共享、npm run build 生产打包、Flask 托管 dist 单端口生产模式、Werkzeug 警告解读）
13. **第十三阶段**：自动化测试（pytest 基建、8 个接口测试、隔离副本数据库、抓 bug 实战演示）
14. **第十四阶段**：公网安全加固（HTTP Basic Auth 全站认证、环境变量密码、云端实测 401/登录通过、测试扩至 10 项）
15. **第十五阶段**：审计历史（score_history 追加式日志表、三记录点、HistoryPanel 界面、测试扩至 12 项、云端"忘打包"坑复盘）
16. **第十六阶段**：分页（LIMIT/OFFSET 实战、服务端搜索 q、分页信封、前端页码控件 + 防抖 + 页边界自动修正、测试扩至 14 项）
17. **第十七阶段**：导出 Excel（openpyxl 内存生成双工作表、send_file 附件下载、PK 魔数测试、测试扩至 15 项）
18. **第十八阶段**：操作者记录（ALTER TABLE 幂等迁移、登录用户写入审计、HistoryPanel 操作者列）
