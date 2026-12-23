<!-- 学生卡片 = 操作中枢（页内小窗口）：查看 + 改分/删单科/加成绩/转班/删学生/历史。
     数据由父组件 App 通过 props 传入；卡片自己发操作请求，
     成功后 emit("changed") 让 App 重拉列表 + 重喂卡片数据。
     所有删除类操作都是两段式确认（第一点只变文案，第二点才发请求）。 -->
<template>
    <div class="profile-mask" @click.self="$emit('close')">
        <div class="profile-card">
            <h2>👤 {{ student.name }} 的档案</h2>

            <!-- 头部概要：门数/平均分从"全部科目"的成绩列表算全貌 -->
            <div class="summary">
                <span>班级：
                    <!-- 转班模式：班级行变下拉 -->
                    <template v-if="transferring">
                        <select v-model="transferClassId" class="inline-select">
                            <option :value="0">未分班</option>
                            <option v-for="c in classes" :key="c.id" :value="c.id">{{ c.name }}</option>
                        </select>
                        <button class="ok-btn" @click="saveTransfer">确认</button>
                        <button class="cancel-btn" @click="cancelTransfer">取消</button>
                    </template>
                    <template v-else>
                        {{ student.className || '未分班' }}
                        <button class="mini-btn" @click="startTransfer">转班</button>
                    </template>
                </span>
                <span>门数：{{ subjectCount }} 门有成绩</span>
                <span>平均分：{{ allAvg === null ? '暂无' : allAvg.toFixed(1) }}</span>
                <span v-if="rankSummary" class="rank-summary">
                    🏅 名次一览：参赛 {{ rankSummary.count }} 科 · 冠军×{{ rankSummary.champions }} · 最好第{{ rankSummary.best }} / 最差第{{ rankSummary.worst }}
                </span>
                <span class="badge" :class="student.status">{{ student.statusText }}</span>
            </div>

            <p v-if="error" class="err">{{ error }}</p>
            <p v-if="successMsg" class="success-msg">✅ {{ successMsg }}</p>
            <!-- 数据拉取失败：明说失败，绝不拿"未考 0"冒充数据 -->
            <div v-if="loadFailed" class="load-failed">
                ⚠ 成绩数据加载失败（网络或服务器暂时不可用）——请关闭卡片后重新打开重试
            </div>
            <template v-else>

            <!-- 各科成绩：每行 改/删（两段式确认）；没考的科目显示 0+未考，
                 点"改"直接录分（保存时 POST 变成真实成绩行） -->
            <h3>📚 各科成绩</h3>
            <table class="score-table">
                <thead>
                    <tr><th>科目</th><th>分数</th><th>操作</th></tr>
                </thead>
                <tbody>
                    <tr v-for="sc in allSubjectRows" :key="sc.subject_id" :class="{ 'zero-pending': sc.isZeroPending }">
                        <td>{{ sc.subject }}</td>
                        <td>
                            <input
                                v-if="editingId === sc.subject_id"
                                v-model="editVal"
                                class="edit-input"
                                @keyup.enter="saveEdit(sc)"
                            >
                            <span v-else>{{ sc.score }}<span v-if="sc.class_rank" class="rank-badge">班内第{{ sc.class_rank }}</span></span>
                        </td>
                        <td>
                            <template v-if="editingId === sc.subject_id">
                                <button class="ok-btn" :disabled="busy" @click="saveEdit(sc)">保存</button>
                                <button class="cancel-btn" @click="cancelEdit">取消</button>
                            </template>
                            <template v-else-if="confirmDelId === sc.subject_id">
                                <button class="danger-btn" :disabled="busy" @click="doDeleteScore(sc)">确认删除？</button>
                                <button class="cancel-btn" @click="confirmDelId = null">取消</button>
                            </template>
                            <template v-else>
                                <button class="mini-btn" @click="startEdit(sc)">改</button>
                                <!-- 未考行数据库里没这一行，没有可删的东西，只有改 -->
                                <button v-if="!sc.isZeroPending" class="mini-btn del-text" @click="confirmDelId = sc.subject_id">删</button>
                            </template>
                        </td>
                    </tr>
                </tbody>
            </table>

            <!-- 加成绩：科目下拉只列该生还没分的科目；"＋新科目"切成
                 名字输入框，提交时两连发：先建科目（重名复用），再加成绩 -->
            <div class="add-row">
                <select v-if="addMode === 'pick'" v-model="addSubjectId" class="inline-select">
                    <option value="" disabled>选择科目</option>
                    <option v-for="s in addableSubjects" :key="s.id" :value="s.id">{{ s.name }}</option>
                </select>
                <input
                    v-else
                    v-model.trim="addNewName"
                    class="edit-input new-name-input"
                    placeholder="新科目名"
                    @keyup.enter="addScore"
                >
                <input v-model.trim="addVal" class="edit-input" placeholder="0~100" @keyup.enter="addScore">
                <button :disabled="!canAdd || busy" @click="addScore">加成绩</button>
                <!-- 切换按钮放行尾，保证"加成绩"始终是本行第一个按钮 -->
                <button v-if="addMode === 'pick'" class="mini-btn" @click="startNewSubject">＋新科目</button>
                <button v-else class="mini-btn" @click="backToPick">←选已有</button>
            </div>

            <!-- 名次走势：回放审计流水算出的班内名次折线，科目可切换（契约见 REQUIREMENTS.md）。
                 默认折叠懒加载——卡片打开时已并行拉 3 个接口，点开才发第 4 个请求 -->
            <h3>
                <button class="mini-btn trend-toggle" @click="toggleTrend">
                    📈 名次走势 {{ trendOpen ? "▲" : "▼" }}
                </button>
            </h3>
            <template v-if="trendOpen">
                <div class="trend-row">
                    <select v-model.number="trendSubjectId" class="inline-select" aria-label="走势科目">
                        <option v-for="s in subjects" :key="s.id" :value="s.id">{{ s.name }}</option>
                    </select>
                    <span v-if="trendEmpty" class="trend-empty">该科还没有名次记录</span>
                </div>
                <!-- 图容器用 v-show 而非 v-if：无数据时 ref 仍存在，切科目回来不用重新 init -->
                <div v-show="!trendEmpty" ref="trendEl" class="trend-chart"></div>
            </template>
            </template>

            <!-- 删学生：两段式确认，进回收站（可恢复） -->
            <div class="del-student-row">
                <template v-if="confirmDelStudent">
                    <span class="danger-text">把 {{ student.name }} 移入回收站？</span>
                    <button class="danger-btn" @click="doDeleteStudent">确认移入</button>
                    <button class="cancel-btn" @click="confirmDelStudent = false">取消</button>
                </template>
                <button v-else class="del-text mini-btn" @click="confirmDelStudent = true">🗑 删除此学生</button>
            </div>

            <!-- 变更历史：复用 HistoryPanel（含折线图），它的 close 也关整个卡片 -->
            <HistoryPanel
                :name="student.name"
                :records="records"
                @close="$emit('close')"
            />
        </div>
    </div>
