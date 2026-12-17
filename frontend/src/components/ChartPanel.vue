<!-- 图表面板：分布环形图 + 学生平均分横向柱状图。
     注意：本文件用 Options API（与本项目其他组件一致）；
     Composition API（script setup）是另一种写法，各自成套，不混用。 -->
<template>
    <div class="charts">
        <div ref="pieEl" class="chart pie"></div>
        <div ref="barEl" class="chart bar"></div>
        <div ref="subjEl" class="chart subj"></div>
        <div ref="clsEl" class="chart cls"></div>
        <div ref="heatEl" class="chart heat"></div>
    </div>
</template>

<script>
import {
    fetchDistribution,
    fetchAllStudentsForChart,
    fetchStatsSubjects,
    fetchStatsClasses,
    fetchHeatmap,
} from "../api";

export default {
    name: "ChartPanel",
    data() {
        return { pieChart: null, barChart: null, subjChart: null, clsChart: null, heatChart: null };
    },
    async mounted() {
        // 并行拉六份东西：分布数据 + 全量学生 + 各科统计 + 各班统计 + 热力图 + echarts 模块本身。
        // 动态 import() 让 Vite 把 echarts 拆成独立文件：
        // 页面打开时不用下载几百 KB 的图表库，真画图那一刻才去取。
        const [distRes, stuRes, subRes, clsRes, heatRes, echarts] = await Promise.all([
            fetchDistribution(),
            fetchAllStudentsForChart(),
            fetchStatsSubjects(),
            fetchStatsClasses(),
            fetchHeatmap(),
            import("echarts"),
        ]);
        const dist = await distRes.json();
        const stu = await stuRes.json();
        const sub = await subRes.json();
        const cls = await clsRes.json();
        const heat = await heatRes.json();

        this.pieChart = echarts.init(this.$refs.pieEl);
        this.barChart = echarts.init(this.$refs.barEl);
        this.subjChart = echarts.init(this.$refs.subjEl);
        this.clsChart = echarts.init(this.$refs.clsEl);
        this.heatChart = echarts.init(this.$refs.heatEl);
        this.renderPie(dist.bands);
        this.renderBar(stu.students.filter(s => s.avg !== null));
        this.renderSubjects(sub.filter(s => s.avg !== null));
        this.renderClasses(cls.filter(c => c.avg !== null));
        this.renderHeatmap(heat);
    },
    beforeUnmount() {
        // 组件销毁时释放图表实例，防内存泄漏
        if (this.pieChart) this.pieChart.dispose();
        if (this.barChart) this.barChart.dispose();
        if (this.subjChart) this.subjChart.dispose();
        if (this.clsChart) this.clsChart.dispose();
        if (this.heatChart) this.heatChart.dispose();
    },
    methods: {
        renderPie(bands) {
            this.pieChart.setOption({
                title: { text: "成绩分布", left: "center", textStyle: { fontSize: 14 } },
                tooltip: { trigger: "item", formatter: "{b}: {c} 人 ({d}%)" },
                series: [{
                    type: "pie",
                    radius: ["35%", "65%"],
                    data: bands.map(b => ({ name: b.label, value: b.count }))
                               .filter(d => d.value > 0),
                    label: { formatter: "{b}\n{c} 人" },
                }],
            });
        },
        renderBar(students) {
            // 按平均分降序；横向柱状图 = xAxis 是值、yAxis 是类目
            const sorted = [...students].sort((a, b) => b.avg - a.avg);
            this.barChart.setOption({
                title: { text: "学生平均分", left: "center", textStyle: { fontSize: 14 } },
                tooltip: { trigger: "axis", formatter: p => `${p[0].name}：${p[0].value} 分` },
                grid: { left: 90 },
                xAxis: { type: "value", max: 100 },
                yAxis: { type: "category", data: sorted.map(s => s.name) },
                series: [{
                    type: "bar",
                    data: sorted.map(s => Math.round(s.avg * 10) / 10),
                    itemStyle: { color: "#6366f1" },
                    label: { show: true, position: "right", formatter: "{c}" },
                }],
            });
        },
        renderSubjects(stats) {
            // 各科平均分对比：后端已按平均分降序；没成绩的科目（avg=null）已被过滤
            this.subjChart.setOption({
                title: { text: "各科平均分", left: "center", textStyle: { fontSize: 14 } },
                tooltip: { trigger: "axis", formatter: p => `${p[0].name}：${p[0].value} 分` },
                grid: { left: 60 },
                xAxis: { type: "category", data: stats.map(s => s.name) },
                yAxis: { type: "value", max: 100 },
                series: [{
                    type: "bar",
                    data: stats.map(s => Math.round(s.avg * 10) / 10),
                    itemStyle: { color: "#10b981" },
                    label: { show: true, position: "top", formatter: "{c}" },
                }],
            });
        },
        renderClasses(stats) {
            // 各班平均分对比：与科目图同款画法，配色区分（紫）；后端已按平均分降序
            this.clsChart.setOption({
                title: { text: "各班平均分", left: "center", textStyle: { fontSize: 14 } },
                tooltip: {
                    trigger: "axis",
                    formatter: p => `${p[0].name}：${p[0].value} 分（${stats[p[0].dataIndex].count} 人）`,
                },
                grid: { left: 60 },
                xAxis: { type: "category", data: stats.map(s => s.name) },
                yAxis: { type: "value", max: 100 },
                series: [{
                    type: "bar",
                    data: stats.map(s => Math.round(s.avg * 10) / 10),
                    itemStyle: { color: "#8b5cf6" },
                    label: { show: true, position: "top", formatter: "{c}" },
                }],
            });
        },
        renderHeatmap(h) {
            // 班级×科目 热力图：后端 data 是 [行号(班), 列号(科), 均分]，
            // echarts heatmap 的坐标约定是 [xIndex, yIndex, value] → 转成 [列, 行]。
            // visualMap 把分数映射成颜色：红(差)→黄→绿(好)，颜色深浅一眼看出强弱。
            this.heatChart.setOption({
                title: { text: "班级×科目 强弱热力图", left: "center", textStyle: { fontSize: 14 } },
                tooltip: {
                    position: "top",
                    formatter: p => `${h.classes[p.value[1]]}·${h.subjects[p.value[0]]}：${p.value[2]} 分`,
                },
                grid: { left: 70, right: 60, top: 36, bottom: 50 },
                xAxis: { type: "category", data: h.subjects, splitArea: { show: true } },
                yAxis: { type: "category", data: h.classes, splitArea: { show: true } },
                visualMap: {
                    min: 40, max: 100, calculable: false, orient: "horizontal",
                    left: "center", bottom: 0,
                    inRange: { color: ["#e74c3c", "#f39c12", "#f1c40f", "#2ecc71"] },
                },
                series: [{
                    type: "heatmap",
                    data: h.data.map(([row, col, avg]) => [col, row, Math.round(avg * 10) / 10]),
                    label: { show: true },
                }],
            });
        },
    },
};
</script>

<style scoped>
.charts { display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 16px; }
.chart { background: #fff; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }
.pie { width: 320px; height: 300px; }
.bar { flex: 1; min-width: 320px; height: 300px; }
.subj { flex: 1; min-width: 320px; height: 300px; }
.cls { flex: 1; min-width: 320px; height: 300px; }
.heat { flex: 1 1 100%; min-width: 420px; height: 320px; }
</style>
