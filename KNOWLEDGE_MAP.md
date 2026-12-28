# 知识图谱与项目复盘（2026-12-01）

> 一个学生成绩管理系统，从 HTML 第一行到公网部署，全程复盘。
> 掌握程度标尺：✅ 能独立写出并调试 ｜ 🟡 用过但需要查资料 ｜ ❌ 尚未接触
> 证据优先：以提交记录、测试数量、踩坑记录为准，不凭印象。

## 📊 项目总览

- **成绩系统**（score-system）：340+ 提交；Flask + db.py 双后端（PG/SQLite，后端已拆 7 个蓝图含 champions、settings）＋Vue3 + Vite（前端抽 api.js 数据层，组件零 URL；全站靛蓝渐变玻璃拟态皮肤 + CSS 设计令牌 + 骨架屏/斑马纹/空状态 UX 细节；未考一律显示 0 可直接改；成绩操作成功气泡；卡片加载失败韧性横幅；成绩行班内排名徽章；导出按钮旁班级范围下拉；学生卡片名次走势折线；设置板块在线改密；班级报告一页纸）；公开大屏（免登录 /bigscreen 4 卡视图：班级排名/热力图/各科排行/分数段分布，60 秒自动刷新）；生产部署就绪（wsgi.py 通用入口 + gunicorn/waitress + DEPLOY.md）；已上 GitHub；61 个 PR 全部合并（#51 = 范围下拉，#52 = 名次走势图，#53 = 成绩唯一约束，#54 = 密码可修改，#55 = 班级报告页，#56 = SQLite 回归验证，#57 = 导出按科目筛选，#58 = 学生对比雷达图，#59 = 批量录分工作台，#60 = 科目权重加权平均，#61 = 一键重启脚本，连续二十个用户亲手合并）：图表可视化(#1)、Excel 导入(#2)、echarts 按需加载(#3)、多班级(#4)、导入分班(#5)、学生转班(#6)、历史折线图(#7)、导出班级列(#8)、列表排序(#9)、测试提速(#11)、科目一/二期(#12/#13)、成绩明细科目进出(#14)、科目前端收官(#15)、学生详情档案(#16)、班级对比图(#17)、科目管理(#18)、列头动态显示(#19)、门数迁移(#20)、学生卡片操作中枢(#21)、卡片内一键加新科目(#22)、列表页排名列(#23)、班级内排名(#24)、后端蓝图重构(#25)、前端数据层(#26)、班级×科目热力图(#27)、全站换肤(#28)、UX 细节打磨(#29)、README 工程化(#30)、生产部署配置(#31)、导出升级(#32)、初始 0 分(#33)、未考显示 0(#34)、成功气泡(#35)、分页总数热修(#36)、全科目一览(#37)、加载失败韧性(#38)、公开大屏(#39)、大屏扩充(#40)、代码卫生(#41)、pyflakes CI(#42)、ESLint CI(#43)、单科状元榜(#44)、卡片班内排名(#45)
- **测试总量**：后端 151（pytest，slow 标记分快慢档）+ 前端 102（vitest）= **253 个，全绿，CI 自动执行**
- **协作流程成熟度**：功能一律走 feature 分支 → PR → CI 绿 → 合并 → 删分支（26 个 PR 实战）；三层叠放分支链按序合并（#24→#25→#26，每合一层下层 PR 的改动单自动变纯净）；双 PR 并行时的分叉管理（stash → 从 main 开新支 → cherry-pick 摘契约提交）
- **部署**：本地 PG/Neon + GitHub Actions CI
- **文档**：README/DEPLOY/DEBUG_HANDBOOK/REQUIREMENTS/知识图谱
- **已下线项目**：记账本（ledger-book）2026-12-16 退役删除——本地目录与 GitHub 仓库已清，PythonAnywhere 部署需手动下线；其上练就的技能（JWT/蓝图/Composition API/Vue Router 等）保留在下方知识点中

> 状态截至 2026-12-24（测试总量后端 134 + 前端 92 = 226 个）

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
| Composition API（script setup/ref/computed/watch） | ✅ | 实战过；refreshKey 父子联动模式 |
| Vue Router（路由 + 登录守卫） | ✅ | 实战过路由表 + beforeEach 守卫 + SPA 回退部署 |
| ECharts 图表 | ✅ | 饼图/柱状图，init→setOption→dispose 生命周期配对；动态 import() 按需加载（主包 1206KB→80KB，↓93%） |
| 前端测试（vitest + test-utils） | ✅ | 成绩系统 31 个；mock 三板斧、fake timers、事件断言；集成测试（App 编排层）实践过 mock 缺新路由的坑 |
| Pinia 状态管理 | ❌ | 仍用 props/事件 + localStorage，未需要全局 store |
| E2E 测试（Playwright 走真浏览器） | ❌ | 未接触 |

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
| JWT 认证（签发/校验/过期） | ✅ | 实战过：bcrypt 哈希、模糊错误话术、sub 字符串规范、统一 401 踢回（载体项目已下线，知识保留） |
| 应用工厂 + Blueprint | ✅ | 实战过 create_app() 工厂 + 按资源拆分蓝图 |
| 多用户数据隔离 | ✅ | 实战过：每条 SQL 带 user_id；越权返 404 防探测；归属双重校验 |
| Session/Cookie 机制 / refresh token | 🟡 | 理解概念（退出即丢令牌 vs 服务端会话），未实战过服务端会话和令牌刷新 |
| 生产级 WSGI 调优（gunicorn 等） | 🟡 | 会配置平台 WSGI 文件，没自己架过 gunicorn |
| 密码找回 / 邮件 | ❌ | 未实现 |

## 三、数据库（SQL + PostgreSQL + SQLite）

| 知识点 | 程度 | 证据 / 说明 |
|---|---|---|
| 建表 / 约束（UNIQUE/CHECK/外键） | ✅ | 三张表，CHECK(0~100) 会真拦截 |
| 增删改查 + 聚合（AVG/COUNT/GROUP BY） | ✅ | 统计接口全用上 |
| JOIN / 子查询 / LIKE 模糊搜索 | ✅ | 列表页 LEFT JOIN 统计 + 服务端 q 搜索 |
| 参数化查询（%s/?）| ✅ | 从第一天就参数化，防注入 |
| 事务（commit/rollback） | ✅ | 业务失败回滚；审计记录随业务同事务 |
| 抽象层设计（吸收方言差异） | ✅ | 双后端实战：PG↔SQLite 切换只改 db.py |
| 迁移实战（SQLite→PG、云→云、老表加列） | ✅ | migrate_to_pg.py 全量迁移成功；classes 迁移：已存在的表用 ALTER 补列（双方言） |
| 连接复用 + 探活 | ✅ | _conn_cache + SELECT 1；死连接自动重建 |
| 索引 / EXPLAIN 查询优化 | ❌ | 数据量小没遇到瓶颈，没系统学 |
| 视图 / 存储过程 / 触发器 | ❌ | 未接触 |

