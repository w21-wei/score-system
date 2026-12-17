<!-- 回收站组件：纯展示 + 广播事件。
     还原/彻底删除的实际逻辑都在父组件里。 -->
<template>
    <div class="trash-panel">
        <h3>♻️ 回收站（被删除的学生躺在这里，随时可还原）</h3>
        <p v-if="trash.length === 0">回收站是空的</p>
        <table v-else>
            <thead>
                <tr>
                    <th>姓名</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>
                <tr v-for="t in trash" :key="t.id">
                    <td>{{ t.name }}</td>
                    <td>
                        <button @click="$emit('restore', t.name)">还原</button>
                        <button class="del-btn" @click="$emit('purge', t.name)">彻底删除</button>
                    </td>
                </tr>
            </tbody>
        </table>
    </div>
</template>

<script>
export default {
    props: {
        trash: { type: Array, required: true },
    },
    emits: ['restore', 'purge'],
};
</script>

<style scoped>
.trash-panel {
    background: #fef9e7;
    border: 1px dashed #f0c419;
    border-radius: 8px;
    padding: 12px 24px;
    margin-top: 16px;
    text-align: left;
}

.trash-panel table {
    box-shadow: none;
    width: 100%;
}

.trash-panel button {
    margin-right: 8px;
    padding: 4px 12px;
    border: none;
    border-radius: 8px;
    cursor: pointer;
    background: var(--grad);
    color: #ffffff;
}

.trash-panel .del-btn {
    background: none;
    color: #dc2626;
}

.trash-panel .del-btn:hover {
    text-decoration: underline;
}
</style>
