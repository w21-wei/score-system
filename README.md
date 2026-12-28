# 学生成绩管理系统（score-system）

一个**互动式训练项目**：从命令行程序起步，用「每轮 3 选 1、小步操作、每步讲解」的节奏，
逐步进化为「Flask + PostgreSQL + Vue 3 + ECharts」的完整全栈小系统——29 个 PR 全部走完
「分支 → PR → CI 绿 → 合并 → 删分支」的正式流程。

[![CI](https://github.com/w21-wei/score-system/actions/workflows/ci.yml/badge.svg)](../../actions)

## 功能总览

- **学生管理**：分页列表（服务端搜索/排序/班级与科目筛选）、新建、软删除回收站（还原/彻底删）、转班
- **成绩管理**：按（学生，科目）二维记录；行内改分、删单科、卡片内加成绩、一键加新科目（建科+录分两连发）
- **学生档案卡片**：操作中枢——概要、各科明细、改/删/加、转班、删学生、变更历史（含折线图）
- **统计分析**：分数段分布环形图、学生/科目/班级平均分柱状图、班级×科目热力图
- **排名列**：窗口函数 RANK 的真实名次（同分并列跳号），支持科目×班级口径切换
- **Excel 进出**：模板化批量导入（逐行容错+审计）与双工作表导出
- **安全**：HTTP Basic Auth 全站门卫、参数白名单防注入、密码走环境变量
- **审计**：score_history 追加式日志表（who/when/old/new 全留痕）+ 界面查询

## 技术栈

| 层 | 技术 |
|----|------|
| 后端 | Python 3 / Flask（Blueprint 模块化）/ psycopg2 |
| 数据库 | PostgreSQL（Neon 云，`DATABASE_URL`）· 本地可回退 SQLite（db.py 双后端） |
| 前端 | Vue 3（Options API）/ Vite / ECharts（按需动态 import） |
| 测试 | pytest（90）+ vitest（74）= 164 个，GitHub Actions CI |
| 工程 | Git（PR 工作流）/ HTTP Basic Auth / openpyxl |

## 架构

```
浏览器 (Vue 3 SPA, frontend/dist)
   │  fetch() —— URL 细节只住在 src/api.js
   ▼
Flask 单端口 :5000
├── server.py          薄壳：app 组装 / 门卫钩子(Basic Auth) / 注册蓝图 / 托管前端
├── helpers.py         公共助手：凭据、审计操作人、学生查询与统计
└── blueprints/        按资源分册（27 条路由）
    ├── students.py    学生+回收站   ├── scores.py     成绩+历史
    ├── taxonomies.py  班级+科目     ├── analytics.py  统计+排名+热力图
    └── transfer.py    Excel 导入导出
   │  psycopg2（参数化 SQL，防注入）
   ▼
PostgreSQL（Neon 云）/ SQLite（本地回退）—— db.py 双后端自动切换
```

前端侧：`App.vue`（编排中心）+ 10 个单文件组件 + `api.js`（数据层，组件零 URL）。

## 接口一览（27 条）

**查询（GET）**

| 路由 | 说明 |
|------|------|
| `/api/students?page=&per_page=&q=&class_id=&sort=&order=&subject_id=` | 分页学生列表（信封格式） |
| `/api/students/<name>/scores` | 一人各科成绩（综合固定第一） |
| `/api/trash` | 回收站清单 |
| `/api/history/<name>` | 变更历史 |
| `/api/classes` · `/api/subjects` | 班级/科目清单（带计数） |
| `/api/stats` · `/api/stats/subjects` · `/api/stats/classes` | 总统计 / 各科 / 各班平均分 |
| `/api/stats/distribution` | 分数段五档人数（饼图） |
| `/api/stats/heatmap` | 班级×科目平均分热力图坐标 |
| `/api/rank?subject_id=&class_id=` | 排名（RANK 窗口函数，同分并列跳号） |
| `/api/export` | Excel 导出（双工作表） |

**写入（POST/PUT/DELETE）**

| 路由 | 说明 |
|------|------|
| `POST /api/students` · `POST /api/scores` | 新建学生 / 加成绩（可选 subject_id） |
| `PUT /api/scores/<name>` | 改分（可选 subject_id：只动该科） |
| `PUT /api/students/<name>/class` | 转班（0=未分班） |
| `DELETE /api/students/<name>` | 软删除 → 回收站 |
| `POST /api/students/<name>/restore` · `DELETE /api/trash/<name>` | 还原 / 彻底删除 |
| `DELETE /api/scores/<name>/<subject_id>` | 删单科（审计留痕） |
| `POST /api/classes` · `DELETE /api/classes/<id>` | 班级管理（班内有人 409 拒删） |
| `POST /api/subjects` · `DELETE /api/subjects/<id>` | 科目管理（"综合"默认科目禁删） |
| `POST /api/import` | xlsx 批量导入（multipart，2MB 上限，逐行容错） |

鉴权：除前端静态页外全部走 HTTP Basic Auth（401 + WWW-Authenticate）。

## 快速开始

```bash
# 1. 配置（.env，已被 .gitignore 排除）
DATABASE_URL=postgresql://user:pass@host/db?sslmode=require   # 不配则回退本地 SQLite
APP_USER=admin
APP_PASSWORD=你的密码

# 2. 前端打包（产物 frontend/dist，Flask 同端口托管）
cd frontend && npm install && npm run build && cd ..

# 3. 启动（一个端口同时提供页面和接口）
python server.py          # http://localhost:5000
powershell -ExecutionPolicy Bypass -File restart-server.ps1   # 一键重启：杀旧进程 + 起服 + 探活三连
```

> ⚠️ 上面是**开发模式**（Flask debug 服务器）。真实部署用 WSGI 服务器
> （Linux: gunicorn / Windows: waitress，入口 `wsgi:application`），
> 完整步骤、systemd 服务样例与常见坑见 [DEPLOY.md](DEPLOY.md)。

## 测试

```bash
python -m pytest tests/ -m "not slow"   # 日常：只跑快档（123 个）
python -m pytest tests/                 # 全量 134 个（CI 跑这个，走 PG）
cd frontend && npx vitest run           # 前端 92 个
```

双后端回归（2026-12-24 起）：后端测试设施双后端感知，SQLite 模式不碰 `.env` 里的云库、
秒级跑完（约 4 秒），适合快速迭代和方言差异排查：

```bash
# PowerShell
$env:TEST_BACKEND='sqlite'; python -m pytest tests/
# bash
TEST_BACKEND=sqlite python -m pytest tests/
```

- 后端：session 级隔离（PG=独立 schema `CI_SCHEMA`，SQLite=临时文件库用完即焚）+ 每测试一次清表，慢测试打 `slow` 标记分档
- 前端：vitest + happy-dom，echarts 用 vi.mock 替身（无画布环境）
- CI：GitHub Actions，`concurrency` 组防并发互踩，每个 PR 全量回归

## 目录结构

```
score-system/
├── server.py              # 薄壳：app 组装 + 门卫 + 蓝图注册 + 前端托管
├── helpers.py             # 凭据 / 审计操作人 / 学生查询与统计
├── blueprints/            # 5 个资源蓝图（students/scores/taxonomies/analytics/transfer）
├── db.py                  # PostgreSQL/SQLite 双后端 + schema 迁移 + 审计写入
├── tests/                 # pytest（test_schema 隔离 + slow 分档）
├── frontend/
│   └── src/
│       ├── api.js         # 数据层：全部后端 URL 只住这里
│       ├── App.vue        # 根组件（编排 + 全局设计令牌）
│       ├── styles 令牌    # :root CSS 变量（换肤改一处）
│       └── components/    # 10 个单文件组件 + __tests__/
├── REQUIREMENTS.md        # 契约先行文档（每个功能的验收清单）
├── KNOWLEDGE_MAP.md       # 全程知识点沉淀（29 个 PR 逐条复盘）
└── DEBUG_HANDBOOK.md      # 全栈 Debug 手册（7 案例 + 数据安全预案）
```

## 设计决策速览

| 决策 | 理由 |
|------|------|
| 软删除 + 回收站 | 误删可补救；彻底删除才真删，且历史表永不级联清除 |
| （学生，科目）二元组成绩 | 支持多科；老"每人一条"数据自然兼容为默认科目"综合" |
| 删除类接口 409 拒删 | 班内有人/科目有分时拒删，防误删有依赖的资源 |
| ORDER BY 白名单 | 排序字段无法参数化，用户输入永远拼不进 SQL |
| 列表筛选与 rank 同口径约定 | 0=未分班（IS NULL）在两处接口语义严格一致 |
| 热力图空格缺席不补 0 | 0 分和"没考"是两回事（INNER JOIN 天然表达缺席） |
| 组件零 URL | 后端改路由只动 api.js 一处（前后端分层解耦） |

## 训练历程

29 个 PR 的逐条复盘（含踩坑与 Debug 实录）见
[KNOWLEDGE_MAP.md](KNOWLEDGE_MAP.md)；每个功能的契约与验收清单见
[REQUIREMENTS.md](REQUIREMENTS.md)；排错方法论见
[DEBUG_HANDBOOK.md](DEBUG_HANDBOOK.md)。