## 四、测试与质量

| 知识点 | 程度 | 证据 / 说明 |
|---|---|---|
| pytest（fixture/monkeypatch/参数化思想） | ✅ | 25 个后端测试，独立 schema 隔离真数据 |
| vitest 组件测试（mock/emitted/fake timers） | ✅ | 35 个前端测试；FormData 上传 + File 对象伪造也覆盖了 |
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
| Flask 托管前端 + SPA 回退 | ✅ | 生产托管实战过；踩过自动静态路由劫持回退路由的坑 |
| HTTPS / 自定义域名 | ❌ | 平台自动 HTTPS，没配过证书和域名 |
| CI（GitHub Actions） | ✅ | 成绩系统工作流：经 Secrets 三幕排障后全绿；又排掉 schema 并发死锁（concurrency 组键要用 head_ref，不能用 github.ref——PR 事件的 ref 是 refs/pull/N/merge） |
| Docker / 容器 | ❌ | 未接触 |

## 六、Git 与调试方法论

| 知识点 | 程度 | 证据 / 说明 |
|---|---|---|
| 提交纪律（小步、信息写清为什么） | ✅ | 100+ 提交，message 含原因和验证结果 |
| 分支 / Fast-forward 合并 / 删分支 | ✅ | 功能分支流程走熟了 |
| git restore 抢救误删 | ✅ | 本地文件被删实战恢复过一次 |
| Git 远程协作（push/pull/跟踪分支） | ✅ | 项目上 GitHub；凭据/令牌/insteadOf 坑全踩平 |
| 协作流（分支/PR/解冲突/合并） | ✅ | 实战演练过：feature 分支 → PR → 人为冲突 → 本地解决 → 合并删分支 |
| rebase | ✅ | 2026-12-24 沙盒四关实战（score-system 真仓库，练完删支）：基础 rebase（哈希重写=内容+父提交指纹）/ 冲突解决（读三件套标记，移植意图而非选边）/ 交互式 squash（todo 清单可编辑，GIT_SEQUENCE_EDITOR=cat 无风险预演）/ 黄金法则（公共分支永不 rebase + force-with-lease）+ reflog 悔棋后门（改写历史不丢数据，90 天可倒车） |
| 调试方法论（日志→状态码→堆栈→假设→验证） | ✅ | DEBUG_HANDBOOK 7 案例 + 云端 3 案例，均闭环 |

## 🎯 薄弱区 Top 3（2026-12-03 更新）

