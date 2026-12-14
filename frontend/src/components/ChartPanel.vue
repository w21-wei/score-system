<!-- 图表面板：分布环形图 + 学生平均分横向柱状图。
     注意：本文件用 Options API（与本项目其他组件一致）；
     记账本项目用的是 Composition API——两种写法各自成套，不混用。 -->
<template>
    <div class="charts">
        <div ref="pieEl" class="chart pie"></div>
        <div ref="barEl" class="chart bar"></div>
        <div ref="subjEl" class="chart subj"></div>
    </div>
</template>

<script>
export default {
    name: "ChartPanel",
    data() {
        return { pieChart: null, barChart: null, subjChart: null };
    },
    async mounted() {
        // 并行拉四份东西：分布数据 + 全量学生 + 各科统计 + echarts 模块本身。
        // 动态 import() 让 Vite 把 echarts 拆成独立文件：
        // 页面打开时不用下载几百 KB 的图表库，真画图那一刻才去取。
        const [distRes, stuRes, subRes, echarts] = await Promise.all([
            fetch("/api/stats/distribution"),
            fetch("/api/students?per_page=1000"),
            fetch("/api/stats/subjects"),
            import("echarts"),
        ]);
        const dist = await distRes.json();
        const stu = await stuRes.json();
        const sub = await subRes.json();

        this.pieChart = echarts.init(this.$refs.pieEl);
        this.barChart = echarts.init(this.$refs.barEl);
        this.subjChart = echarts.init(this.$refs.subjEl);
        this.renderPie(dist.bands);
        this.renderBar(stu.students.filter(s => s.avg !== null));
        this.renderSubjects(sub.filter(s => s.avg !== null));
    },
    beforeUnmount() {
        // 组件销毁时释放图表实例，防内存泄漏
        if (this.pieChart) this.pieChart.dispose();
        if (this.barChart) this.barChart.dispose();
        if (this.subjChart) this.subjChart.dispose();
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
                    itemStyle: { color: "#3498db" },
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
                    itemStyle: { color: "#27ae60" },
                    label: { show: true, position: "top", formatter: "{c}" },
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
</style>
