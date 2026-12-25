<!-- 批量录分工作台：选班 + 选科 → 整班名单一行一行录 → 一次提交。
     数据：GET /api/scores/batch 拉整班现况（一次往返，已有分预填）；
     保存：POST /api/scores/batch 逐行容错（合法行入库、非法行进 failed）。
     留空 = 不写（绝不写 0）——没考和考 0 分是两回事（#34 老决策）。-->
<template>
    <div class="batch">
        <div class="pick-bar">
            <select v-model.number="classId" class="inline-select" aria-label="批量录分班级">
                <option value="" disabled>选择班级</option>
                <option v-for="c in classes" :key="c.id" :value="c.id">{{ c.name }}（{{ c.count }} 人）</option>
            </select>
            <select v-model.number="subjectId" class="inline-select" aria-label="批量录分科目">
                <option value="" disabled>选择科目</option>
                <option v-for="s in subjects" :key="s.id" :value="s.id">{{ s.name }}</option>
            </select>
            <button class="save-btn" :disabled="!ready || busy || changedCount === 0" @click="save">
                {{ busy ? "保存中…" : `💾 保存改动（${changedCount} 行）` }}
            </button>
            <span v-if="error" class="err">⚠ {{ error }}</span>
        </div>

        <table v-if="rows.length" class="batch-table">
            <thead><tr><th>姓名</th><th>{{ subjectName }} 分数</th></tr></thead>
            <tbody>
                <tr v-for="r in rows" :key="r.name">
                    <td>{{ r.name }}</td>
                    <td>
                        <input
                            class="score-input"
                            type="number"
                            min="0"
                            max="100"
                            v-model="inputs[r.name]"
                            :placeholder="r.score === null ? '未考' : ''"
                            :aria-label="`${r.name} 的分数`"
                        />
                    </td>
                </tr>
            </tbody>
        </table>

        <div v-if="result" class="result">
            <p class="ok">✅ 已保存 {{ result.saved }} 行</p>
            <p v-for="f in result.failed" :key="f.name" class="fail-row">
                ❌ {{ f.name }}：{{ f.reason }}
            </p>
        </div>
        <p v-else-if="!error" class="hint">
            {{ ready ? "只提交有改动的行；留空 = 不写（未考不是 0 分）" : "选择班级和科目开始" }}
        </p>
    </div>
</template>

<script>
import { fetchClasses, fetchSubjects, fetchBatchScores, saveBatchScores } from "../api";

export default {
    name: "BatchScoreEntry",
    data() {
        return {
            classes: [], subjects: [],
            classId: null, subjectId: null,
            rows: [],            // 整班现况 [{name, score, class_rank}]
            inputs: {},          // { 学生名: 输入框当前值 }（预填已有分）
            busy: false,
            error: "",
            result: null,        // 保存响应 {total, saved, failed}
        };
    },
    computed: {
        ready() {
            return this.classId !== null && this.subjectId !== null;
        },
        subjectName() {
            const s = this.subjects.find(s => s.id === this.subjectId);
            return s ? s.name : "";
        },
        // 有改动的行数：留空不算，与现况相同也不算（避免"更新 80→80"审计噪音）
        changedCount() {
            return this.rows.filter(r => this.rowChanged(r)).length;
        },
    },
    watch: {
        // 班或科任一变化 → 重拉现况（放弃未保存的输入，网格永远是数据库现状）
        // 换场景时才清保存结果；load() 里不能清——保存成功后的刷新会把提示抹掉
        classId() { this.result = null; this.load(); },
        subjectId() { this.result = null; this.load(); },
    },
    async mounted() {
        try {
            const [clsRes, subRes] = await Promise.all([fetchClasses(), fetchSubjects()]);
            this.classes = await clsRes.json();
            this.subjects = await subRes.json();
        } catch {
            this.error = "清单加载失败，请刷新重试";
        }
    },
    methods: {
        async load() {
            if (!this.ready) return;
            try {
                const res = await fetchBatchScores(this.classId, this.subjectId);
                if (!res.ok) {
                    const data = await res.json();
                    this.error = data.error || "现况加载失败";
                    this.rows = [];
                    return;
                }
                this.error = "";
                this.rows = await res.json();
                // 预填已有分（改分场景直接看到现状）；未考行留空
                this.inputs = {};
                for (const r of this.rows) {
                    this.inputs[r.name] = r.score === null ? "" : r.score;
                }
            } catch {
                this.error = "现况加载失败，请重试";
            }
        },
        // 单行判定：留空 = 不写；与现况同值 = 不写；未考行填了任何数 = 新增
        rowChanged(r) {
            const v = this.inputs[r.name];
            if (v === "" || v === null || v === undefined) return false;
            if (r.score === null) return true;
            return Number(v) !== Number(r.score);
        },
        async save() {
            if (this.busy) return;               // busy 锁：防连点（#53 前端层栏杆）
            const payload = this.rows
                .filter(r => this.rowChanged(r))
                .map(r => ({ name: r.name, score: Number(this.inputs[r.name]) }));
            if (payload.length === 0) return;    // 按钮已禁用，双保险
            this.busy = true;
            try {
                const res = await saveBatchScores({ subject_id: this.subjectId, scores: payload });
                this.result = await res.json();
                if (!res.ok) {
                    this.error = this.result.error || "保存失败";
                    this.result = null;
                    return;
                }
                this.error = "";
                await this.load();               // 保存成功 → 重拉现况（网格立即反映新分数）
            } catch {
                this.error = "保存失败，请重试";
            } finally {
                this.busy = false;               // 无论成败都解锁
            }
        },
    },
};
</script>

<style scoped>
.pick-bar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-bottom: 12px; }
.inline-select { padding: 6px 10px; border: 1px solid var(--primary); border-radius: 8px; outline: none; }
.save-btn {
    padding: 7px 14px; border: none; border-radius: 8px; color: #fff;
    background: linear-gradient(135deg, #6366f1, #8b5cf6); cursor: pointer;
}
.save-btn:disabled { opacity: 0.45; cursor: not-allowed; }
.batch-table { border-collapse: collapse; min-width: 320px; }
.batch-table th, .batch-table td { border: 1px solid #e2e8f0; padding: 4px 12px; font-size: 14px; text-align: center; }
.batch-table th { background: rgba(99, 102, 241, 0.12); }
.batch-table tbody tr:nth-child(even) { background: rgba(99, 102, 241, 0.04); }
.score-input { width: 76px; padding: 4px 8px; border: 1px solid #d0d7de; border-radius: 6px; }
.result { margin-top: 10px; font-size: 14px; }
.ok { color: #059669; }
.fail-row { color: #dc2626; }
.err { color: #dc2626; }
.hint { color: var(--muted); }
</style>