</template>

<script>
import HistoryPanel from './HistoryPanel.vue'
// postScore 是 api.addScore 的别名：本组件有个同名的表单提交方法，避免混淆
import {
    updateScore,
    deleteScore,
    addScore as postScore,
    createSubject,
    fetchRankTrend,
    fetchSubjects,
    transferClass,
    deleteStudent,
} from "../api"

// echarts 模块的组件级缓存。⚠️ 绝不能放进 data()：Vue 会把 data 里的对象包成
// 响应式代理，代理访问模块内部的 __v_isShallow 标志会炸掉 vitest 的 mock——
// 模块是"说明书"不是"数据"，放模块顶层缓存即可（ChartPanel 只缓存 init 的实例，同理）
let echartsModule = null;

export default {
    name: "StudentProfile",
    components: { HistoryPanel },
    props: {
        student: { type: Object, required: true },  // 列表行对象（name/className/status/statusText）
        scores: { type: Array, default: () => [] },   // 全部科目成绩 [{subject_id, subject, score}]
        records: { type: Array, default: () => [] },  // 变更历史（HistoryPanel 的 records）
        classes: { type: Array, default: () => [] },  // 转班下拉选项
        subjects: { type: Array, default: () => [] }, // 加成绩下拉的全部科目
        loadFailed: { type: Boolean, default: false }, // 卡片数据拉取失败 → 显示报错而非误导性 0
    },
    emits: ['close', 'changed'],
    data() {
        return {
            editingId: null,   // 正在改哪科（subject_id）
            editVal: "",       // 编辑框里的新分数
            confirmDelId: null,      // 两段式：待确认删除的科目
            addSubjectId: "",  // 加成绩选的科目
            addVal: "",        // 加成绩输入的分数
            addMode: "pick",   // 加成绩模式：pick=下拉选已有科目 / new=现场建新科目
            addNewName: "",    // new 模式下输入的新科目名
            transferring: false,   // 转班模式
            transferClassId: 0,    // 转班目标（0=未分班）
            confirmDelStudent: false, // 两段式：删学生确认
            busy: false,           // 写请求飞行中：按钮禁用 + 方法入口守卫，防连点造重复请求
            error: "",
            successMsg: "",   // 成功提示气泡（2.5 秒自动消失）
            successTimer: null,
            trendSubjectId: null,   // 走势当前科目（首次展开时预选综合科）
            trendChart: null,       // echarts 实例（切科目复用，只 setOption 不重 init）
            trendEmpty: false,      // 该科没有名次记录 → 显示提示不画图
            trendOpen: false,       // 走势默认折叠（懒加载：点开才发请求）
            trendStarted: false,    // 首次展开才选默认科目并拉取
        };
    },
    // 切科目 → 重新回放（首次由 mounted 预选综合科时触发）
    watch: {
        trendSubjectId() { this.loadTrend(); },
    },
    beforeUnmount() {
        clearTimeout(this.successTimer);   // 防止组件销毁后定时器摸已卸载的组件
        if (this.trendChart) this.trendChart.dispose();  // 图表实例同理，防内存泄漏
    },
    computed: {
        // 门数 = 有成绩的科目条数（scores 是"全部科目"的明细，与列表筛选无关）
        subjectCount() {
            return this.scores.length;
        },
        // 全科平均分：直接由明细算，保证卡片与成绩表永远一致
        allAvg() {
            if (this.scores.length === 0) return null;
            const sum = this.scores.reduce((acc, s) => acc + Number(s.score), 0);
            return sum / this.scores.length;
        },
        // 还没有成绩的科目（加成绩下拉只列这些）
        addableSubjects() {
            const has = new Set(this.scores.map(s => s.subject_id));
            return this.subjects.filter(s => !has.has(s.id));
        },
        // 加成绩按钮可点条件：分数必填；pick 模式要选了科目，new 模式要填了名字
        canAdd() {
            if (this.addVal === "") return false;
            return this.addMode === "new" ? this.addNewName !== "" : !!this.addSubjectId;
        },
        // 全科目行：真实成绩 + 未考科目（显示 0+未考标，可直接改）。
        // 数据层不造假行——门数/平均分仍按真实成绩算（"没考"≠"考了 0 分"）
        allSubjectRows() {
            if (this.loadFailed) return [];               // 失败态不渲染任何成绩行
            const byId = new Map(this.scores.map(s => [s.subject_id, s]));
            const rows = this.subjects.map(sub => {
                const real = byId.get(sub.id);
                if (real) return { ...real, isZeroPending: false };
                return { subject_id: sub.id, subject: sub.name, score: 0, isZeroPending: true };
            });
            // 兜底：不在科目清单里的历史行（如科目被删后的孤儿行）补在末尾
            this.scores.forEach(s => {
                if (!rows.some(r => r.subject_id === s.subject_id)) {
                    rows.push({ ...s, isZeroPending: false });
                }
            });
            return rows;
        },
        // 名次一览（前端聚合零后端）：参赛科数 = 有 class_rank 的真实行；
        // 冠军 = 第 1 名的科数；未考 0 行不计（数据库没行没名次）
        rankSummary() {
            const ranks = this.scores.map(s => s.class_rank).filter(r => r);
            if (ranks.length === 0) return null;
            return {
                count: ranks.length,
                champions: ranks.filter(r => r === 1).length,
                best: Math.min(...ranks),
                worst: Math.max(...ranks),
            };
        },
    },
    methods: {
        ok(result) {
            this.error = "";
            this.$emit("changed");  // App 重拉列表 + 重喂卡片数据
            return result;
        },
        // 成功气泡：绿色短提示，2.5 秒后自动消失；连续操作重置计时器
        showSuccess(msg) {
            this.successMsg = msg;
            clearTimeout(this.successTimer);
            this.successTimer = setTimeout(() => { this.successMsg = ""; }, 2500);
        },
        // ---- 改分 ----
        startEdit(sc) {
            this.editingId = sc.subject_id;
            this.editVal = String(sc.score);
            this.confirmDelId = null;
        },
        cancelEdit() {
            this.editingId = null;
            this.editVal = "";
        },
        async saveEdit(sc) {
            const score = parseFloat(this.editVal);
            if (isNaN(score) || score < 0 || score > 100) {
                this.error = "请输入 0~100 的数字成绩";
                return;
            }
            if (this.busy) return;                 // 防连点：上一发还在飞
            this.busy = true;
            try {
                // 未考行（数据库没有行）→ POST 新建（后端同科覆盖语义）；
                // 真实行 → PUT 原地改
                const res = sc.isZeroPending
                    ? await postScore({ name: this.student.name, score: score, subject_id: sc.subject_id })
                    : await updateScore(this.student.name, { score: score, subject_id: sc.subject_id });
                const data = await res.json();
                if (!res.ok) {
                    this.error = data.error || "修改失败";
                    return;
                }
                this.cancelEdit();
                this.ok();
                this.showSuccess(`成绩已保存：${sc.subject} ${score} 分`);
            } finally {
                this.busy = false;                 // 无论成败都解锁按钮
            }
        },
        // ---- 删单科（两段式） ----
        async doDeleteScore(sc) {
            if (this.busy) return;
            this.confirmDelId = null;
            this.busy = true;
            try {
                const res = await deleteScore(this.student.name, sc.subject_id);
                const data = await res.json();
                if (!res.ok) {
                    this.error = data.error || "删除失败";
                    return;
                }
                this.ok();
                this.showSuccess(`${sc.subject} 成绩已删除`);
            } finally {
                this.busy = false;
            }
        },
        // ---- 加成绩 ----
        async addScore() {
            if (this.busy) return;                 // 防连点：上一发还在飞（真实事故：1 秒 7 发同科请求）
            const score = parseFloat(this.addVal);
            if (isNaN(score) || score < 0 || score > 100) {
                this.error = "请选择科目并输入 0~100 的数字成绩";
                return;
            }
            if (this.addMode === "new") return this.addScoreNewSubject(score);
            if (!this.addSubjectId) {
                this.error = "请选择科目并输入 0~100 的数字成绩";
                return;
            }
            this.busy = true;
            try {
                const res = await postScore({ name: this.student.name, score: score, subject_id: Number(this.addSubjectId) });
                const data = await res.json();
                if (!res.ok) {
                    this.error = data.error || "添加失败";
                    return;
                }
                const subjName = this.subjectNameOf(this.addSubjectId);  // 先取名再清空（原顺序 bug：清空后永远显示"科目"）
                this.addSubjectId = "";
                this.addVal = "";
                this.ok();
                this.showSuccess(`成绩已添加：${subjName} ${score} 分`);
            } finally {
                this.busy = false;
            }
        },
        // ---- 加成绩（new 模式）：两连发：建科目 → 加成绩 ----
        async addScoreNewSubject(score) {
            if (this.busy) return;                 // 防连点：与 addScore 共用同一把 busy 锁
            if (!this.addNewName) {
                this.error = "请输入新科目名和 0~100 的数字成绩";
                return;
            }
            this.busy = true;
            try {
                await this.addScoreNewSubjectInner(score);
            } finally {
                this.busy = false;
            }
        },
        async addScoreNewSubjectInner(score) {
            // 第一发：建科目。409 = 重名，不算错——查清单复用已有科目的 id
            const res = await createSubject(this.addNewName);
            let subjectId;
            if (res.ok) {
                const data = await res.json();
                subjectId = data.id;
            } else if (res.status === 409) {
                const listRes = await fetchSubjects();
                const list = await listRes.json();
                const found = (Array.isArray(list) ? list : [])
                    .find(s => s.name === this.addNewName);
                if (!found) {
                    this.error = "科目已存在但没找到，请刷新后重试";
                    return;
                }
                subjectId = found.id;
            } else {
                const data = await res.json().catch(() => ({}));
                this.error = data.error || "新建科目失败";
                return;
            }
            // 第二发：用（新建或复用的）科目 id 加成绩
            const res2 = await postScore({ name: this.student.name, score: score, subject_id: subjectId });
            const data2 = await res2.json();
            if (!res2.ok) {
                this.error = data2.error || "添加失败";
                return;
            }
            this.addNewName = "";
            this.addVal = "";
            this.addMode = "pick";
            this.ok();
            this.showSuccess(`成绩已添加：${this.addNewName} ${score} 分`);
        },
        // ---- 加成绩模式切换 ----
        startNewSubject() {
            this.addMode = "new";
            this.addSubjectId = "";
            this.error = "";
        },
        backToPick() {
            this.addMode = "pick";
            this.addNewName = "";
            this.error = "";
        },
        subjectNameOf(subjectId) {
            const s = this.subjects.find(x => String(x.id) === String(subjectId));
            return s ? s.name : "科目";
        },
        // ---- 名次走势 ----
        toggleTrend() {
            this.trendOpen = !this.trendOpen;
            if (this.trendOpen && !this.trendStarted) {
                this.trendStarted = true;
                // 首次展开默认画综合科：科目清单里找名字，找不到就画第一科
                // （赋值触发 watch → loadTrend；科目清单为空则无从画起）
                const zonghe = this.subjects.find(s => s.name === "综合");
                if (this.subjects.length > 0) {
                    this.trendSubjectId = zonghe ? zonghe.id : this.subjects[0].id;
                }
            }
        },
        async loadTrend() {
            if (!this.trendSubjectId) return;
            try {
                const res = await fetchRankTrend(this.student.name, this.trendSubjectId);
                if (!res.ok) { this.trendEmpty = true; return; }
                const data = await res.json();
                const pts = data.points || [];
                this.trendEmpty = pts.length === 0;
                if (this.trendEmpty) return;
                await this.renderTrend(data.subject, pts);
            } catch {
                this.trendEmpty = true;        // 拉取失败 = 没图可画，不冒充数据
            }
        },
        async renderTrend(subject, pts) {
            if (!echartsModule) echartsModule = await import("echarts");
            if (!this.trendChart) this.trendChart = echartsModule.init(this.$refs.trendEl);
            this.trendChart.setOption({
                title: { text: `${this.student.name}·${subject} 班内名次`, left: "center", textStyle: { fontSize: 13 } },
                tooltip: {
                    trigger: "axis",
                    formatter: p => `${p[0].axisValue}：第 ${p[0].value} 名（${pts[p[0].dataIndex].score} 分）`,
                },
                grid: { left: 40, right: 20, top: 32, bottom: 46 },
                xAxis: { type: "category", data: pts.map(p => String(p.time).replace("T", " ").slice(5, 16)) },
                // 名次轴倒过来：第 1 名在顶上（inverse），名次是整数（minInterval: 1）
                yAxis: { type: "value", inverse: true, min: 1, minInterval: 1 },
                series: [{
                    type: "line",
                    data: pts.map(p => p.rank),
                    itemStyle: { color: "#6366f1" },
                    label: { show: true, formatter: "第{c}" },
                }],
            });
        },
        // ---- 转班 ----
        startTransfer() {
            this.transferring = true;
            // 预选当前班：从卡片班级文本找不到 id，用 0 兜底（未分班），用户自己选
            this.transferClassId = this.student.classId || 0;
        },
        cancelTransfer() {
            this.transferring = false;
            this.transferClassId = 0;
        },
        async saveTransfer() {
            const res = await transferClass(this.student.name, Number(this.transferClassId));
            const data = await res.json();
            if (!res.ok) {
                this.error = data.error || "转班失败";
                return;
            }
            this.cancelTransfer();
            this.ok();
        },
        // ---- 删学生（两段式，进回收站） ----
        async doDeleteStudent() {
            this.confirmDelStudent = false;
            const res = await deleteStudent(this.student.name);
            const data = await res.json();
            if (!res.ok) {
                this.error = data.error || "删除失败";
                return;
            }
            this.$emit("changed");
            this.$emit("close");  // 人已进回收站，卡片关闭
        },
    },
};
</script>