> 已补齐：~~协作流~~ ✅（feature 分支 → PR → 人为冲突 → 本地解冲突 → 合并删分支，全流程实战）
> 状态截至 2026-12-04：测试总量当时 124 个（后含已下线的记账本项目），CI 全绿
> 新增实战：~~图表可视化~~ ✅（PR #1）；~~Excel 批量导入~~ ✅（PR #2：multipart 文件上传、openpyxl 读表、逐行容错事务、契约先行写进 REQUIREMENTS.md）；~~echarts 按需加载~~ ✅（PR #3：动态 import() 代码分割，主包 1206KB→80KB；进阶余地：按需引入 echarts 各组件进一步缩小 echarts 包本身）；
> 多班级支持：~~待合并~~ ✅（PR #4 合并，2026-12-08）——首个表结构迁移实战：classes 新表 + students 加 class_id 外键（允许空=未分班，老数据零改动存活）；
> 迁移铁律：CREATE TABLE IF NOT EXISTS 只管新表，老表补列必须单独 ALTER；PG 有 ADD COLUMN IF NOT EXISTS，SQLite 得先 PRAGMA table_info 查列再决定加不加；API 字段命名跟随项目先例（statusText 驼峰 → classId/className）；前端测试操作下拉框用 option.setSelected()，setValue 按值匹配在 happy-dom 里对动态绑定不稳；
> 工程一课：依赖云库的测试受网络链路影响（一次全量回归连挂两轮 OperationalError，Neon 状态页正常 → 本机链路抖动）——探针单测判断窗口，窗口期集中跑长测试，拿不到干净全绿不提交；
> ~~测试 schema 参数化~~ ✅（2026-12-09，run#33 验证）：concurrency 只能防同分支碰撞，跨分支并行（#31/#32、#29）照样互拆——根治 = fixture 读 CI_SCHEMA 环境变量，CI 里 schema 名带运行编号（score_test_run_N），每次运行物理隔离；本地默认 score_test 行为不变；
> ~~历史折线图~~ ✅（PR #7 合并，2026-12-09）：复用 /api/history 数据，动态 import 遵守按需加载模式，转班记录（无数值）自动跳过；CI_SCHEMA 修复后首次跨分支并行实战（#36/#37 同时跑）双双绿灯；
> ~~导出支持班级列~~ ✅（PR #8 合并，2026-12-09）：学生表末列班级，未分班留空（空=导入"未指定"，防误建班）；测试首次做内容级断言（openpyxl 解析导出文件）；新增技能：git credential fill 取存储凭据调 GitHub API 代开/代合并 PR（凭据不落日志）；
> ~~列表排序~~ ✅（PR #9 合并，2026-12-10）：ORDER BY 白名单映射（sort→SQL 片段字典，非法值回退默认）——ORDER BY 没法参数化，白名单是唯一正解；NULLS LAST 让无成绩学生恒垫底；测试教训：并列值的精确次序 SQL 不保证（用集合断言）、中英文混排先后取决于数据库 collation（用对照组比对而非硬编码次序）；
> ~~测试提速~~ ✅（PR #11 合并，2026-12-11）：conftest.py 会话级 schema（整场只建 1 次）+ 每测试仅 TRUNCATE 清数据 + 删 5 个重复鉴权测试；CI 总耗时 8~10 分钟 → 5.4 分钟（↓约 40%）；fixture 是 pytest 自动注入的，conftest 里的普通函数要显式 import；
> 协作节奏（2026-12-11 用户定）：小功能本地攒批，大改动攒够一批再提醒合并；平时只跑受影响的测试文件，全量回归留到合并前；
> ~~科目前端收官~~ ✅（PR #15 合并，2026-12-14）：行内改分带科目下拉（默认综合，选科目时 update 事件带 subject_id）+ 乐观更新分流（改综合本地先算，改具体科目算不准就别假装，交给 refreshing 指示器）+ 导入面板提示科目列/明细回导/新建科目计数；**发现的隐患**：老"改"按钮 PUT 不带科目 = 后端新语义清空全部科目，多科学生改一次丢全部——后端能力升级后前端必须跟上，否则老 UI 反而变危险；测试坑二次确认：happy-dom 里 select.setValue 按值匹配对动态绑定 option 不稳（选中失败 → v-model 得 undefined → Number(undefined)=NaN），必须 option.setSelected()；
> ~~学生详情档案~~ ✅（PR #16 合并，2026-12-14）：GET /api/students/<name>/scores（一人各科成绩，综合固定第一——`ORDER BY (sub.name='综合') DESC` 布尔排序键双方言通用）+ StudentProfile 档案弹窗（头部概要复用列表行数据零请求）+ Promise.all 并行拉取（总耗时≈最慢请求而非相加，Neon 慢链路下的正确姿势）；复用兑现：HistoryPanel 当年设计成纯展示 + props 传数据，今天内嵌进档案弹窗零改动白得历史渲染+折线图——组件边界划对了，复用是免费的；
> ~~班级对比图~~ ✅（PR #17 合并，2026-12-14）：GET /api/stats/classes（真实班级聚合；JOIN 条件里带 is_deleted=0——回收站学生既不进人数也不进平均分；空班 avg=null 排最后；用户决策：未分班不上图）+ ChartPanel 第四张柱状图（5 路并行 + dispose 配对，动态 import 模式第 4 次复用）；事故复盘：锚定编辑 server.py 时吃掉了相邻路由的 @app.route 装饰器（第三次踩"锚定编辑后必须通读"的坑）——靠 ast.parse 语法体检 + 路由计数双保险当场抓回；测试想当然（以为建学生接口带 score 参数，实际只收 name/class_id）被失败断言当场纠正；
> ~~科目管理界面~~ ✅（PR #18 合并，2026-12-14）：DELETE /api/subjects/<id> 三分支（有成绩 409 / 默认科目"综合" 400 禁删——它是"无科目老成绩"的承接兜底 / 空科目 200）+ SubjectManager 组件（与 ClassManager 完全对称的第 7 个管理组件——对称设计的复制-微调速度已经很快）；易漏边角：删掉正被筛选器引用的资源后，筛选值要主动回退（subjectSel=""），否则列表静默变空——**删除资源时记得清掉界面上对它的引用**；
> ~~列头动态显示~~ ✅（PR #19 合并，2026-12-14，用户验收发现的 UX 缺口）：按科目筛选时列头变"数学·门数/数学·平均分"（computed 把筛选 id 翻译成科目名传下去）——聚合视图本身没错，错的是界面没说清"当前在看哪科"；API 排障新坑：Set-Content -Encoding utf8 写 JSON 带 BOM，GitHub API 422 拒收——**"内容看着没问题但对方拒绝解析"先查隐形字节（BOM/零宽字符/行尾）**，改用 ConvertTo-Json + 无 BOM 字节流一次通过；
> ~~门数迁移 + 学生卡片操作中枢~~ ✅（PR #20/#21 合并，2026-12-16，用户验收连续两次提需求）：门数列从列表移入卡片（"门数：N 门有成绩"）+ 卡片升级为操作中枢——行内改分/删单科（新接口 DELETE /api/scores/<name>/<subject_id>，审计"删除"留旧值）/加成绩（下拉只列没分的科目）/转班/删学生全部入卡，主页只读化（列表零按钮）；设计要点：**同一数字在不同视图有不同正确口径**——列表是筛选视图、卡片是全貌视图，卡片数据从 scores 明细现算（computed）而非抄列表行，杜绝"筛选下打开卡片显示单科数据"的串口径 bug；测试写法：把需求原文直接变断言（"行内无任何 button"）；开发节奏：PR #20 未合时直接在其分支上叠新分支开发，#20/#21 先后合并自动去重；
> ~~卡片内一键加新科目 + 列表页排名列~~ ✅（PR #22/#23 合并，2026-12-16）：#22 卡片加成绩行加"＋新科目"开关（下拉↔名字输入框），提交两连发：POST /api/subjects → 409 重名不算错，GET 清单按名复用已有 id → POST /api/scores，后端零改动；#23 排名列：GET /api/rank 窗口函数 RANK() OVER（聚合子查询每人一行后发名次，同分并列跳号 1,1,3），**踩坑：PG 的 ORDER BY ... DESC 默认 NULLS FIRST，无成绩学生（avg=NULL）会霸占第 1 名把全员挤后一位，必须 NULLS LAST**；前端 App 用 Promise.all 让排名与列表并行拉取、同科目口径传参；Git 新技能：契约提交落错分支后 stash -u → checkout -b from main → cherry-pick 摘过来 → stash pop，双 PR 各自干净；网络排障：pwsh 里 git 把进度写 stderr 会被当"报错"（NativeCommandError），看输出内容别只看退出码；
> ~~班级内排名 + 前后端工程化双重构~~ ✅（PR #24/#25/#26 合并，2026-12-17）：#24 GET /api/rank 扩展 class_id（0=未分班 IS NULL，与 query_students 同一套约定——同一语义在两个接口必须同一写法），列头动态"三班·排名"说清口径；#25 server.py 1000 行拆 5 个 Blueprint + helpers：重构安全三板斧 = 一次性脚本按行号机械搬运（零抄写错误）+ ast.parse 语法体检 + 路由数/URL 逐一比对；**重构前先 grep 全部 `server.` 外部引用**——monkeypatch.setattr(server, "MAX_IMPORT_SIZE") 这类测试引用会随搬家断裂；#26 前端 28 处 fetch 收拢进 api.js 薄封装（返回原始 Response，组件语义不变）：**薄到测试的 mock 都不用改**，这是分层重构的最高性价比形态；pytest slow 标记分档（11 条 >6s，日常跑快档 CI 全量）——数据证明慢是云库均摊成本而非单个测试的锅；Debug 心法：云库 OperationalError 重跑即过 ≠ 代码 bug，"刚才挂现在过"先怀疑网络；
> ~~热力图 + 全站换肤~~ ✅（PR #27/#28 合并，2026-12-17，用户验收）：#27 GET /api/stats/heatmap 用 INNER JOIN 三连表达"只出有班级且有成绩的格子"——**空格缺席不补 0（0 分和没考是两回事）**，未分班沿用既有决策自然排除；echarts heatmap 坐标约定 [列,行,值] 与后端 [行,列,值] 相差一次转置；#28 换肤把全部颜色收进 :root CSS 变量（设计令牌：改一个变量 = 全站换色），点击反馈纯 CSS——:hover 上浮发光 / :active 缩小变深 + transition 0.15s（"不明显的手感=没有过渡"），玻璃拟态 = 半透明背景 + backdrop-filter blur（页面得先有渐变底才有东西可"透"）；坑：apply_patch 松散锚点（孤零零的 `},`）把方法插到了 methods 外——**补丁锚点必须带足上下文，改完必读回**；
> ~~UX 细节打磨~~ ✅（PR #29 合并，2026-12-17）：斑马纹写在 :hover 之前让悬停可覆盖（同级特异性看声明顺序）；空状态 = 图标+标题+提示的引导三件套（白板是最贵的 UX 浪费）；骨架屏 = 灰占位块 + shimmer 流光（background-position 动画），`role="status"` + aria-label 保留读屏文字——**加载感知的关键是"预告布局"而不是"报告文字"**；坑：在 frontend/ 子目录里跑 git add frontend/src 变成 frontend/frontend/src——**git 相对路径跟着当前目录走，跨目录操作先确认 pwd**；
> ~~README 工程化 + 生产部署~~ ✅（PR #30/#31 合并，2026-12-17，用户首次两次亲手合并）：#30 README 重写为正式项目文档（架构图/27 接口清单/设计决策速览）——**文档数字必须现场从代码核对，不凭记忆**；#31 生产部署三件套：wsgi.py 通用入口（暴露 application/app 双名字兼容各 PaaS）、gunicorn 配置（worker 数 = 数据库连接池预算，不是越多越好）、DEPLOY.md（systemd 样例 + 部署后自检清单）；**"部署完成"的判定标准是自检清单跑过而不是进程起来了**——waitress 实测 API 200/无凭据 401/前端 200；requirements 里躺着没人 import 的依赖（bcrypt/PyJWT 是记账本时代遗留）= 供应链面，定期 grep 清理；
> ~~导出升级 + 新学生初始 0 分~~ ✅（PR #32/#33 合并，2026-12-21，用户亲手合并）：#32 导出 3 表→7 表（班级/科目统计、排名、热力图矩阵）——**同一指标网页和 Excel 必须同一个数**，四张表 SQL 从对应接口逐一照搬；热力图矩阵空格留空不补 0；#33 建学生自动挂综合 0 + 录分改同科覆盖（upsert）——"加学生后只改不加"；**行为契约变更的波及面管理**：全量回归抓出 10 处旧断言，分两类处理（要"无成绩学生"场景的剥 0 保意图；断言旧行为的更新为新期望，如历史三段式 录入0→更新0→60→更新60→90）；乌龙与抢救：用户把 Merge 点成 Close——**关 PR 不丢代码**，`git fetch origin pull/N/head` 捞回分支 + PATCH state=open 重开；本地 main 忘了 pull 导致 "Already up to date" 假象——**合并前先 fetch 同步**；
> ~~未考科目显示 0~~ ✅（PR #34 合并，2026-12-21，用户亲手合并）：卡片成绩表显示全部科目（未考行 0+未考标，只有改没有删，保存走 POST 变真实行）+ 列表 avg=null 显示 0+未考；**数据层不造假行**——门数/平均分/排名仍只算真实成绩，"没考显示 0"是显示层便利，统计上"没考"≠"考了 0 分"（否则全班平均被未考学生拉低）；显示层合并的 computed 形态：subjects 全集 map 补缺 + 孤儿行兜底；测试教训：断言 `not.toContain('暂无')` 被状态徽章"暂无成绩"误伤——**断言范围要对准目标元素（td 级），别扫整行文本**；
> ~~成绩操作成功气泡~~ ✅（PR #35 合并，2026-12-21，用户亲手合并）：所有成绩操作成功后绿色 ✅ 气泡（如"成绩已保存：数学 95 分"），2.5 秒自动消失；setTimeout + clearTimeout 组合是前端"临时反馈"标准套路——连续操作重置计时器防叠泡、beforeUnmount 清理防"组件销毁后定时器摸已卸载组件"；测试用 vi.useFakeTimers 假时钟快进 2.5 秒验证自动消失（不用真等）；**成功绿色/失败红色，颜色即语义**——静默成功是最常见的 UX 缺口；
> ~~分页 total 虚增热修~~ ✅（PR #36 合并，2026-12-21，用户报障 + 亲手合并）：现象=6 个学生页码显示 32 人、后面页全空；根因=query_students 的 total 子查询 `SELECT s.id ... LEFT JOIN scores` **漏 GROUP BY**，一人多行成绩被数成（学生×成绩）对数——潜伏 bug，初始 0 分+多科目上线后才显形（以前每人一条碰巧正确）；修复=子查询补 `GROUP BY s.id` 一行 SQL；取证姿势：直接打接口比对 total 与实际行数，page=N 空行复现；**"以前正确"≠"代码正确"——只碰巧覆盖的路径迟早爆**；回归测试锁死三场景（多科生/科目筛选/搜索）；插曲：科目筛选 total=2 是"人员名单"口径（没考的也在名单，avg 空）——**修 bug 前先确认口径，别把正确行为当 bug 修**；又见 10 个 OperationalError 重跑全过 = 云库抖动非代码 bug；
> ~~全科目一览 + 未考去字样~~ ✅（PR #37 合并，2026-12-21，用户亲手合并）：导出第 8 表「全科目一览」= 界面卡片的 Excel 版（行=全部在读学生，列=全部科目，没考写 0）——**录入视图与统计视图分工**：一览表给人看/补录，热力图/排名只算真实成绩；用户追加决策"未考不要汉字标注，0 就是 0"——卡片/列表/Excel 三处统一只显示 0（保留未考行灰色淡显作视觉暗示）；修改已推送的 PR 时 PATCH 标题描述即可，push 后 CI 自动重跑；导出验收姿势：下载 xlsx 用 openpyxl 核对 sheetnames 与矩阵内容；
> ~~卡片加载失败韧性~~ ✅（PR #38 合并，2026-12-21，故障复盘产物）：2026-12-21 云库断连事故——接口全挂（点击无响应）+ 卡片成绩拉取失败 → profileScores 空 → 显示层"未考 0"把全部科目渲染成误导性的 0，用户以为成绩丢了；修复 = handleProfile try/catch 立失败标 + 卡片红色"⚠ 加载失败"横幅、不渲染成绩行（删学生/历史不受影响）；**设计准则：便利性（没考显示 0）不能牺牲诚实性（加载失败必须明说）**——显示层 0 的必要补丁；顺手修了 handleProfile 无 try/catch 的裸 Promise（断连时 unhandled rejection）；取证姿势：断连时先打接口确认（30 秒超时），再对比 subjects/scores 的 id 类型值排除数据问题；
> ~~公开大屏视图~~ ✅（PR #39 合并，2026-12-22，用户亲手合并）：免登录 /bigscreen（深色大字号原生 JS 静态页，60 秒自动刷新）+ /api/public/summary（聚合 API）——**公开/私有路由分层**：门卫钩子按 PUBLIC_PREFIXES 白名单豁免（集中一处防误开），私有面纹丝不动（测试锁死 401）；**公开面只暴露聚合数据（班级名+平均分），测试断言响应里查不到任何学生姓名**；统计 SQL 抽进 helpers（query_class_stats/query_heatmap）单源化 + 同源验证测试（公开 summary 与登录版接口输出逐字段一致）——消灭"两份 SQL 改漏一份"的口径漂移隐患；Flask 模板 render_template 首次启用（templates/ 目录）；Flask debug 的 watchdog 重载器在切分支/杀进程时会反复自启——**端口半死状态要等重载器彻底退出再验**；
> ~~大屏扩充~~ ✅（PR #40 合并，2026-12-22，用户亲手合并）：大屏 2 卡→4 卡（新增各科平均分排行 + 分数段分布色条）；/api/public/summary 增加 subjects/bands 字段；**单源化模式成型**：query_subject_stats/query_distribution 也抽进 helpers，四个统计端点（classes/subjects/heatmap/distribution）全部单源 + 同源验证测试全覆盖——新统计需求的标准姿势 = helpers 写一份 SQL + 各视图引用；公开面安全边界重申：扩充后 summary 依旧查不到任何学生姓名（测试锁死）；
> ~~单科状元榜~~ ✅（PR #44 合并，2026-12-22，用户亲手合并）：GET /api/champions（第 7 个蓝图）+ 状元榜板块 + ChampionsPanel 组件（扁平列表前端分组，并列得主同组并排；失败重试提示沿用韧性模式）；**SQL 分组取最值的窗口函数解法**：RANK() OVER (PARTITION BY 科目 ORDER BY 分数 DESC) 外层取 rk=1——同分并列天然都上（RANK 并列同号），对比子查询解法一遍扫完且与 /api/rank 套路一脉相承；**四闸 CI 首秀全过**（pyflakes + ESLint + vitest + pytest 首次全体同台）；
> ~~卡片班内排名~~ ✅（PR #45 合并，2026-12-22，用户亲手合并）：GET /api/students/<name>/scores 每行加 class_rank——RANK() OVER (PARTITION BY 科目, 班级) 子查询按 (学生，科目) 关联取 rk；**PARTITION BY NULL 自成一组**（未分班学生组内排名）；前端灰色"班内第N"徽章（未考 0 行不显示——数据库没行没名次）；线上实测 O'Brien 六科 rank=1/2/3/1/9/2（英语 9 名说明班里 9+ 人考过，口径真实）；**老测试零波及**：新字段是增量、旧断言不比较全字段——加字段式变更的成本最低；
> ~~卡片名次一览~~ ✅（PR #46 合并，2026-12-22，用户亲手合并）：卡片概要区"🏅 名次一览：参赛 N 科 · 冠军×N · 最好第N / 最差第N"——由 class_rank **前端 computed 聚合，零后端改动**；未考 0 行不计（无 class_rank 即无名次）；无名次数据整行隐藏；**在已加字段之上做聚合视图是成本递减的**——#45 的数据直接复用；
> ~~导出班内排名~~ ✅（PR #47 合并，2026-12-23，用户亲手合并）：导出 Excel 两张表末列加「班内排名」——学生成绩表综合口径（RANK PARTITION BY class_id ORDER BY AVG DESC NULLS LAST，外层 WHERE avg IS NOT NULL 挡无成绩者）、成绩明细表单科口径（与卡片 class_rank 同一条 SQL）；**多一列不影响导回**（导入按表头名匹配列，排名列自动忽略，带排名列重导入 failed==0 有测试锁死）；**三连测试翻车的教训全是同一类**：断言期望按"注释里的想象数据"写而非 fixture 真实数据——①丙在二班不是全员未分班（班内排名=班内比，二班独一人就是第1，恰好实证 PARTITION 隔离）②丁有自动挂的综合 0 分（平均分 0 不是 NULL，照样有名次；未分班 NULL 自成分区）③test_api 的 fixture 会播种种子甲（综合80 未分班）——**写断言前先核对 seed 实际长了什么样**；
> ~~导出排名总览表~~ ✅（PR #48 合并，2026-12-23，用户亲手合并）：导出第 9 表「班内排名总览」，班级区块式（方案 A 用户选定）——每班一块（班名标题+表头+名次矩阵），未分班归"未分班"块排最后；**零新增 SQL**：单科名次复用 #47 detail 查询的 rk、块内排序复用 rank_by_name——好查询是资产，换个摆法就行；**教训立即复现**：写测试又两次按想象数据断言（乙没考数学却给它填名次）——#47 教训刚入册就抓到现行，重算 seed 后修正；openpyxl 读回短行会补齐到整表最大列数（单格标题行带尾随 None）；无学生的班不出空壳区块；
> ~~总览排序口径修正~~ ✅（PR #49 合并，2026-12-23，用户亲手合并）：#48 验收发现"综合列第 1 的人坐最后"——排序用平均分口径、综合列显示单科口径，两个"综合"同屏打架；用户拍板**排序跟综合列走（所见即所排）**：sort key 从 rank_by_name 改为 rank_map[(姓名,"综合")]；**新教学点双连**：①中文姓名兜底排序按 Unicode 码点（"乙"U+4E59 < "甲"U+7532），不是拼音序——真实产品要拼音序需 pypinyin；②`git push` 网络抽风静默失败 + `| Select-Object` 管道吞掉报错 → 422 head invalid——**管道截取会吃掉 stderr 失败信号，推送后用 git ls-remote 验证才是证据**；
> ~~按班筛选导出~~ ✅（PR #50 合并，2026-12-23，用户亲手合并）：GET /api/export?class_id=N（0=未分班，缺省=全量老行为零变化）——明细五表（学生成绩/变更历史/成绩明细/全科目一览/排名总览）跟班筛，统计四表保持全校口径（用户选定）；文件名带班名、不存在的班 404；**query_students 的 class_id 约定（#24 埋的种子）零改动复用**；**抓到潜伏的第二数据源**：全科目一览当年单独重查全量学生不走主名单，筛班立刻现形（第 8/9 表不跟筛）——同一份数据在一个函数里只该有一个来源，改复用筛选名单一处修正带活两表；老朋友"想象列序"再现：排名表首列是名次不是姓名；
> ~~导出范围下拉~~ ✅（PR #51 合并，2026-12-23，用户亲手合并）：#50 的前端入口——导出按钮旁范围下拉（全部/各班/未分班），exportUrl computed 按 exportClassSel 动态拼链接，默认""= 老链接原样零波及；**导出走 &lt;a&gt; 链接（浏览器自带认证+Content-Disposition 下载）所以只需动态 :href，api.js 零改动**；声明式哲学：链接是状态的函数，computed 自动跟随，不手动"设置"；复用 App 统一持有的 classes 清单（班级管理建新班下拉立即有）；合并后重建 dist（前端改动必须 rebuild——dist 不入库）；
> ~~名次趋势图~~ ✅（PR #52 合并，2026-12-23，用户亲手合并）：学生卡片折叠式"📈 名次走势"——**时光机回放**：逐条应用 score_history 审计事件维护全班当前分，目标学生每条有效变动算一次名次（rank = 1 + 比他分高的人数，RANK 语义）；事件白名单 {录入,导入,更新,删除} + label 匹配（无 label 老式"更新"= 综合科；转班事件带班名 label 靠 action 白名单挡住）；比较池 = 当前同班（IS NOT DISTINCT FROM 处理 NULL 归组）；**快照会过期，流水永不过时**——不在库里存名次冗余，任何时刻的排名都可复原；前端懒加载折叠（挂载即拉打穿 10 个老测试 → 承认"第 4 个并行请求"本身不对而非改测试）；**新坑入册**：①beforeUnmount 写进 methods = 普通方法永不被调用（Options API 钩子必须顶层）——潜伏至今的定时器泄漏顺手修掉；②动态 import 的 echarts 模块对象存 data() → Vue 响应式代理读 __v_isShallow 炸 mock——模块是"说明书"不是"数据"，缓存放组件顶层不进 data（catch 里打日志实证定位，不靠猜）；
> ~~成绩唯一约束~~ ✅（PR #53 合并，2026-12-23，用户亲手合并）：**真实事故修复**——用户报"英语第 11 名但全班才 6 人"；三步取证（全量扫描定位 → 查库发现孙七·英语 7 行重复 id 连号 → 审计流水实锤同一秒 7 条"录入"）；根因 = "先查后插"检查竞态（TOCTOU）+ 无唯一约束 + 前端按钮可连点；**三层防戹**（用户选定全套）：数据库唯一索引 ux_scores_student_subject（迁移同键保留 id 最新去重，幂等可重跑）+ 四处 DELETE+INSERT 统一 db.upsert_score（INSERT ON CONFLICT DO UPDATE 原子写，竞态窗口归零，PG/SQLite 3.24+ 方言一致）+ 前端 busy 锁；**方法论沉淀：报障先取证不猜（接口扫描→查库→审计还原案发时刻），修在离数据最近的一层；审计流水从功能变成福尔摩斯**；顺手修：加成绩成功提示永远显示"科目"（subjectNameOf 在清空之后调用）；
> ~~密码可修改~~ ✅（PR #54 合并，2026-12-24，用户亲手合并）：登录密码从写死的 env 升级为可在线修改——新表 settings（key-value，键 admin_password 值 SHA-256 哈希），**读取规则 = 表优先 env 兜底，没改过 = 老行为零破坏**；PUT /api/password 三关校验（旧密码 401/长度 400/通过 200），门卫钩子 check_password() 每请求现读 = 立即生效；前端"⚙ 设置"板块三栏表单 + busy 防连点；**Basic Auth 协议坑当场复现**：改密后浏览器缓存旧凭据全 401 → 弹登录框重输（测试里 fixture 的旧证件被门卫拒之门外）；**配置系统的标准形态**：key-value 表 + 读时兜底 + 现读生效，以后一切配置项都往 settings 放；教学边界：SHA-256 无盐快哈希够教学，真实生产要 bcrypt/argon2 加盐慢哈希；
> ~~班级报告页~~ ✅（PR #55 合并，2026-12-24，用户亲手合并）：新板块"📄 班级报告"——helpers.query_class_report 单源聚合（概要/各科均分+并列冠军 RANK 语义/分布限本班/名次表综合口径），一条函数管全部口径防打架；前端 ClassReport（班级下拉自拉清单 + ECharts 柱状图 + 色条分布 + 名次表无成绩"—"）；**新功能是老代码的照妖镜**：报告分布测试当场揪出 #39 时代 /api/stats/distribution 的 COUNT(*) 老坑——LEFT JOIN 后一人多行，多科学生在自己档位被数重（甲两科把"良好"数成 2，潜伏至今因老测试学生恰好单科）；COUNT(DISTINCT s.id) 两处同修 + 回归锁死；
> ~~SQLite 后端回归验证~~ ✅（PR #56 合并，2026-12-24，用户亲手合并）：方向 = 清双后端方言的账——**近期 SQL 全是 PG 写法，134 个测试却从未在 SQLite 上跑过**（而 SQLite 是免费托管平台的回退部署路径）；实测本机 SQLite 3.45.3 已原生支持 RANK 窗口函数/NULLS LAST/ON CONFLICT/IS NOT DISTINCT FROM（分别 3.25/3.30/3.24/3.39 引入）→ **预期中的"方言修复"为零，真正的挡路者是测试设施自己**（conftest 的 TRUNCATE...RESTART IDENTITY 和 DROP SCHEMA CASCADE 全是 PG 专有）；conftest 升级双后端感知，22 个测试文件零改动（fixture 名 test_schema 保留）；**TEST_BACKEND 开关的注入时机 = import db 之前预置空 DATABASE_URL**——dotenv 的 override=False 特性见到键已存在就放弃加载 .env（"先占好座位，后来的就不挤进来"）；SQLite 清表 = DELETE 逐表 + 清 sqlite_sequence：外键开着必须子表先行（scores→students→classes）、对齐 RESTART IDENTITY（"综合科目 id 恒为 1"的老断言依赖它）、sqlite_sequence 表要等第一次自增插入后才诞生（先查 sqlite_master 再删）；**SQLite 模式全量 134 测试 4.26 秒全绿（PG 下 12-15 分钟）**——本地文件库快两个数量级，快速迭代利器，运行方式已入 README/DEPLOY；PG 全量回归首轮 1 failed + 49 errors 全是 fixture 层 psycopg2.OperationalError（Neon 抖动标准画像，探针单测确认窗口后重跑），重跑途中用户嫌慢砍掉本地预检改以 CI 为权威门禁——**网络抖动窗口期，本地全量 PG 预检可降级为"CI 代跑"**；顺手把 README 测试数字纠正为实测（快档 123/全量 134/前端 92，"文档数字现场核对"第三次入册）；小坑：bash 的 <<< herestring 喂 git credential fill 在 PowerShell 报"reserved for future use"——**bash/PowerShell 的字符串喂法互不通用**；验证哲学：TEST_BACKEND 是否真生效不能靠"测试过了"推断（PG 上跑也一样绿），要 print db.BACKEND + 耗时对照实证；
> ~~导出按科目筛选~~ ✅（PR #57 合并，2026-12-24，用户亲手合并）：#50 按班筛选的另一半——GET /api/export 增可选 subject_id（缺省老行为零变化、不存在 404、与 class_id 正交叠加），**明细五表跟筛、统计四表全局**与班筛完全对称；要点三连：①学生成绩表的「班内排名」列随科目筛选从综合口径切到该科单科口径——**所见即所排（#49 教训第一次跨 PR 复用）**；②班/科双筛的 WHERE 从"replace 同一锚点"改成条件列表一次拼接——**两个功能要往同一位置插话时，把机制改成排队发言，而不是让后到的碰运气**；③明细查询提前到学生成绩表之前——ws1 单科排名列与明细/一览/总览共用一份数据（单源复用，好查询是资产）；测试教训：排名总览标题检测的 `r[1] is None` 启发式在三列布局正常，缩成单科一列后学生行 `(丙, None)` 也被误判成标题——**借来的断言先问"前提还成立吗"**；前端坑二连复现：动态 option 必须 `option.setSelected()`（setValue 按值匹配不稳），且 `setSelected(false)` 取消选中不会让 v-model 回空串——要选中"全部"那个 option；导回兼容护栏：**表头名一个字符都不能改**（"平均分"改"数学·平均分"会让导入的表头匹配失灵回退到位置猜测）——Excel 导出的表头是导入协议的一部分；
> ~~学生对比雷达图~~ ✅（PR #58 合并，2026-12-24，用户亲手合并）：新板块「⚖ 学生对比」——4 个下拉选 2~4 人，ECharts radar 同图叠加 + 各科对照表；**后端零改动的纯前端聚合**：数据全部来自既有接口（fetchStudentScores 一人一请求 Promise.all / fetchSubjects 当轴 / 全量学生清单当选项）——**组件边界划对了，新视图是免费的**（与 #16 复用 HistoryPanel 同一原理）；**未考科目 = null 断点不画 0**（#38 诚实性教训的图表版：缺口 = 没考，`??` 只放过 null/undefined 所以真实 0 分照画——没考和考砸在图上分得清）；工程细节三件：①图容器在 v-if 里，init 前先 `await this.$nextTick()`（refs 时序防御，顺手补了 ClassReport 同款潜在竞态的思路）；②beforeUnmount 顶层 dispose + echarts 模块缓存组件顶层（#52 双教训第 3 次复用，已成肌肉记忆）；③名单一变全量重拉不搞缓存——**对比视图宁可多等也要新鲜**；测试三坑：option 文本带后缀要按 value 匹配、断言先想清设计语义（换人=全量重拉不是只拉新人）、多次 setOption 后断言要取最近一次调用（.find 拿到的是第一版旧状态）；
> ~~批量录分工作台~~ ✅（PR #59 合并，2026-12-25，用户亲手合并）：新板块「✏️ 批量录分」——选班+选科整班行行录，**事务边界学 #2 导入的逐行容错**（合法行独立提交、非法行进 failed 报告；一行错全回滚对录分太苛刻）；后端 2 接口：GET 班科现况一次 SQL（名单+已有分+班内排名——**前端 N 个并行请求打慢链路的正解是一次往返**）、POST 逐行容错返回 {total, saved, failed}；**落库逻辑抽 _save_one_score 单源**——审计"录入/更新"分流 + upsert，单条 POST 与批量共用（同一份数据逻辑只该有一个来源，#57 教训第一时长效化）；前端两处精细化：①**只提交有改动的行**——预填同值不重发，防"更新 80→80"审计噪音（预填 + 全量提交的组合会污染审计表，这是设计时就该想到的连锁反应）；②留空 = 不写（未考不是 0 分，#34 老决策贯穿到新功能）；测试立功抓真 bug：`load()` 开头清 result，而保存成功后恰会调 load() 刷新——**成功提示刚设置就被自己的刷新抹掉；状态清理跟着语义事件走（换班/换科），不跟着技术动作走（重拉）**；
> ~~科目权重加权平均~~ ✅（PR #60 合并，2026-12-25，用户亲手合并）：subjects 第 7 次加列（weight REAL DEFAULT 1.0，双方言，DEFAULT 回填老行为 1）；**零破坏靠默认值设计而非兼容层**——权重全 1 时 W_AVG = SUM(score×weight)/NULLIF(SUM(weight),0) 退化为算术平均，迁移上线那一刻全站数字一个不变（既有 142 测试零改动全绿 = 平滑过渡的实证）；口径纪律三条：①未考科目权重不进分母（"没考≠0 分"加权版）②单科视图全部免疫（单科平均里权重约掉，热力图/科目统计/状元榜不动）③受影响视图（学生均分/综合排名/班级统计/分布/审计旧平均）同一次切换防口径打架；SQL 片段常量 W_AVG 收进 helpers 单源；**开发中两次当场翻车**：①科目筛选的 AND 追加到了后拼的权重表 JOIN 上（#57 教训入册当天就被自己复现——**教训的保质期靠复述维持**）；②班级统计改 SELECT 漏加 w JOIN（no such column 当场暴露——改 SQL 时 SELECT/JOIN/GROUP BY 三件套要一起看）；测试侧又见"想象数据"（班级统计按'先人后班'断言，实际是整班成绩行直接平均——#47 教训第 N 次，写断言前先核对口径归属）+ 变量名名不副实（dist_before 取在 set_weight 之后）；
> ~~一键重启脚本~~ ✅（PR #61 合并，2026-12-28，用户亲手合并）：restart-server.ps1——运维债变现（12-25 收官时杀旧服务器触发 watchdog 自旋 × Neon DNS 抖动双巧合阵亡 + 双代进程 PID 考古）；四步流水：**精确杀旧**（CIM 按命令行匹配 server.py——绝不无差别 Stop-Process python\*，红线用测试锁死：只扫非注释行，注释可提及红线本身）→ 可选重建 dist → Start-Process 独立起服 → **探活三连**（前端 200/401 都算活——改过密码不误报；无凭据 API 必须 401 = 门卫在岗；大屏 200），失败提示最常见原因（Neon 抖动重跑即可）；实跑两轮验证：第一轮清掉双代僵尸 + 半死端口，第二轮稳态恰好一对父子进程；**新工具坑入册：PS1 脚本必须 UTF-8 with BOM**——PS5.1 读无 BOM 文件按 ANSI，中文注释的 UTF-8 字节被 GBK 拆到炸语法解析（隐形字节三兄弟 BOM/零宽/行尾家族再添一员）；**PowerShell 5.1 对无 charset 的 JSON 响应按 ISO-8859-1 解码**——中文科目名乱码导致过滤失败、URL 带空 id 打出 405（curl 不解码字节所以能看到真数据——两个工具行为不同，取证时别只信一个）；curl.exe 传 JSON 双引号要 `\"` 转义（命令行解析器吃引号）；
> ~~代码卫生检查~~ ✅（PR #41 合并，2026-12-22，用户亲手合并）：pyflakes 全量扫描立功——**P0 潜伏 bug：Blueprint 拆分时 scores/students 丢失 import psycopg2，except 兜底分支一触发就 NameError**（187 个测试全绿也抓不到，因为从没触发过 DB 异常——静态检查补上了运行时测试的盲区）；修复 + test_hygiene.py 回归（monkeypatch 假连接模拟 DB 故障，断言 500 而非崩；TESTING=True 时 Flask 重抛异常，测试内临时关掉模拟生产）；清理 6 个测试文件的未使用 import——**批量清理必须 pyflakes 复扫当安全网**（第一轮把还在用的 import db 误删了，复扫当场报 undefined）；流程乌龙：忘切分支提交直接落在本地 main——纠正三步（提交处建分支 → reset --hard origin/main 回退 main → 切分支推送），**main 纪律：功能永远走 PR**；
> ~~pyflakes 纳入 CI~~ ✅（PR #42 合并，2026-12-22，用户亲手合并）：独立 lint job（pyflakes 扫 server/helpers/db/blueprints/tests）——把 #41 的教训固化成质量门禁：**测试管行为，lint 管卫生，双闸**；此后任何 PR 引入未使用 import / undefined name → CI 直接红灯；lint job 放在 frontend/backend 之前（最快失败）；
> ~~前端 ESLint 纳入 CI~~ ✅（PR #43 合并，2026-12-22，用户亲手合并）：ESLint 10 + eslint-plugin-vue（flat/essential 防错规则，不带风格噪音）+ npm run lint 进 CI frontend job——**前后端双静态闸对齐**；首扫 84 个 error 里 83 个是环境误报（global/File/fetch/FormData/定时器等运行时全局）→ 平面配置的 languageOptions.globals 声明归零，1 个真问题（未使用变量）修复；**教训连续两次**：忘切分支提交直接落本地 main——标准三步纠正（提交处建分支 → reset --hard origin/main 回退 → 切分支推送），后续把"建分支"放在任何 git add 之前执行；
> ~~学习科目一期~~ ✅（PR #12 合并，2026-12-14）：subjects 表 + scores.subject_id 列（第 6 次加列迁移）+ 默认科目"综合"承接全部老成绩（幂等：subjects 空表才插、UPDATE 只碰 NULL 行）；科目接口 + 录分带科目（label 审计带科目名）+ 表单科目下拉；教训：conftest 普通函数要显式 import（fixture 才自动注入）、TRUNCATE 清单要跟着新表走（漏了 subjects 导致跨测试残留）、赋值分支漏一个变量（UnboundLocalError 被测试当场抓获）；
> ~~学习科目二期~~ ✅（PR #13 合并，2026-12-14）：学生列表按科目算分（subject_id 在 JOIN 条件里限定，JOIN 参数排在 WHERE 参数前——参数顺序踩过一次）+ 各科平均分对比图（第三张图，动态 import 不变）；测试教训：fixture 注释和代码不一致（"丙在三班"但代码全放三班）——测试数据错比实现错更隐蔽；
> ~~成绩明细的科目进出~~ ✅（PR #14 合并，2026-12-14，用户首次手动完成两步式合并按钮）：成绩的身份从"一个学生一条"升级为"（学生, 科目）一条"——导入按此键覆盖旧分（老逻辑的"每人一条"被当作退化情况自然兼容）、导出"导入模板"sheet 换成可回导的"成绩明细"、改分接口可选 subject_id 只动指定科目；教训：**种子数据要跟着数据模型升级**——seed_students 播的还是 NULL subject_id 的老结构成绩，导致（学生,科目）覆盖逻辑找不到旧分（审计 old=None），播种函数补上 subject_id=综合 后 41 个相关测试全过；
> ~~导入支持班级列~~ ✅（PR #5 合并，2026-12-09）：可选第三列自动建班 + 转班审计；
> 学生转班：开发完成待合并（feature/transfer，45+43 测试全绿）——PUT /api/students/<name>/class，0=未分班，同班无操作不写审计，转班走 old_label/new_label 文本审计；
> 审计表扩展一课：old_value/new_value 是分数的 REAL 列，班名等文本变更**加列**（old_label/new_label）而不复用数值列——历史语义不被污染；GitHub 推送间歇被墙：指数退避重试（30s→5min→10min），最晚隔夜必通
> 调试教训·图表篇：①集成测试会暴露组件 mock 缺新路由（分诊台按序匹配，特定路由须排在通用路由前）；②测试等待条件若与初始渲染状态撞车会提前放行，改等组件状态（loading）更可靠；③jsdom 无 canvas，真 ECharts 每帧报错，须 vi.mock 替换；
> CI 排障案例：同分支 push + PR 两事件同时触发两份 pytest → 抢同一 score_test schema 死锁；修法 = concurrency 排队 + 组键用 github.head_ref || github.ref_name

1. **认证补完**：refresh token 机制（现在 JWT 2 小时过期即踢出登录，体验会突兀）+ Session/Cookie 对照理解
2. **rebase 与团队场景深化**：会解冲突了（merge 流），但 rebase 工作流、真实的 code review 双向讨论没走过
3. **E2E / Docker / 域名 HTTPS**：三个"下次项目遇到再学"的进阶项

（记账本相关的小遗留条目已随项目退役一并移除。）
