<!-- 班级报告：选一个班，一页纸出全——概要 + 各科均分柱状图 + 单科冠军 +
     分数段分布色条 + 学生名次表。数据来自 /api/report/class/<id>（一条接口全包）。
     echarts 动态 import（按需加载），模块对象缓存在组件顶层（不进 data，见 #52 教训）。-->
<template>
    <div class="report">
        <div class="report-bar">
            <select v-model.number="classId" class="inline-select" aria-label="选择班级">
                <option v-for="c in classes" :key="c.id" :value="c.id">{{ c.name }}（{{ c.count }} 人）</option>
            </select>
            <span v-if="error" class="err">{{ error }}</span>
        </div>

        <template v-if="report">
            <div class="summary">
                <span>👥 {{ report.student_count }} 人</span>
                <span>全科平均分：{{ report.overall_avg === null ? '暂无' : report.overall_avg }}</span>
            </div>

            <div ref="chartEl" class="chart"></div>

            <h4>🏆 单科冠军</h4>
            <ul class="tops">
                <li v-for="s in report.subjects" :key="s.name">
                    {{ s.name }}：{{ s.tops.join("、") }}（{{ s.top_score }} 分）
                </li>
            </ul>

            <h4>📊 分数段分布（按每人全科平均分）</h4>
            <div class="bands">
                <div v-for="b in report.distribution" :key="b.key" class="band-row">
                    <span class="band-label">{{ b.label }}</span>
                    <div class="band-track">
                        <div class="band-fill" :style="{ width: bandWidth(b.count) }"></div>
                    </div>
                    <span class="band-count">{{ b.count }} 人</span>
                </div>
            </div>

            <h4>🏅 学生名次表</h4>
            <table class="rank-table">
                <thead><tr><th>名次</th><th>姓名</th><th>门数</th><th>平均分</th></tr></thead>
                <tbody>
                    <tr v-for="s in report.students" :key="s.name" :class="{ 'no-score': s.rank === null }">
                        <td>{{ s.rank === null ? '—' : s.rank }}</td>
                        <td>{{ s.name }}</td>
                        <td>{{ s.count }}</td>
                        <td>{{ s.avg === null ? '—' : s.avg }}</td>
                    </tr>
                </tbody>
            </table>
        </template>
        <p v-else-if="!error" class="hint">{{ classes.length === 0 ? '还没有班级，先去"班级管理"建一个' : '选择一个班级查看报告' }}</p>
    </div>
</template>

<script>
import { fetchClassReport, fetchClasses } from "../api";

// echarts 模块缓存放组件顶层：模块是"说明书"不是"数据"，进 data 会被响应式代理炸掉（#52 教训）
let echartsModule = null;

export default {
    name: "ClassReport",
    data() {
        return {
            classes: [], classId: null, report: null,
            error: "", chart: null,
        };
    },
    watch: {
        classId() { this.load(); },
    },
    async mounted() {
        try {
            const res = await fetchClasses();
            this.classes = await res.json();
            if (this.classes.length > 0) {
                this.classId = this.classes[0].id;   // watch 触发首次加载
            }
        } catch {
            this.error = "班级清单加载失败，请刷新重试";
        }
    },
    beforeUnmount() {
        if (this.chart) this.chart.dispose();
    },
    methods: {
        bandWidth(count) {
            const max = Math.max(...this.report.distribution.map(b => b.count), 1);
            return `${Math.round((count / max) * 100)}%`;
        },
        async load() {
            if (!this.classId) return;
            try {
                const res = await fetchClassReport(this.classId);
                if (!res.ok) {
                    const data = await res.json();
                    this.error = data.error || "报告加载失败";
                    this.report = null;
                    return;
                }
                this.error = "";
                this.report = await res.json();
                await this.renderChart();
            } catch {
                this.error = "报告加载失败，请重试";
                this.report = null;
            }
        },
        async renderChart() {
            if (!this.report.subjects.length) return;
            if (!echartsModule) echartsModule = await import("echarts");
            if (!this.chart) this.chart = echartsModule.init(this.$refs.chartEl);
            this.chart.setOption({
                title: { text: `${this.report.class_name} · 各科平均分`, left: "center", textStyle: { fontSize: 14 } },
                tooltip: { trigger: "axis", formatter: p => `${p[0].name}：${p[0].value} 分` },
                grid: { left: 50, right: 20, top: 36, bottom: 30 },
                xAxis: { type: "category", data: this.report.subjects.map(s => s.name) },
                yAxis: { type: "value", max: 100 },
                series: [{
                    type: "bar",
                    data: this.report.subjects.map(s => s.avg),
                    itemStyle: { color: "#6366f1" },
                    label: { show: true, position: "top", formatter: "{c}" },
                }],
            });
        },
    },
};
</script>

<style scoped>
.report-bar { display: flex; gap: 12px; align-items: center; margin-bottom: 12px; }
.inline-select { padding: 6px 10px; border: 1px solid var(--primary); border-radius: 8px; outline: none; }
.summary {
    display: flex; gap: 18px; padding: 8px 14px; margin-bottom: 10px;
    background: rgba(99, 102, 241, 0.08); border-radius: 8px; font-size: 14px;
}
.chart { width: 100%; height: 260px; background: #fff; border-radius: 8px; margin-bottom: 8px; }
h4 { margin: 14px 0 6px; font-size: 14px; }
.tops { margin: 0; padding-left: 20px; font-size: 14px; line-height: 1.9; }
.band-row { display: flex; align-items: center; gap: 10px; margin: 4px 0; font-size: 13px; }
.band-label { width: 110px; color: var(--muted); text-align: right; }
.band-track { flex: 1; height: 14px; background: rgba(99, 102, 241, 0.1); border-radius: 7px; overflow: hidden; }
.band-fill { height: 100%; background: linear-gradient(90deg, #6366f1, #8b5cf6); border-radius: 7px; }
.band-count { width: 44px; }
.rank-table { border-collapse: collapse; width: 100%; }
.rank-table th, .rank-table td { border: 1px solid #e2e8f0; padding: 5px 12px; font-size: 14px; text-align: center; }
.rank-table th { background: rgba(99, 102, 241, 0.12); }
.rank-table tbody tr:nth-child(even) { background: rgba(99, 102, 241, 0.04); }
.no-score td { color: #94a3b8; }
.err { color: #dc2626; }
.hint { color: var(--muted); }
</style>
