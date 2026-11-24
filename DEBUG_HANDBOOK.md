# 数据库 Debug 手册

> 学生成绩管理系统训练项目沉淀。每个案例按「背景事实 → 出错过程 → 修复 → 验证」四段式记录。
> 遇到报错先来查这本手册。

## 排查总原则（先读这个）

1. **先复现，再动手**：能让 bug 稳定出现的操作序列记下来，改完必须按同样序列回归。
2. **报错不是敌人**：`IntegrityError`、`OperationalError` 是数据库在告诉你违反了哪条规则，先读懂再改。
3. **间歇性 bug 问条件**：别问"哪里错了"，先问"什么条件下错、什么条件下不错"。
4. **改数据的事务里操作**：危险操作先想好 rollback 怎么救。

---

## 案例一：FOREIGN KEY constraint failed（外键顺序错误）

### 现象
删除任何有成绩的学生，必定报错：
```
删除失败，已回滚：FOREIGN KEY constraint failed
```

### 背景事实
- `students` 表：`id` 是主键
- `scores` 表：`student_id REFERENCES students(id)`，含义是"这条成绩属于哪个学生"
- 数据库强制规则：`student_id` 的值必须指向 `students` 表里真实存在的 `id`
- 本项目用 `PRAGMA foreign_keys = ON` 打开了外键强制检查（SQLite 默认不开）

### 出错过程
1. 先执行 `DELETE FROM students WHERE id = ?` → 学生被删
2. `scores` 表里该学生的成绩还在，`student_id` 指向了不存在的 id
3. 数据库拒绝执行 → `IntegrityError: FOREIGN KEY constraint failed`
4. 因为异常被 `except` 捕获并 `rollback()`，数据没有被删一半

### 修复
调换两条 DELETE 的顺序：先删子表（scores），再删父表（students）。

### 验证
- 删有成绩的学生 → 成功
- 删没成绩的学生 → 也成功
- 两个场景都要测。

### 规律
**凡是"先删 A 报外键错"的，基本都是别处的数据引用着 A。先清引用方，再删被引用方。**

---

## 案例二：数据间歇性丢失（漏写 commit）

### 现象
录入成绩显示成功，退出重进后有时消失、有时还在。

### 背景事实
- 写操作（INSERT/UPDATE/DELETE）的改动先处于"待确认"状态
- `conn.commit()` 之后才真正写入数据库文件
- commit 之前关闭连接（`conn.close()` 或程序退出），待确认改动被丢弃

### 出错过程
1. 录入成绩 → `INSERT` 执行 → 改动处于待确认状态
2. `add_score` 里漏写 `conn.commit()`
3. 用户直接退出 → 待确认改动被丢弃 → 成绩丢失

### 为什么"间歇"
其他函数（添加学生、删除学生）里有 `commit()`。如果录完成绩之后做了这些操作，它们的 commit 会把待确认的改动一起保存。所以丢不丢取决于录完成绩之后做了什么 —— 这正是它难以被发现的原因。

### 修复
写操作之后立即 `conn.commit()`。

### 验证
录入成绩 → 直接退出 → 重进 → 成绩必须在。

### 规律
**"改了却没存"先查 commit；"有时存有时丢"画操作时序图，标出每一步谁 commit 了。**

---

## 案例三：SQL 注入（字符串拼接）

### 现象
添加名字带单引号的学生（如 `O'Brien`）：
```
sqlite3.OperationalError: near "Brien": syntax error
```
程序整体崩溃（`except` 只捕了 `IntegrityError`，没捕 `OperationalError`）。

### 背景事实
- SQL 是文字字符串，数据库按语法解析执行
- SQL 语法用单引号 `'` 标记文字的开头和结尾
- 拼接写法：`f"INSERT INTO students (name) VALUES ('{name}')"`

### 出错过程
`name = O'Brien` 拼出：`VALUES ('O'Brien')` → `'O'` 被解析成完整文字，`Brien'` 是语法残留 → 解析失败。

### 更严重的后果（注入攻击本质）
用户输入直接成为 SQL 命令的一部分。输入：
```
x'); DROP TABLE students; --
```
拼出的命令变成两句：插入一个学生 + 删除整张学生表。用户能执行本不该有的命令。

### 修复
改回参数占位符：
```python
conn.execute("INSERT INTO students (name) VALUES (?)", (name,))
```
SQL 文字和数据分开传递。驱动把数据当作一整段普通文字放进列里，不会解析成 SQL 命令。任何字符（引号、分号）都安全。

### 验证
添加 `O'Brien`、录入成绩、查询显示，全部正常。

### 规律
**SQL 里永远不出现 f-string / + 拼接的用户输入。只有一种正确写法：`?` 占位符。**

---

## 附录：本项目更早的 Python 层三案例（第一阶段 Debug 轮）

| 错误类型 | 现象 | 修复 |
|----------|------|------|
| 语法错误 `SyntaxError` | 程序一行不跑，报错指到行号 | 按报错行号和 `^` 位置改 |
| 运行时错误 `ZeroDivisionError` | 空成绩列表求平均时崩溃 | 除法前判空 |
| 逻辑错误 | 不崩溃，校验条件永远为假，脏数据入库 | 人工推演条件真假（`and`/`or`） |
