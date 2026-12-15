<!-- 学生详情档案弹窗：头部概要（来自列表行数据） + 各科成绩表 + 内嵌历史面板。
     纯展示组件：所有数据由父组件 App 通过 props 传入（App 负责并行 fetch）。
     close 事件交回父组件关弹窗。 -->
<template>
    <div class="profile-mask" @click.self="$emit('close')">
        <div class="profile-card">
            <h2>👤 {{ student.name }} 的档案</h2>

            <!-- 头部概要：门数/平均分从"全部科目"的成绩列表算全貌（scores 接口不受列表筛选影响），
                 避免在科目筛选下点开档案时，卡片显示的是单科数据 -->
            <div class="summary">
                <span>班级：{{ student.className || '未分班' }}</span>
                <span>门数：{{ subjectCount }} 门有成绩</span>
                <span>平均分：{{ allAvg === null ? '暂无' : allAvg.toFixed(1) }}</span>
                <span class="badge" :class="student.status">{{ student.statusText }}</span>
            </div>

            <!-- 各科成绩 -->
            <h3>📚 各科成绩</h3>
            <p v-if="scores.length === 0">暂无成绩记录</p>
            <table v-else class="score-table">
                <thead>
                    <tr><th>科目</th><th>分数</th></tr>
                </thead>
                <tbody>
                    <tr v-for="sc in scores" :key="sc.subject_id">
                        <td>{{ sc.subject }}</td>
                        <td>{{ sc.score }}</td>
                    </tr>
                </tbody>
            </table>

            <!-- 变更历史：复用 HistoryPanel（含折线图），它的 close 也关整个档案 -->
            <HistoryPanel
                :name="student.name"
                :records="records"
                @close="$emit('close')"
            />
        </div>
    </div>
</template>

<script>
import HistoryPanel from './HistoryPanel.vue'

export default {
    name: "StudentProfile",
    components: { HistoryPanel },
    props: {
        student: { type: Object, required: true },  // 列表行对象（name/className/count/avg/status/statusText）
        scores: { type: Array, default: () => [] },   // 各科成绩 [{subject_id, subject, score}]
        records: { type: Array, default: () => [] },  // 变更历史（HistoryPanel 的 records）
    },
    emits: ['close'],
    computed: {
        // 门数 = 有成绩的科目条数（scores 是"全部科目"的明细，与列表筛选无关）
        subjectCount() {
            return this.scores.length;
        },
        // 全科平均分：直接由明细算，保证卡片与下方成绩表永远一致
        allAvg() {
            if (this.scores.length === 0) return null;
            const sum = this.scores.reduce((acc, s) => acc + Number(s.score), 0);
            return sum / this.scores.length;
        },
    },
};
</script>

<style scoped>
.profile-mask {
    position: fixed; inset: 0;
    background: rgba(0, 0, 0, 0.45);
    display: flex; align-items: center; justify-content: center;
    z-index: 100;
}

.profile-card {
    background: #ffffff;
    border-radius: 10px;
    padding: 20px 28px;
    max-width: 640px;
    width: 92%;
    max-height: 86vh;
    overflow-y: auto;
    box-shadow: 0 6px 24px rgba(0, 0, 0, 0.25);
}

.profile-card h2 { margin: 0 0 10px; font-size: 18px; }
.profile-card h3 { margin: 16px 0 6px; font-size: 15px; }

.summary {
    display: flex; flex-wrap: wrap; gap: 14px;
    padding: 8px 12px;
    background: #f4f8fb;
    border-radius: 6px;
    font-size: 14px;
}

.score-table { border-collapse: collapse; width: 100%; }
.score-table th, .score-table td {
    border: 1px solid #e1e8ed;
    padding: 5px 12px;
    font-size: 14px;
    text-align: center;
}
.score-table th { background: #eaf4fd; }
</style>
