<!-- 子组件：只负责"展示学生列表"这一件事。
     数据从父组件通过 props 传入，本组件不关心数据从哪来。 -->
<template>
    <ul class="student-list">
        <li v-for="s in students" :key="s.name">
            {{ s.name }} — {{ s.avg === null ? '暂无' : s.avg.toFixed(1) }} 分
            <span class="badge" :class="s.status">{{ s.statusText }}</span>
        </li>
    </ul>
</template>

<script>
export default {
    // props：子组件的"入口参数声明"。
    // required: true 表示父组件必须传，漏传时 Vue 会发警告。
    props: {
        students: { type: Array, required: true },
    },
};
</script>

<!-- scoped：样式只作用于本组件，不污染全局 -->
<style scoped>
.student-list {
    list-style: none;
    padding: 0;
    text-align: left;
}

.student-list li {
    padding: 8px 0;
    border-bottom: 1px solid #ecf0f1;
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
