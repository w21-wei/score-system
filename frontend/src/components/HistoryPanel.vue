<!-- 历史面板：纯展示。记录数据由父组件通过 props 传入，close 事件交回父组件。 -->
<template>
    <div class="history-panel">
        <h3>📜 {{ name }} 的成绩变更历史</h3>
        <p v-if="records.length === 0">暂无变更记录</p>
        <table v-else>
            <thead>
                <tr>
                    <th>动作</th>
                    <th>旧值</th>
                    <th>新值</th>
                    <th>操作者</th>
                    <th>时间</th>
                </tr>
            </thead>
            <tbody>
                <tr v-for="(r, i) in records" :key="i">
                    <td>{{ r.action }}</td>
                    <td>{{ r.old === null ? '—' : r.old }}</td>
                    <td>{{ r.new === null ? '—' : r.new }}</td>
                    <td>{{ r.operator || '—' }}</td>
                    <td>{{ r.time }}</td>
                </tr>
            </tbody>
        </table>

        <!-- 成绩变化折线图：≥2 个数值型记录才画（转班记录无数值，自动跳过） -->
        <div ref="chartEl" class="history-chart" v-show="scorePoints.length >= 2"></div>

        <button class="close-btn" @click="$emit('close')">关闭</button>
    </div>
</template>

<script>
export default {
    props: {
        name: { type: String, required: true },
        records: { type: Array, required: true },
    },
    emits: ['close'],
    data() {
        return { chart: null };
    },
    computed: {
        // 数值型记录 → [时间, 分数] 点列，按时间正序（接口给的是倒序）
        scorePoints() {
            return this.records
                .filter(r => typeof r.new === 'number')
                .slice()
                .sort((a, b) => (a.time < b.time ? -1 : 1))
                .map(r => [r.time, r.new]);
        },
    },
    async mounted() {
        if (this.scorePoints.length < 2) return;  // 少于两个点画不出趋势
        // 动态 import：echarts 按需加载（遵守 PR#3 定下的模式，不给主包增重）
        const echarts = await import('echarts');
        this.chart = echarts.init(this.$refs.chartEl);
        this.chart.setOption({
            title: { text: '成绩变化趋势', left: 'center', textStyle: { fontSize: 14 } },
            tooltip: { trigger: 'axis' },
            grid: { left: 40, right: 16, top: 40, bottom: 60 },
            xAxis: { type: 'category', data: this.scorePoints.map(p => p[0]) },
            yAxis: { type: 'value', min: 0, max: 100 },
            series: [{
                type: 'line',
                data: this.scorePoints.map(p => p[1]),
                smooth: true,
                itemStyle: { color: '#6366f1' },
            }],
        });
    },
    beforeUnmount() {
        if (this.chart) this.chart.dispose();  // 防内存泄漏（与 ChartPanel 同款配对）
    },
};
</script>

<style scoped>
.history-panel {
    background: rgba(99, 102, 241, 0.07);
    border: 1px solid rgba(99, 102, 241, 0.35);
    border-radius: var(--radius);
    padding: 12px 24px;
    margin-top: 16px;
    text-align: left;
}

.history-panel table {
    box-shadow: none;
    width: 100%;
    margin-bottom: 12px;
}

.history-chart {
    width: 100%;
    height: 260px;
    margin-bottom: 12px;
    background: #ffffff;
    border-radius: 8px;
}

.close-btn {
    padding: 4px 16px;
    border: none;
    border-radius: 8px;
    background: var(--grad);
    color: #ffffff;
    cursor: pointer;
}
</style>
