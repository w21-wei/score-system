<!-- 子组件：纯展示。只接收 students（筛选后的数组），画出完整表格。
     没有任何按钮和业务逻辑 —— 那些留给后面的子步。 -->
<template>
    <table>
        <thead>
            <tr>
                <th>姓名</th>
                <th>门数</th>
                <th>平均分</th>
                <th>状态</th>
                <th>操作</th>
            </tr>
        </thead>
        <tbody>
            <tr v-for="s in students" :key="s.name">
                <td>{{ s.name }}</td>
                <td>{{ s.count }}</td>
                <td>{{ s.avg === null ? '暂无' : s.avg.toFixed(1) }}</td>
                <td><span class="badge" :class="s.status">{{ s.statusText }}</span></td>
                <td>
                    <!-- $emit('remove', 名字)：向父组件广播"用户想删这个人"，
                         自己不执行删除 —— 删不删、怎么删是父组件的事 -->
                    <button class="del-btn" @click="$emit('remove', s.name)">删除</button>
                </td>
            </tr>
        </tbody>
    </table>
</template>

<script>
export default {
    props: {
        students: { type: Array, required: true },
    },
    // emits：声明本组件会向父组件广播的事件名单
    emits: ['remove'],
};
</script>

<style scoped>
table {
    border-collapse: collapse;
    background: #ffffff;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
    border-radius: 8px;
    overflow: hidden;
    width: 100%;
    margin-bottom: 16px;
}

th {
    background: #3498db;
    color: #ffffff;
    padding: 12px 24px;
}

td {
    padding: 12px 24px;
    text-align: center;
    border-top: 1px solid #ecf0f1;
}

tbody tr:hover {
    background: #eaf4fd;
}

.badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 10px;
    font-size: 13px;
}

.badge.pass { background: #d4efdf; color: #1e8449; }
.badge.fail { background: #fadbd8; color: #c0392b; }
.badge.none { background: #eaeded; color: #7f8c8d; }
</style>
