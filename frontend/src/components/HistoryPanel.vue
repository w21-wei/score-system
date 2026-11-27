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
};
</script>

<style scoped>
.history-panel {
    background: #eaf4fd;
    border: 1px solid #3498db;
    border-radius: 8px;
    padding: 12px 24px;
    margin-top: 16px;
    text-align: left;
}

.history-panel table {
    box-shadow: none;
    width: 100%;
    margin-bottom: 12px;
}

.close-btn {
    padding: 4px 16px;
    border: none;
    border-radius: 4px;
    background: #3498db;
    color: #ffffff;
    cursor: pointer;
}
</style>
