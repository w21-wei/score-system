# 学生成绩管理系统（训练项目）

一个贯穿式学习项目：从命令行程序起步，逐步进化为「Python + SQLite + HTML/CSS/JS + Vue」的完整小系统。
开发全程采用「每轮 3 选 1、小步操作、每步讲解」的互动训练法。

## 功能一览

- 命令行程序：添加学生、录入成绩（含校验）、删除学生、统计视图、平均分筛选（完整 CRUD）
- 数据存储：SQLite 数据库（主键/外键/UNIQUE/CHECK 约束 + 事务）
- 后端接口：Flask 提供 REST API（GET 查询 + POST 写入，状态码 201/400/404/409）
- 网页界面：Vue 3 渲染成绩表格与统计卡片，支持排序、实时搜索、网页表单直接写数据库、**行内编辑修改成绩**（PUT）
- 软删除回收站：删除 = 移入回收站，可还原、可彻底删除 —— 误删数据可补救
- 工程化前端（进行中）：Vite + 单文件组件改造，`frontend/` 目录，已迁移"查 + 实时搜索"
- 数据流：浏览器 fetch() ↔ Flask 接口 ↔ SQLite，实时读写，无需手动同步

## 如何运行

### 1. 网页版（推荐，需要 Python 3 + Flask）

```bash
python server.py
# 然后浏览器打开 http://127.0.0.1:5000/
```

网页 = Vue 前端 + Flask 接口 + SQLite 实时读写。在表单里添加的学生会真实写入数据库。

### 2. 命令行程序（需要 Python 3）

```bash
python main.py
```

### 3. 工程版前端（开发中，需要 Node.js）

```bash
python server.py              # 先启动后端接口（5000 端口）
cd frontend
npm install                   # 仅首次
npm run dev                   # 启动 Vite（5173 端口）
# 浏览器打开 http://localhost:5173/
```

Vite 会把 `/api` 请求代理到 Flask，无需担心跨域。已迁移：查询 + 实时搜索；迁移中：增删改与回收站。

### 4. 历史方案（已退役，仅作教学保留）

```bash
python export_html.py   # 旧方案：生成 web/data.js 静态数据文件
```

现在 `app.js` 直接 `fetch()` 接口取数，`data.js` 不再被使用。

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
| 排错 | Debug 方法论 | 三层排错武器库，见 [DEBUG_HANDBOOK.md](DEBUG_HANDBOOK.md) |

## 文件结构

```
score-system/
├── main.py            # 命令行主程序（CRUD + SQLite）
├── server.py          # Flask 后端：REST API + 托管旧版网页
├── export_html.py     # （已退役）旧方案：生成 data.js 的脚本，教学保留
├── frontend/          # ⭐ Vite 工程版前端（组件化改造进行中）
│   ├── package.json   #    依赖清单（vue/vite）
│   ├── vite.config.js #    Vue 插件 + /api 开发代理
│   ├── index.html     #    挂载点
│   └── src/
│       ├── main.js    #    应用入口
│       ├── App.vue    #    根组件（取数 + 搜索）
│       └── components/StudentList.vue  # 学生表格展示组件
├── web/               # 旧版网页（CDN Vue，功能完整，待退役）
├── sql_practice.py    # SQL 练习（SELECT/WHERE/JOIN/排行榜）
├── sql_concepts.py    # 概念实测脚本（JOIN/WHERE/GROUP BY/AVG/HAVING）
├── join_compare.py    # INNER JOIN vs LEFT JOIN 对比演示
├── update_demo.py     # UPDATE + 事务回滚演示
├── backup_db.py       # 数据库备份与恢复演练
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
11. **第十一阶段（进行中）**：Vite 工程化改造（npm/Vite 脚手架、HMR 热更新、SFC 单文件组件、props 组件拆分、开发代理）