<style scoped>
.profile-mask {
    position: fixed; inset: 0;
    background: rgba(30, 27, 75, 0.45);   /* 深靛调遮罩，比纯黑柔和 */
    display: flex; align-items: center; justify-content: center;
    z-index: 100;
}

.profile-card {
    background: rgba(255, 255, 255, 0.9);
    backdrop-filter: blur(14px);
    border: 1px solid rgba(255, 255, 255, 0.7);
    border-radius: var(--radius);
    padding: 20px 28px;
    max-width: 680px;
    width: 92%;
    max-height: 86vh;
    overflow-y: auto;
    box-shadow: 0 12px 40px rgba(30, 27, 75, 0.3);
}

.profile-card h2 { margin: 0 0 10px; font-size: 18px; }
.profile-card h3 { margin: 16px 0 6px; font-size: 15px; }

.summary {
    display: flex; flex-wrap: wrap; gap: 14px;
    padding: 8px 12px;
    background: rgba(99, 102, 241, 0.08);
    border-radius: 8px;
    font-size: 14px;
    align-items: center;
}

.score-table { border-collapse: collapse; width: 100%; }
.score-table th, .score-table td {
    border: 1px solid #e2e8f0;
    padding: 5px 12px;
    font-size: 14px;
    text-align: center;
}
.score-table th { background: rgba(99, 102, 241, 0.12); }
.score-table tbody tr:nth-child(even) { background: rgba(99, 102, 241, 0.04); }
.score-table tbody tr:hover { background: rgba(99, 102, 241, 0.08); }

