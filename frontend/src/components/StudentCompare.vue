<!-- 学生对比：选 2~4 个学生，各科成绩雷达图同图叠加 + 各科对照表。
     数据全部来自既有接口（fetchStudentScores / fetchSubjects / 全量学生清单）——
     后端零改动，纯前端聚合。echarts 动态 import（按需加载），
     模块对象缓存在组件顶层（不进 data，见 #52 教训）。-->
<template>
    <div class="compare">
        <div class="pick-bar">
            <select
                v-for="n in 4"
                :key="n"
                v-model="picks[n - 1]"
                class="pick"
                :aria-label="`对比学生 ${n}`"
            >
                <option value="">（空）</option>
                <option v-for="s in roster" :key="s.name" :value="s.name">
                    {{ s.name }}（{{ s.avg === null ? "无分" : s.avg }}）
                </option>
            </select>
            <span v-if="error" class="err">⚠ {{ error }}</span>
        </div>

        <template v-if="names.length >= 2">
            <div ref="chartEl" class="chart"></div>

            <h4>📋 各科对照</h4>
            <table class="cmp-table">
                <thead>
                    <tr>
                        <th>科目</th>
                        <th v-for="n in names" :key="n">{{ n }}</th>
                    </tr>
                </thead>
                <tbody>
                    <tr v-for="sub in subjects" :key="sub.id">
                        <td>{{ sub.name }}</td>
                        <td v-for="n in names" :key="n" :class="{ missing: cellOf(n, sub.name) === null }">
                            {{ cellText(n, sub.name) }}
                        </td>
                    </tr>
                </tbody>
            </table>
            <p class="legend-note">"—" = 没考（雷达图上留缺口，不按 0 分算）</p>
        </template>
        <p v-else-if="!error" class="hint">
            {{ roster.length === 0 ? "还没有学生，先去成绩管理添加" : "选 2~4 个学生开始对比" }}
        </p>
    </div>
</template>

<script>
import { fetchAllStudentsForChart, fetchStudentScores, fetchSubjects } from "../api";

// echarts 模块缓存放组件顶层：模块是"说明书"不是"数据"，进 data 会被响应式代理炸掉（#52 教训）
let echartsModule = null;

const PALETTE = ["#6366f1", "#10b981", "#f59e0b", "#ec4899"];

export default {
    name: "StudentCompare",
    data() {
        return {
            roster: [],            // 全量学生清单（下拉选项，自拉）
            subjects: [],          // 科目全集（雷达轴 + 对照表行，自拉一次）
            picks: ["", "", "", ""], // 四个下拉的当前值；""= 该位空缺
            perStudent: {},        // { 学生名: { 科目名: {score, class_rank} } }
            error: "",
            chart: null,
        };
    },
    computed: {
        // 选中的学生名（去空）；watch 它 = "选够人自动出图"
        names() {
            return this.picks.filter(Boolean);
        },
    },
    watch: {
        names() {
            this.load();
        },
    },
    async mounted() {
        // 两份清单并行拉：学生名单 + 科目全集（轴）。任一失败 → 报错横幅
        try {
            const [rosterRes, subjRes] = await Promise.all([
                fetchAllStudentsForChart(),
                fetchSubjects(),
            ]);
            const rosterData = await rosterRes.json();
            this.roster = rosterData.students || [];
            this.subjects = await subjRes.json();
        } catch {
            this.error = "清单加载失败，请刷新重试";
        }
    },
    beforeUnmount() {
        if (this.chart) this.chart.dispose();
    },
    methods: {
        async load() {
            if (this.names.length < 2) {
                this.perStudent = {};
                if (this.chart) this.chart.clear();
                return;
            }
            try {
                // 并行拉每个学生的各科成绩：总耗时 ≈ 最慢的那个请求（Neon 慢链路下的正确姿势）
                const responses = await Promise.all(this.names.map(n => fetchStudentScores(n)));
                const next = {};
                for (let i = 0; i < this.names.length; i++) {
                    if (!responses[i].ok) {
                        this.error = `「${this.names[i]}」的成绩加载失败`;
                        return;
                    }
                    const rows = await responses[i].json();
                    next[this.names[i]] = {};
                    for (const r of rows) {
                        next[this.names[i]][r.subject] = { score: r.score, class_rank: r.class_rank };
                    }
                }
                this.error = "";
                this.perStudent = next;
                await this.renderChart();
            } catch {
                this.error = "成绩加载失败，请重试";
            }
        },
        cellOf(name, subject) {
            const cell = (this.perStudent[name] || {})[subject];
            return cell ? cell.score : null;   // 没考 = null（真实 0 分是 0，照常返回）
        },
        cellText(name, subject) {
            const cell = (this.perStudent[name] || {})[subject];
            if (!cell) return "—";
            return cell.class_rank == null ? `${cell.score}` : `${cell.score}（班内第${cell.class_rank}）`;
        },
        async renderChart() {
            // 图容器在 v-if 里：选够人后 DOM 要等下一拍才挂上，先 nextTick 再 init
            await this.$nextTick();
            if (!echartsModule) echartsModule = await import("echarts");
            if (!this.chart) this.chart = echartsModule.init(this.$refs.chartEl);
            this.chart.setOption({
                title: { text: "学生对比 · 各科雷达", left: "center", textStyle: { fontSize: 14 } },
                legend: { top: 24 },
                tooltip: {},
                radar: {
                    indicator: this.subjects.map(s => ({ name: s.name, max: 100 })),
                    radius: "62%",
                },
                series: [{
                    type: "radar",
                    // 未考该科 → null：echarts 对 null 值断点不连线，缺角即"没考"
                    data: this.names.map((n, i) => ({
                        name: n,
                        value: this.subjects.map(s => this.cellOf(n, s.name)),
                        itemStyle: { color: PALETTE[i % PALETTE.length] },
                        areaStyle: { opacity: 0.08 },
                        connectNulls: false,   // 缺口两端不强行连起来（缺口就是缺口）
                    })),
                }],
            });
        },
    },
};
</script>

<style scoped>
.pick-bar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-bottom: 12px; }
.pick { padding: 6px 10px; border: 1px solid var(--primary); border-radius: 8px; outline: none; }
.chart { width: 100%; height: 340px; background: #fff; border-radius: 8px; margin-bottom: 8px; }
h4 { margin: 14px 0 6px; font-size: 14px; }
.cmp-table { border-collapse: collapse; width: 100%; }
.cmp-table th, .cmp-table td { border: 1px solid #e2e8f0; padding: 5px 12px; font-size: 14px; text-align: center; }
.cmp-table th { background: rgba(99, 102, 241, 0.12); }
.cmp-table tbody tr:nth-child(even) { background: rgba(99, 102, 241, 0.04); }
.missing { color: #94a3b8; }
.legend-note { color: var(--muted); font-size: 12px; }
.err { color: #dc2626; }
.hint { color: var(--muted); }
</style>
