<!-- 根组件：编排中心。搜索/分页都由服务端完成，前端只发送参数、消费信封。 -->
<template>
    <div class="app">
        <!-- 左侧导航：点谁显示谁，一次只聚焦一个板块 -->
        <aside class="sidebar">
            <h1>📊 成绩系统</h1>
            <button
                v-for="sec in sections"
                :key="sec.key"
                class="nav-btn"
                :class="{ active: activeSection === sec.key }"
                @click="activeSection = sec.key"
            >
                {{ sec.icon }} {{ sec.label }}
                <span v-if="sec.key === 'trash'" class="nav-count">{{ trash.length }}</span>
            </button>
        </aside>

        <main class="content">
            <p v-if="message" class="msg">{{ message }}</p>
            <p v-if="loading">正在从接口加载数据...</p>

            <template v-if="!loading">
                <!-- 成绩管理（默认板块）：增删改查 + 筛选排序 + 导出 -->
                <section v-if="activeSection === 'grades'">
                    <AddForm :classes="classes" :subjects="subjects" @refresh="refresh" />

                    <!-- v-model 输入关键字；watch 里做了 300ms 防抖后再搜索 -->
                    <input
                        v-model="keyword"
                        class="search"
                        placeholder="输入姓名关键字，实时筛选..."
                    >

                    <div class="filters">
                        <!-- 班级筛选：value 绑定真实 id（数字），"" = 全部，0 = 未分班 -->
                        <select class="class-filter" v-model="classFilter" @change="onClassFilter">
                            <option value="">全部班级</option>
                            <option v-for="c in classes" :key="c.id" :value="c.id">{{ c.name }}（{{ c.count }} 人）</option>
                            <option value="0">未分班</option>
                        </select>

                        <!-- 排序：value 是 "字段-方向" 组合，refresh 里拆开传参 -->
                        <select class="sort-select" v-model="sortSel" @change="onSortChange">
                            <option value="name-asc">排序：姓名</option>
                            <option value="avg-desc">平均分 高→低</option>
                            <option value="avg-asc">平均分 低→高</option>
                            <option value="count-desc">门数 多→少</option>
                        </select>

                        <!-- 科目维度：选定科目后，门数/平均分只算该科（后端 JOIN 条件限定） -->
                        <select class="subject-filter" v-model="subjectSel" @change="onSubjectChange">
                            <option value="">全部科目</option>
                            <option v-for="s in subjects" :key="s.id" :value="s.id">{{ s.name }}（{{ s.count }} 条）</option>
                        </select>

                        <span v-if="refreshing" class="refreshing">⟳ 同步中...</span>
                    </div>

                    <StudentList
                        :students="students"
                        :classes="classes"
                        :subjects="subjects"
                        :current-subject="currentSubjectName"
                        @remove="handleRemove"
                        @update="handleUpdate"
                        @history="showHistory"
                        @transfer="handleTransfer"
                        @profile="handleProfile"
                    />

                    <!-- 分页控件：边界时按钮自动禁用（:disabled） -->
                    <div class="pager" v-if="totalPages > 0">
                        <button :disabled="page <= 1" @click="goPage(page - 1)">← 上一页</button>
                        <span>第 {{ page }} / {{ totalPages }} 页 · 共 {{ total }} 人</span>
                        <button :disabled="page >= totalPages" @click="goPage(page + 1)">下一页 →</button>
                    </div>

                    <!-- 导出用 <a> 链接而非 fetch：浏览器对链接会自动带上缓存的基本认证凭据，
                         并按 Content-Disposition 直接弹出下载 -->
                    <a class="export-btn" href="/api/export">📥 导出 Excel</a>
                </section>

                <!-- 图表分析 -->
                <section v-else-if="activeSection === 'charts'">
                    <ChartPanel />
                </section>

                <!-- 批量导入（导入会自动建班，完成后班级清单也要刷新） -->
                <section v-else-if="activeSection === 'import'">
                    <ImportPanel @changed="onClassesChanged" />
                </section>

                <!-- 班级管理 -->
                <section v-else-if="activeSection === 'classes'">
                    <ClassManager :classes="classes" @changed="onClassesChanged" />
                </section>

                <!-- 科目管理（增删会改科目下拉和筛选器，changed 里一并重拉） -->
                <section v-else-if="activeSection === 'subjects'">
                    <SubjectManager :subjects="subjects" @changed="onSubjectsChanged" />
                </section>

                <!-- 回收站 -->
                <section v-else-if="activeSection === 'trash'">
                    <TrashPanel
                        :trash="trash"
                        @restore="handleRestore"
                        @purge="handlePurge"
                    />
                </section>
            </template>

            <!-- 历史弹窗：浮层，不属于任何板块 -->
            <HistoryPanel
                v-if="historyFor"
                :name="historyFor"
                :records="historyList"
                @close="historyFor = null"
            />

            <!-- 学生详情档案弹窗：浮层，不属于任何板块 -->
            <StudentProfile
                v-if="profileName"
                :student="profileStudent"
                :scores="profileScores"
                :records="profileHistory"
                @close="profileName = null"
            />
        </main>
    </div>