.add-row { display: flex; gap: 8px; margin-top: 10px; align-items: center; }
.del-student-row { margin-top: 14px; padding-top: 10px; border-top: 1px dashed #e2e8f0; }
.danger-text { color: #dc2626; margin-right: 8px; }

.mini-btn {
    background: none; border: none; color: var(--primary);
    cursor: pointer; font-size: 13px; margin-right: 6px;
    border-radius: 6px; padding: 2px 6px;
}
.mini-btn:hover { background: rgba(99, 102, 241, 0.12); }
.del-text { color: #dc2626; }
.del-text:hover { background: rgba(220, 38, 38, 0.1) !important; }
.ok-btn {
    background: linear-gradient(135deg, #10b981, #059669); border: none; color: #fff;
    border-radius: 8px; padding: 4px 12px; cursor: pointer; font-size: 13px;
}
.cancel-btn {
    background: #f1f5f9; border: none; color: var(--muted);
    border-radius: 8px; padding: 4px 12px; cursor: pointer; font-size: 13px; margin-left: 6px;
}
.danger-btn {
    background: var(--grad-danger); border: none; color: #fff;
    border-radius: 8px; padding: 4px 12px; cursor: pointer; font-size: 13px;
}
.inline-select {
    padding: 4px 8px; border: 1px solid var(--primary); border-radius: 8px; outline: none;
}
.edit-input {
    width: 64px; padding: 4px 6px;
    border: 1px solid var(--primary); border-radius: 8px; outline: none;
    transition: box-shadow 0.15s;
}
.edit-input:focus, .inline-select:focus {
    box-shadow: var(--ring);
}
.new-name-input { width: 96px; }
.err { color: #dc2626; }
.load-failed {
    color: #dc2626; background: #fee2e2;
    padding: 8px 14px; border-radius: 8px; font-size: 13px;
    margin: 8px 0;
}
.success-msg {
    color: #059669;
    background: #dcfce7;
    padding: 4px 12px;
    border-radius: 8px;
    font-size: 13px;
}
.zero-pending td { color: #94a3b8; }
.rank-summary { color: var(--muted); }
.rank-summary::first-letter { color: var(--primary); }
.rank-badge {
    display: inline-block; margin-left: 6px; padding: 0 6px;
    background: #f1f5f9; color: var(--muted);
    border-radius: 8px; font-size: 11px;
}
.trend-row { display: flex; gap: 10px; align-items: center; margin-bottom: 6px; }
.trend-empty { color: var(--muted); font-size: 13px; }
.trend-chart { width: 100%; height: 220px; background: #fff; border-radius: 8px; }
</style>
