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
        <tbody v-if="students.length === 0">
            <tr><td colspan="5" class="empty-cell">
                <div class="empty-state">
                    <div class="empty-icon">📭</div>
                    <p class="empty-title">还没有符合条件的学生</p>
                    <p class="empty-hint">换个筛选条件，或用上方表单添加学生并录成绩</p>
                </div>
            </td></tr>
        </tbody>
        <tbody v-else>
            <tr v-for="s in students" :key="s.name">
                <td>
                    <!-- 姓名可点击：打开学生卡片（App 编排弹窗） -->
                    <a href="javascript:void(0)" class="name-link" @click="$emit('profile', s.name)">{{ s.name }}</a>
                </td>
                <td>{{ s.className || '未分班' }}</td>
                <td>
                    <!-- 没考显示 0+未考（可直接去卡片改），不再是"暂无" -->
                    <span v-if="s.avg === null" class="avg-zero">0<span class="zero-tag">未考</span></span>
                    <span v-else>{{ s.avg.toFixed(1) }}</span>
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
    background: rgba(255, 255, 255, 0.82);
    box-shadow: var(--shadow);
    border-radius: var(--radius);
    overflow: hidden;
    width: 100%;
    margin-bottom: 16px;
}

th {
    background: var(--grad);
    color: #ffffff;
    padding: 12px 24px;
}

td {
    padding: 12px 24px;
    text-align: center;
    border-top: 1px solid #ecf0f1;
}

/* 斑马纹：偶数行淡靛蓝（写在 hover 之前，悬停时 hover 覆盖它） */
tbody tr:nth-child(even) {
    background: rgba(99, 102, 241, 0.045);
}

tbody tr:hover {
    background: rgba(99, 102, 241, 0.08);
}

.empty-cell { padding: 28px 12px; }
.empty-state { text-align: center; color: var(--muted); }
.empty-icon { font-size: 34px; margin-bottom: 6px; }
.empty-title { font-size: 15px; color: var(--text); margin: 0 0 4px; }
.empty-hint { font-size: 13px; margin: 0; }

.name-link {
    color: var(--text);
    font-weight: bold;
    text-decoration: none;
    border-bottom: 1px dashed var(--primary);
}

.name-link:hover { color: var(--primary); }

.badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 10px;
    font-size: 13px;
}

.badge.pass { background: #dcfce7; color: #15803d; }
.badge.fail { background: #fee2e2; color: #b91c1c; }
.badge.none { background: #f1f5f9; color: var(--muted); }
.avg-zero { color: #94a3b8; }
.zero-tag {
    display: inline-block; margin-left: 4px; padding: 0 6px;
    background: #f1f5f9; color: var(--muted);
    border-radius: 8px; font-size: 11px;
}
</style>