</template>

<script>
import AddForm from './components/AddForm.vue'
import StudentList from './components/StudentList.vue'
import TrashPanel from './components/TrashPanel.vue'
import HistoryPanel from './components/HistoryPanel.vue'
import StudentProfile from './components/StudentProfile.vue'
import ChartPanel from './components/ChartPanel.vue'
import ImportPanel from './components/ImportPanel.vue'
import ClassManager from './components/ClassManager.vue'
import SubjectManager from './components/SubjectManager.vue'

export default {
    components: { AddForm, StudentList, TrashPanel, HistoryPanel, StudentProfile, ChartPanel, ImportPanel, ClassManager, SubjectManager },

    data() {
        return {
            students: [],     // 当前页的学生（来自信封）
            trash: [],
            classes: [],      // 班级清单（App 统一持有，筛选/管理/建学生共用）
            subjects: [],     // 科目清单（添加表单的下拉框用）
            classFilter: null, // 班级筛选：null/""=全部，0=未分班，N=指定班
            sortSel: "name-asc", // 排序选择："字段-方向"组合（name-asc 为后端默认）
            subjectSel: "", // 科目维度：""=跨全部科目聚合，N=只看该科
            refreshing: false,  // 刷新中指示器：慢网络下告诉用户"在干活，不是卡死"
            activeSection: "grades", // 左侧导航当前板块（默认成绩管理）
            sections: [       // 导航配置：加板块 = 加一项 + 模板加一个 section
                { key: "grades", label: "成绩管理", icon: "📋" },
                { key: "charts", label: "图表分析", icon: "📊" },
                { key: "import", label: "批量导入", icon: "📥" },
                { key: "classes", label: "班级管理", icon: "🏫" },
                { key: "subjects", label: "科目管理", icon: "📚" },
                { key: "trash", label: "回收站", icon: "♻️" },
            ],
            keyword: "",      // 搜索关键字（watch + 防抖后触发搜索）
            message: "",
            historyFor: null,
            // 学生详情档案弹窗（App 负责并行拉取成绩+历史，组件只管展示）
            profileName: null,
            profileStudent: null,   // 列表行对象（头部概要直接用它，不发请求）
            profileScores: [],      // 各科成绩
            profileHistory: [],     // 变更历史
            historyList: [],
            page: 1,          // 当前页码
            perPage: 5,       // 每页条数
            total: 0,         // 总人数（信封提供）
            totalPages: 1,    // 总页数（信封提供）
            loading: true,
            searchTimer: null, // 防抖计时器
        };
    },

    // watch：keyword 每次变化 → 清掉上一个计时器 → 300ms 后才真正搜索。
    // 防抖（debounce）：用户连续打字时只在停顿后才发请求，避免每敲一个字就查一次库。
    watch: {
        keyword() {
            clearTimeout(this.searchTimer);
            this.searchTimer = setTimeout(() => {
                this.page = 1;  // 新搜索从第 1 页开始
                this.refresh();
            }, 300);
        },
        // 切板块时重拉该板块的数据：否则在别的板块做过变更后，
        // 回来看的是过期数据（比如班级人数没变，删除按钮假可点 → 409）
        activeSection(sec) {
            if (sec === "classes") this.loadClasses();
            if (sec === "subjects") this.loadSubjects();  // 别的板块可能录了分/建了科目
            if (sec === "grades") {
                this.page = 1;
                this.refresh();
                this.loadSubjects();  // 科目条数可能变了（录分/导入都会变）
            }
        },
    },

    computed: {
        // 当前科目筛选对应的科目名（''=全部科目）：传给列表做列头动态显示
        currentSubjectName() {
            if (this.subjectSel === "" || this.subjectSel === null) return "";
            const sub = this.subjects.find(s => String(s.id) === String(this.subjectSel));
            return sub ? sub.name : "";
        },
    },

    async mounted() {
        await this.refresh();
        this.loadClasses();
        this.loadSubjects();
    },

    methods: {
        // 拉取指定页：带 page/per_page/q/class_id 参数，消费信封
        async refresh() {
            // refreshing 驱动"⟳ 刷新中"提示：慢网络下让用户知道界面在干活，不是卡死
            this.refreshing = true;
            try {
                await this.doRefresh();
            } finally {
                this.refreshing = false;
            }
        },

        async doRefresh() {
            const params = new URLSearchParams({
                page: this.page,
                per_page: this.perPage,
            });
            if (this.keyword.trim()) params.set("q", this.keyword.trim());
            // 班级筛选：0 和正整数都合法，只有 null/"" 表示"全部"
            if (this.classFilter !== null && this.classFilter !== "") {
                params.set("class_id", this.classFilter);
            }
            // 排序：拆 "字段-方向"；默认组合不发参数（后端默认就是 name-asc）
            const [sortKey, sortOrder] = this.sortSel.split("-");
            if (sortKey !== "name") params.set("sort", sortKey);
            if (sortOrder !== "asc") params.set("order", sortOrder);
            // 科目维度：""=全部（不发参数）
            if (this.subjectSel !== null && this.subjectSel !== "") {
                params.set("subject_id", this.subjectSel);
            }

            const res = await fetch("/api/students?" + params.toString());
            const data = await res.json();
            this.students = data.students;
            this.total = data.total;
            this.totalPages = Math.max(1, data.total_pages);
            this.loading = false;

            // 边界处理：删除最后一页的最后一行后，当前页可能超出总页数 → 回到有效页
            if (this.page > this.totalPages) {
                this.page = this.totalPages;
                return this.refresh();  // 用正确页码重新拉一次
            }

            const res2 = await fetch("/api/trash");
            this.trash = await res2.json();
        },

        goPage(p) {
            this.page = p;
            this.refresh();
        },

        // 班级筛选切换：回到第 1 页再拉（筛选结果的页码和原来不是一回事）
        onClassFilter() {
            this.page = 1;
            this.refresh();
        },

        // 排序切换：同样回第 1 页
        onSortChange() {
            this.page = 1;
            this.refresh();
        },

        // 科目切换：同样回第 1 页（口径变了，页码没有延续意义）
        onSubjectChange() {
            this.page = 1;
            this.refresh();
        },

        // 拉班级清单：管理面板/筛选框/表单共用同一份
        async loadClasses() {
            const res = await fetch("/api/classes");
            this.classes = await res.json();
        },

        // 拉科目清单：添加表单的科目下拉框用
        async loadSubjects() {
            const res = await fetch("/api/subjects");
            this.subjects = await res.json();
        },

        // 班级管理面板有增删 → 班级清单和学生列表都要刷新
        async onClassesChanged() {
            await this.loadClasses();
            this.refresh();
        },

        // 科目管理面板有增删 → 科目清单、学生列表（科目筛选可能失效）都要刷新
        async onSubjectsChanged() {
            await this.loadSubjects();
            this.subjectSel = "";  // 删掉的科目可能正是当前筛选值，回退到"全部科目"
            this.refresh();
        },

        // 转班：PUT /api/students/<name>/class，成功后刷新列表和统计
        async handleTransfer({ name, class_id }) {
            // 乐观更新：先在本地把转班结果摆出来（慢网络下界面即时响应），
            // 后台 PUT + refresh 静默跟进，服务器返回后数据自然对齐
            const stu = this.students.find(s => s.name === name);
            if (stu) {
                const target = this.classes.find(c => c.id === class_id);
                stu.classId = class_id === 0 ? null : class_id;
                stu.className = class_id === 0 ? null : (target ? target.name : stu.className);
            }
            const res = await fetch(`/api/students/${encodeURIComponent(name)}/class`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ class_id }),
            });
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },

        async showHistory(name) {
            const res = await fetch(`/api/history/${encodeURIComponent(name)}`);
            this.historyList = await res.json();
            this.historyFor = name;
        },

        async handleProfile(name) {
            // 头部概要直接复用列表行数据（不重复发请求）
            this.profileStudent = this.students.find(s => s.name === name) || { name: name, count: 0, avg: null, status: 'none', statusText: '暂无成绩' };
            this.profileScores = [];
            this.profileHistory = [];
            this.profileName = name;
            // 并行拉取：Promise.all 同时发两个请求，总耗时 ≈ 最慢的那个
            const [scoresRes, historyRes] = await Promise.all([
                fetch(`/api/students/${encodeURIComponent(name)}/scores`),
                fetch(`/api/history/${encodeURIComponent(name)}`),
            ]);
            if (scoresRes.ok) this.profileScores = await scoresRes.json();
            if (historyRes.ok) this.profileHistory = await historyRes.json();
        },

        async handleRemove(name) {
            if (!confirm(`确定将 ${name} 移入回收站吗？`)) return;
            const res = await fetch(`/api/students/${encodeURIComponent(name)}`, {
                method: "DELETE",
            });
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },

        async handleUpdate({ name, score, subject_id }) {
            if (subject_id) {
                // 改具体科目：本地无法准确算"门数/平均分"（别的科目成绩还在），
                // 不做假装计算，直接调接口，refreshing 指示器兜底
                const res = await fetch(`/api/scores/${encodeURIComponent(name)}`, {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ score: score, subject_id: subject_id }),
                });
                const result = await res.json();
                this.message = result.message || result.error;
                if (res.ok) await this.refresh();
                return;
            }
            // 改"综合"（老场景）：乐观更新——改分是"删旧成绩插一条新成绩"（服务端逻辑），本地同步模拟
            const stu = this.students.find(s => s.name === name);
            if (stu) {
                stu.count = 1;
                stu.avg = score;
                stu.status = score >= 60 ? "pass" : "fail";
                stu.statusText = score >= 60 ? "及格" : "不及格";
            }
            const res = await fetch(`/api/scores/${encodeURIComponent(name)}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ score: score }),
            });
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },

        async handleRestore(name) {
            const res = await fetch(
                `/api/students/${encodeURIComponent(name)}/restore`,
                { method: "POST" }
            );
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },

        async handlePurge(name) {
            if (!confirm(`彻底删除 ${name}？此操作不可恢复！`)) return;
            const res = await fetch(`/api/trash/${encodeURIComponent(name)}`, {
                method: "DELETE",
            });
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },
    },
};
</script>

<style>
.app {
    font-family: "Microsoft YaHei", sans-serif;
    display: flex;
    gap: 24px;
    max-width: 1100px;
    margin: 24px auto;
    padding: 0 16px;
    align-items: flex-start;
}

/* 左侧导航栏 */
.sidebar {
    width: 170px;
    flex-shrink: 0;
    background: #ffffff;
    border-radius: 8px;
    padding: 12px 8px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
    position: sticky;
    top: 16px;
}

.sidebar h1 {
    font-size: 16px;
    text-align: center;
    margin: 4px 0 12px;
}

.nav-btn {
    display: block;
    width: 100%;
    text-align: left;
    padding: 10px 12px;
    margin-bottom: 4px;
    border: none;
    background: transparent;
    border-radius: 6px;
    cursor: pointer;
    font-size: 14px;
}

.nav-btn:hover {
    background: #eaf4fd;
}

.nav-btn.active {
    background: #3498db;
    color: #ffffff;
}

.nav-count {
    float: right;
    background: #e74c3c;
    color: #ffffff;
    border-radius: 10px;
    padding: 0 6px;
    font-size: 12px;
}

/* 右侧内容区 */
.content {
    flex: 1;
    min-width: 0;
}

/* 筛选/排序一行放下 */
.filters {
    display: flex;
    gap: 8px;
    margin-bottom: 16px;
    flex-wrap: wrap;
}

.filters select {
    padding: 8px 10px;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    background: #ffffff;
}

.refreshing {
    color: #3498db;
    font-size: 13px;
}

.search {
    width: 100%;
    padding: 10px 14px;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    outline: none;
    margin-bottom: 16px;
    box-sizing: border-box;
}

.search:focus {
    border-color: #3498db;
}

.msg {
    font-size: 13px;
    color: #e67e22;
}

.pager {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: center;
    margin: 16px 0;
    font-size: 14px;
}

.pager button {
    padding: 6px 14px;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    background: #ffffff;
    cursor: pointer;
}

.pager button:disabled {
    opacity: 0.4;
    cursor: not-allowed;
}

.export-btn {
    display: inline-block;
    margin: 8px 0 16px;
    padding: 8px 16px;
    border-radius: 6px;
    background: #27ae60;
    color: #ffffff;
    text-decoration: none;
    font-size: 14px;
}
</style>
