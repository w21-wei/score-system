# 学生成绩管理系统（训练项目）

一个贯穿式学习项目：从命令行程序起步，逐步进化为「Python + SQLite + HTML/CSS/JS + Vue」的完整小系统。
开发全程采用「每轮 3 选 1、小步操作、每步讲解」的互动训练法。

## 功能一览

- 命令行程序：添加学生、录入成绩（含校验）、删除学生、统计视图、平均分筛选（完整 CRUD）
- 数据存储：SQLite 数据库（主键/外键/UNIQUE/CHECK 约束 + 事务）
- 网页界面：Vue 3 渲染成绩表格与统计卡片，支持排序、实时搜索（v-model + computed）
- 数据流：Python 从数据库读数 → 生成 `web/data.js` → 浏览器展示

## 如何运行

### 1. 命令行程序（需要 Python 3）

```bash
python main.py
```

### 2. 网页界面（无需安装任何东西）

直接双击打开 `web/index.html`。

### 3. 数据库改动后同步网页

```bash
python export_html.py   # 重新生成 web/data.js，然后刷新网页
```

## 技术栈版图

| 层 | 技术 | 已覆盖知识点 |
|----|------|-------------|
| 语言 | Python 3 | 基础语法、函数、异常、文件/JSON、sqlite3 |
| 数据 | SQL | CRUD、约束、JOIN/GROUP BY/AVG/HAVING、事务、防注入 |
| 界面 | HTML/CSS/JS | 表格骨架、盒模型/flex、DOM、事件、排序/筛选 |
| 框架 | Vue 3（CDN 版） | createApp、响应式、v-for/v-model/@click/:class、computed |
| 工程 | Git | init/commit/branch/merge/log/diff、分支生命周期 |
| 排错 | Debug 方法论 | 三层排错武器库，见 [DEBUG_HANDBOOK.md](DEBUG_HANDBOOK.md) |

## 文件结构

```
score-system/
├── main.py            # 命令行主程序（CRUD + SQLite）
├── export_html.py     # 数据库 → web/data.js 生成脚本（生成物勿手改）
├── web/
│   ├── index.html     # Vue 版页面骨架
│   ├── style.css      # 样式（卡片/flex/徽章/动效）
│   ├── data.js        # ⚠️ 由 export_html.py 生成，勿手改
│   ├── app.js         # Vue 应用（数据绑定 + 搜索 + 排序）
│   └── vue.global.js  # Vue 3 本地开发版
├── sql_practice.py    # SQL 练习（SELECT/WHERE/JOIN/排行榜）
├── sql_concepts.py    # 概念实测脚本（JOIN/WHERE/GROUP BY/AVG/HAVING）
├── join_compare.py    # INNER JOIN vs LEFT JOIN 对比演示
├── update_demo.py     # UPDATE + 事务回滚演示
└── DEBUG_HANDBOOK.md  # 全栈 Debug 手册（5 案例 + 三层武器库）
```

## 训练阶段回顾

1. **第一阶段**：命令行版（Python 基础 + Git 起步）
2. **第二阶段**：Debug 实战第一轮（语法/运行时/逻辑三案）
3. **第三阶段**：JSON → SQLite（SQL 主线开启）
4. **第四阶段**：SQL 概念巩固 + 数据库 Debug 轮（外键/commit/注入三案）
5. **第五阶段**：前端三件套启动（静态页 → JS 渲染 → CSS 卡片）
6. **第六阶段**：Python 生成网页数据（技术栈会师）
7. **第七阶段**：Vue 化（数据绑定/搜索/Debug 两案）+ 全栈手册沉淀
