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
            <!-- 骨架屏：用灰色占位块 + 流光动画模拟"即将出现的布局"，
                 比一行文字更稳（页面不跳动），也更有"在干活"的感知。
                 aria-label 保留文字，读屏软件不受影响。 -->
            <div v-if="loading" class="skeleton-page" role="status" aria-label="正在从接口加载数据...">
                <div class="sk sk-form"></div>
                <div class="sk sk-line"></div>
                <div class="sk sk-table"></div>
                <div class="skeleton-caption">正在从接口加载数据...</div>
            </div>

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
                        :current-subject="currentSubjectName"
                        :rank-scope="currentClassName"
                        :ranks="ranks"
                        @profile="handleProfile"
                    />

                    <!-- 分页控件：边界时按钮自动禁用（:disabled） -->
                    <div class="pager" v-if="totalPages > 0">
                        <button :disabled="page <= 1" @click="goPage(page - 1)">← 上一页</button>
                        <span>第 {{ page }} / {{ totalPages }} 页 · 共 {{ total }} 人</span>
                        <button :disabled="page >= totalPages" @click="goPage(page + 1)">下一页 →</button>
                    </div>

                    <!-- 导出范围下拉：选谁导谁（""= 全部 = 老链接，N = 该班，0 = 未分班） -->
                    <select class="export-class" v-model="exportClassSel" aria-label="导出范围">
                        <option value="">全部班级</option>
                        <option v-for="c in classes" :key="c.id" :value="c.id">{{ c.name }}（{{ c.count }} 人）</option>
                        <option value="0">未分班</option>
                    </select>

                    <!-- 导出科目下拉：全部科目 = 老链接；选科 = 该科专版报告（与范围下拉叠加） -->
                    <select class="export-subject" v-model="exportSubjectSel" aria-label="导出科目">
                        <option value="">全部科目</option>
                        <option v-for="s in subjects" :key="s.id" :value="s.id">{{ s.name }}</option>
                    </select>

                    <!-- 导出用 <a> 链接而非 fetch：浏览器对链接会自动带上缓存的基本认证凭据，
                         并按 Content-Disposition 直接弹出下载；href 由 exportUrl 按范围计算 -->
                    <a class="export-btn" :href="exportUrl">📥 导出 Excel</a>
                </section>

                <!-- 图表分析 -->
                <section v-else-if="activeSection === 'charts'">
                    <ChartPanel />
                </section>

                <!-- 状元榜 -->
                <section v-else-if="activeSection === 'champions'">
                    <ChampionsPanel />
                </section>

                <!-- 设置（在线改密） -->
                <section v-else-if="activeSection === 'settings'">
                    <SettingsPanel />
                </section>

                <!-- 班级报告 -->
                <section v-else-if="activeSection === 'report'">
                    <ClassReport />
                </section>

                <!-- 学生对比（雷达图，纯前端聚合既有接口） -->
                <section v-else-if="activeSection === 'compare'">
                    <StudentCompare />
                </section>

                <!-- 批量录分工作台（整班一科一口气录，逐行容错） -->
                <section v-else-if="activeSection === 'batch'">
                    <BatchScoreEntry />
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

            <!-- 学生卡片（操作中枢）：浮层，不属于任何板块。
                 changed = 卡片里做过增删改 → 重拉列表 + 重喂卡片数据 -->
            <StudentProfile
                v-if="profileName"
                :student="profileStudent"
                :scores="profileScores"
                :records="profileHistory"
                :load-failed="profileLoadFailed"
                :classes="classes"
                :subjects="subjects"
                @close="profileName = null"
                @changed="onProfileChanged"
            />
        </main>
    </div>
</template>

