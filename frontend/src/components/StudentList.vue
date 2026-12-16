<!-- 子组件：只读列表（主页只负责查看总体信息）。
     姓名/班级/平均分/排名/状态 + 点姓名打开学生卡片——
     所有增删改都在卡片里做（见 StudentProfile.vue，契约：学生卡片操作中枢）。 -->
<template>
    <table>
        <thead>
            <tr>
                <th>姓名</th>
                <th>班级</th>
                <!-- 按科目筛选时列头带科目名：让"平均分是哪科的一眼可辨" -->
                <th>{{ currentSubject ? `${currentSubject}·平均分` : '平均分' }}</th>
                <!-- 选了班 → 班内名次，列头跟着说清口径（与"数学·平均分"同套路） -->
                <th>{{ rankScope ? `${rankScope}·排名` : '排名' }}</th>
                <th>状态</th>
            </tr>
        </thead>
        <tbody>
            <tr v-for="s in students" :key="s.name">
                <td>
                    <!-- 姓名可点击：打开学生卡片（App 编排弹窗） -->
                    <a href="javascript:void(0)" class="name-link" @click="$emit('profile', s.name)">{{ s.name }}</a>
                </td>
                <td>{{ s.className || '未分班' }}</td>
                <td>
                    <span>{{ s.avg === null ? '暂无' : s.avg.toFixed(1) }}</span>
                </td>
                <!-- 排名：ranks 是 App 拉来的 {姓名: 名次} 映射；无成绩的不在映射里 → — -->
                <td>{{ ranks[s.name] || '—' }}</td>
                <td><span class="badge" :class="s.status">{{ s.statusText }}</span></td>
            </tr>
        </tbody>
    </table>
</template>

<script>
export default {
    props: {
        students: { type: Array, required: true },
        currentSubject: { type: String, default: '' }, // 当前科目筛选的名字（''=全部科目聚合）
        ranks: { type: Object, default: () => ({}) },  // {姓名: 名次}（App 从 /api/rank 拉来）
        rankScope: { type: String, default: '' },      // 排名口径的班级名（''=跨班总榜）
    },
    emits: ['profile'],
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

.name-link {
    color: #2c3e50;
    font-weight: bold;
    text-decoration: none;
    border-bottom: 1px dashed #7f8c8d;
}

.name-link:hover { color: #3498db; border-bottom-color: #3498db; }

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
