# 知识图谱与项目复盘（2026-12-01）

> 一个学生成绩管理系统，从 HTML 第一行到公网部署，全程复盘。
> 掌握程度标尺：✅ 能独立写出并调试 ｜ 🟡 用过但需要查资料 ｜ ❌ 尚未接触
> 证据优先：以提交记录、测试数量、踩坑记录为准，不凭印象。

## 📊 项目总览

- **代码**：单仓库 100+ 提交；后端 Flask + db.py 抽象层（双后端 PG/SQLite）；前端 Vue3 + Vite
- **测试**：后端 pytest 15 个 + 前端 vitest 27 个 = **42 个，全绿**
- **部署**：本地（PostgreSQL/Neon）+ 公网（PythonAnywhere，SQLite），双环境并存
- **文档**：README（18 阶段）、DEPLOY.md（8 个踩坑）、DEBUG_HANDBOOK.md（7 案例）+ 本文件

## 一、前端

| 知识点 | 程度 | 证据 / 说明 |
|---|---|---|
| HTML 结构（表格、表单、语义） | ✅ | 全部界面手写；表单双输入 + 按钮 |
| CSS（flex 布局、scoped 样式、状态徽章） | ✅ | 三个徽章配色、响应式换行 |
| 原生 JS（DOM 操作、事件） | 🟡 | 早期阶段用过；进 Vue 后基本被模板语法替代，纯 DOM 操作已生疏 |
| fetch / async-await / Promise | ✅ | POST 三件套（method+headers+body）、错误分支处理 |
| Vue3 组件化（props/emits/局部状态） | ✅ | 5 个组件全部手写并各有 4-8 个测试 |
| v-model / v-if / v-for / watch | ✅ | 搜索防抖 watch、条件渲染两分支都有测试覆盖 |
| Vite 工程化（build/proxy/配置复用） | ✅ | 开发代理解决跨域；忘 build 的坑踩过一次（已记入 DEPLOY） |
| 防抖 debounce | ✅ | 300ms 搜索防抖，能用 fake timer 测试验证 |
| Composition API（setup/ref） | ❌ | 全部用 Options API 写的，新项目主流是 Composition |
| Vue Router / Pinia 状态管理 | ❌ | 单页面没路由没全局状态，多页面项目必需 |
| 前端测试（vitest + test-utils） | ✅ | 27 个测试；mock 三板斧、fake timers、事件断言 |

## 二、后端（Python + Flask）

| 知识点 | 程度 | 证据 / 说明 |
|---|---|---|
| Python 基础（函数、模块、异常） | ✅ | server.py / db.py / 各工具脚本 |
| Flask 路由 + JSON API | ✅ | 12 个接口，统一信封格式 |
| 分页（LIMIT/OFFSET + 边界纠正） | ✅ | 服务端分页，前端自动回退有测试 |
| HTTP Basic Auth | ✅ | @app.before_request 统一鉴权；operator 记录到审计表 |
| 软删除 + 回收站 | ✅ | is_deleted 标记 + restore/purge |
| 审计表（append-only） | ✅ | score_history 每次变更留痕（谁、何时、从几改到几） |
| Excel 导出（openpyxl） | ✅ | /api/export 下载 xlsx，测试验证文件头 |
| Blueprint / 中间件 / Session 登录 | ❌ | 鉴权用的是 Basic Auth，没碰过 Session/Cookie/Token(JWT) |
| 生产级 WSGI 调优（gunicorn 等） | 🟡 | 会配置平台 WSGI 文件，没自己架过 gunicorn |

## 三、数据库（SQL + PostgreSQL + SQLite）

| 知识点 | 程度 | 证据 / 说明 |
|---|---|---|
| 建表 / 约束（UNIQUE/CHECK/外键） | ✅ | 三张表，CHECK(0~100) 会真拦截 |
| 增删改查 + 聚合（AVG/COUNT/GROUP BY） | ✅ | 统计接口全用上 |
| JOIN / 子查询 / LIKE 模糊搜索 | ✅ | 列表页 LEFT JOIN 统计 + 服务端 q 搜索 |
| 参数化查询（%s/?）| ✅ | 从第一天就参数化，防注入 |
| 事务（commit/rollback） | ✅ | 业务失败回滚；审计记录随业务同事务 |
| 抽象层设计（吸收方言差异） | ✅ | 双后端实战：PG↔SQLite 切换只改 db.py |
| 迁移实战（SQLite→PG、云→云） | ✅ | migrate_to_pg.py 全量迁移成功 |
| 连接复用 + 探活 | ✅ | _conn_cache + SELECT 1；死连接自动重建 |
| 索引 / EXPLAIN 查询优化 | ❌ | 数据量小没遇到瓶颈，没系统学 |
| 视图 / 存储过程 / 触发器 | ❌ | 未接触 |

## 四、测试与质量

| 知识点 | 程度 | 证据 / 说明 |
|---|---|---|
| pytest（fixture/monkeypatch/参数化思想） | ✅ | 15 个后端测试，独立 schema 隔离真数据 |
| vitest 组件测试（mock/emitted/fake timers） | ✅ | 27 个前端测试 |
| "验证后再宣布完成"习惯 | ✅ | 每次修复都跑全量测试再提交 |
| 测试隔离（测试永不碰真数据） | ✅ | PG schema 隔离 + 临时 SQLite 文件 |
| 覆盖率统计（coverage） | ❌ | 知道概念，没接入 |
| E2E 测试（Playwright 走真浏览器） | ❌ | 未接触 |

## 五、部署与运维

| 知识点 | 程度 | 证据 / 说明 |
|---|---|---|
| 打包上传（zipfile 统一正斜杠） | ✅ | 踩过 Compress-Archive 坑后重建 |
| WSGI 入口 + 环境变量注入 | ✅ | wsgi.py 顺序敏感（env 先于 import） |
| 看日志定位问题（error.log → traceback） | ✅ | 云端两次排障都靠日志一击命中 |
| 平台限制调研（白名单） | ✅ | 免费版连不了外部库 → 架构调整 |
| HTTPS / 自定义域名 | ❌ | 平台自动 HTTPS，没配过证书和域名 |
| CI/CD（自动测试+部署流水线） | ❌ | 全部手动 |
| Docker / 容器 | ❌ | 未接触 |

## 六、Git 与调试方法论

| 知识点 | 程度 | 证据 / 说明 |
|---|---|---|
| 提交纪律（小步、信息写清为什么） | ✅ | 100+ 提交，message 含原因和验证结果 |
| 分支 / Fast-forward 合并 / 删分支 | ✅ | 功能分支流程走熟了 |
| git restore 抢救误删 | ✅ | 本地文件被删实战恢复过一次 |
| 推送 GitHub / 远程协作 | ❌ | 仓库全程只在本地 |
| rebase / 解冲突 | ❌ | 单人 fast-forward 没遇到冲突 |
| 调试方法论（日志→状态码→堆栈→假设→验证） | ✅ | DEBUG_HANDBOOK 7 案例 + 云端 3 案例，均闭环 |

## 🎯 薄弱区 Top 3（按"下一个项目立刻会用到"排序）

1. **Git 远程协作**：GitHub 推送 + 解冲突 —— 任何团队协作的第一道门槛，且现在就能练（把本地仓库推上去）
2. **认证升级**：Session/JWT 登录 —— Basic Auth 浏览器体验差（弹窗简陋、退出麻烦），下一个项目的登录必换
3. **Vue Composition API + Router**：新项目主流写法，旧知识要"翻译"一遍才算跟上生态

其余（索引优化、CI/CD、Docker、E2E）属于进阶，等新项目遇到真实需求再学不迟。