<script>
import {
    fetchStudents,
    fetchTrash,
    fetchRank,
    fetchClasses,
    fetchSubjects,
    fetchStudentScores,
    fetchHistory,
    restoreStudent,
    purgeStudent,
} from "./api";
import AddForm from './components/AddForm.vue'
import ChampionsPanel from './components/ChampionsPanel.vue'
import StudentList from './components/StudentList.vue'
import TrashPanel from './components/TrashPanel.vue'
import StudentProfile from './components/StudentProfile.vue'
import ChartPanel from './components/ChartPanel.vue'
import ImportPanel from './components/ImportPanel.vue'
import ClassManager from './components/ClassManager.vue'
import SubjectManager from './components/SubjectManager.vue'
import SettingsPanel from './components/SettingsPanel.vue'
import ClassReport from './components/ClassReport.vue'
import StudentCompare from './components/StudentCompare.vue'
import BatchScoreEntry from './components/BatchScoreEntry.vue'

export default {
    components: { AddForm, StudentList, TrashPanel, StudentProfile, ChartPanel, ImportPanel, ClassManager, SubjectManager, ChampionsPanel, SettingsPanel, ClassReport, StudentCompare, BatchScoreEntry },

    data() {
        return {
            students: [],     // 当前页的学生（来自信封）
            ranks: {},        // 排名列数据 {姓名: 名次}（/api/rank，随列表同口径刷新）
            trash: [],
            classes: [],      // 班级清单（App 统一持有，筛选/管理/建学生共用）
            subjects: [],     // 科目清单（添加表单的下拉框用）
            classFilter: null, // 班级筛选：null/""=全部，0=未分班，N=指定班
            sortSel: "name-asc", // 排序选择："字段-方向"组合（name-asc 为后端默认）
            subjectSel: "", // 科目维度：""=跨全部科目聚合，N=只看该科
            exportClassSel: "", // 导出范围：""=全部班级，0=未分班，N=指定班（只影响导出，不影响列表）
            exportSubjectSel: "", // 导出科目：""=全部科目（老链接），N=该科专版（只影响导出）
            refreshing: false,  // 刷新中指示器：慢网络下告诉用户"在干活，不是卡死"
            activeSection: "grades", // 左侧导航当前板块（默认成绩管理）
            sections: [       // 导航配置：加板块 = 加一项 + 模板加一个 section
                { key: "grades", label: "成绩管理", icon: "📋" },
                { key: "charts", label: "图表分析", icon: "📊" },
                { key: "champions", label: "状元榜", icon: "🏆" },
                { key: "import", label: "批量导入", icon: "📥" },
                { key: "classes", label: "班级管理", icon: "🏫" },
                { key: "subjects", label: "科目管理", icon: "📚" },
                { key: "trash", label: "回收站", icon: "♻️" },
                { key: "settings", label: "设置", icon: "⚙" },
                { key: "report", label: "班级报告", icon: "📄" },
                { key: "compare", label: "学生对比", icon: "⚖" },
                { key: "batch", label: "批量录分", icon: "✏️" },
            ],
            keyword: "",      // 搜索关键字（watch + 防抖后触发搜索）
            message: "",
            // 学生卡片（操作中枢）：App 负责并行拉取成绩+历史并喂给卡片
            profileName: null,
            profileStudent: null,   // 列表行对象
            profileScores: [],      // 各科成绩
            profileHistory: [],     // 变更历史
            profileLoadFailed: false,  // 卡片数据拉取失败 → 卡片显示报错而不是误导性的 0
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
        // 当前班级筛选对应的班级名（''=全部班级）：排名列头用它说清口径
        currentClassName() {
            if (this.classFilter === null || this.classFilter === "" || Number(this.classFilter) === 0) return "";
            const cls = this.classes.find(c => String(c.id) === String(this.classFilter));
            return cls ? cls.name : "";
        },
        // 导出链接：范围下拉的值拼进查询串（""= 不带参数，保持老链接兼容）
        exportUrl() {
            const params = new URLSearchParams();
            if (this.exportClassSel !== "" && this.exportClassSel !== null) {
                params.set("class_id", this.exportClassSel);
            }
            if (this.exportSubjectSel !== "" && this.exportSubjectSel !== null) {
                params.set("subject_id", this.exportSubjectSel);
            }
            const qs = params.toString();
            return qs ? `/api/export?${qs}` : "/api/export";
        },
    },

    async mounted() {
        await this.refresh();
        this.loadClasses();
        this.loadSubjects();
    },

    methods: {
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

            const res = await fetchStudents(params.toString());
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

            const res2 = await fetchTrash();
            this.trash = await res2.json();
        },

        // 拉排名：与列表同科目口径（subjectSel）。成功后转成 {姓名: 名次} 映射；
        // 失败不挡列表，置空让排名列显示 —
        async loadRanks() {
            const rankParams = new URLSearchParams();
            if (this.subjectSel !== null && this.subjectSel !== "") {
                rankParams.set("subject_id", this.subjectSel);
            }
            // 班级口径与列表一致：选了班 → 班内名次（0=未分班也照传）
            if (this.classFilter !== null && this.classFilter !== "") {
                rankParams.set("class_id", this.classFilter);
            }
            try {
                const res = await fetchRank(rankParams.toString());
                if (!res.ok) { this.ranks = {}; return; }
                const list = await res.json();
                const map = {};
                list.forEach(r => { map[r.name] = r.rank; });
                this.ranks = map;
            } catch {
                this.ranks = {};
            }
        },

        goPage(p) {
            this.page = p;
            this.refresh();
        },

        // 拉取指定页：带 page/per_page/q/class_id 参数，消费信封
        async refresh() {
            // refreshing 驱动"⟳ 刷新中"提示：慢网络下让用户知道界面在干活，不是卡死
            this.refreshing = true;
            try {
                await Promise.all([this.doRefresh(), this.loadRanks()]);
            } finally {
                this.refreshing = false;
            }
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
            const res = await fetchClasses();
            this.classes = await res.json();
        },

        // 拉科目清单：添加表单的科目下拉框用
        async loadSubjects() {
            const res = await fetchSubjects();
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

        // 卡片里做过任何增删改 → 重拉卡片数据（成绩+历史）+ 主页列表
        async onProfileChanged() {
            if (!this.profileName) return;
            await this.handleProfile(this.profileName);
            await this.refresh();
        },

        async handleProfile(name) {
            // 卡片头部概要用列表行数据（班级/状态），门数/平均分由卡片按全部科目明细现算
            this.profileStudent = this.students.find(s => s.name === name) || { name: name, status: 'none', statusText: '暂无成绩' };
            this.profileScores = [];
            this.profileHistory = [];
            this.profileName = name;
            // 并行拉取：Promise.all 同时发两个请求，总耗时 ≈ 最慢的那个
            try {
                const [scoresRes, historyRes] = await Promise.all([
                    fetchStudentScores(name),
                    fetchHistory(name),
                ]);
                if (!scoresRes.ok || !historyRes.ok) throw new Error("load failed");
                this.profileScores = await scoresRes.json();
                this.profileHistory = await historyRes.json();
            } catch {
                // 网络断/云库抖：成绩留在空数组 + 立失败标——卡片会显示
                // "加载失败"而不是把所有科目渲染成误导性的 0
                this.profileScores = [];
                this.profileHistory = [];
                this.profileLoadFailed = true;
            }
        },

        async handleRestore(name) {
            const res = await restoreStudent(name);
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },

        async handlePurge(name) {
            if (!confirm(`彻底删除 ${name}？此操作不可恢复！`)) return;
            const res = await purgeStudent(name);
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },
    },
};
</script>

<style>
:root {
    /* 设计令牌（CSS 变量：全站共用的一套"颜料"，改这里 = 全站换肤） */
    --primary: #6366f1;
    --primary-2: #8b5cf6;
    --grad: linear-gradient(135deg, #6366f1, #8b5cf6);
    --grad-danger: linear-gradient(135deg, #ef4444, #dc2626);
    --text: #1e293b;
    --muted: #64748b;
    --radius: 12px;
    --shadow: 0 4px 16px rgba(99, 102, 241, 0.12);
    --ring: 0 0 0 3px rgba(99, 102, 241, 0.25);
}

/* 页面底：淡靛蓝渐变（玻璃卡片要有东西可以"透"才好看） */
body {
    margin: 0;
    background: linear-gradient(160deg, #eef2ff 0%, #f8fafc 45%, #f5f3ff 100%);
    background-attachment: fixed;
    color: var(--text);
    min-height: 100vh;
}

/* 全局按钮手感：hover 上浮发光，active 按下缩小变深——
   transition 让状态切换有 0.15s 渐变（不明显的手感=没有过渡）。
   mini-btn（透明文字钮）单独豁免上浮阴影。 */
button {
    border: none;
    border-radius: 10px;
    cursor: pointer;
    font-size: 14px;
    font-family: inherit;
    transition: transform 0.15s ease, box-shadow 0.15s ease, filter 0.15s ease;
}
button:hover:not(:disabled):not(.mini-btn) {
    transform: translateY(-1px);
    box-shadow: 0 4px 14px rgba(99, 102, 241, 0.35);
    filter: brightness(1.06);
}
button:active:not(:disabled) {
    transform: translateY(0) scale(0.94);
    filter: brightness(0.88);
    box-shadow: none;
}
button:disabled {
    opacity: 0.45;
    cursor: not-allowed;
}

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
    background: rgba(255, 255, 255, 0.72);
    backdrop-filter: blur(14px);   /* 玻璃拟态：半透明 + 毛玻璃模糊 */
    border: 1px solid rgba(255, 255, 255, 0.65);
    border-radius: var(--radius);
    padding: 12px 8px;
    box-shadow: var(--shadow);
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
    background: rgba(99, 102, 241, 0.10);
}

.nav-btn.active {
    background: var(--grad);
    color: #ffffff;
    box-shadow: 0 4px 12px rgba(99, 102, 241, 0.4);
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
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.85);
    outline: none;
    transition: border-color 0.15s, box-shadow 0.15s;
}
.filters select:focus {
    border-color: var(--primary);
    box-shadow: var(--ring);
}

.refreshing {
    color: var(--primary);
    font-size: 13px;
}

/* ---- 骨架屏 ---- */
.skeleton-page { max-width: 780px; }
.sk {
    border-radius: 10px;
    background: linear-gradient(90deg, #e2e8f0 25%, #f8fafc 50%, #e2e8f0 75%);
    background-size: 200% 100%;
    animation: shimmer 1.2s infinite;
}
.sk-form { height: 56px; margin-bottom: 14px; }
.sk-line { height: 40px; margin-bottom: 14px; width: 60%; }
.sk-table { height: 280px; }
@keyframes shimmer {
    from { background-position: 200% 0; }
    to   { background-position: -200% 0; }
}
.skeleton-caption { color: var(--muted); font-size: 13px; margin-top: 10px; }

.search {
    width: 100%;
    padding: 10px 14px;
    border: 1px solid #d0d7de;
    border-radius: 10px;
    outline: none;
    margin-bottom: 16px;
    box-sizing: border-box;
    background: rgba(255, 255, 255, 0.85);
    transition: border-color 0.15s, box-shadow 0.15s;
}

.search:focus {
    border-color: var(--primary);
    box-shadow: var(--ring);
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
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.85);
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
    border-radius: 10px;
    background: linear-gradient(135deg, #10b981, #059669);
    color: #ffffff;
    text-decoration: none;
    font-size: 14px;
    transition: transform 0.15s ease, box-shadow 0.15s ease, filter 0.15s ease;
}
.export-btn:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 14px rgba(16, 185, 129, 0.4);
}
.export-btn:active {
    transform: scale(0.94);
    filter: brightness(0.9);
    box-shadow: none;
}
</style>
