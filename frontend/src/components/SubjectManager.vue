<!-- 科目管理面板：建科目、看成绩条数、删科目。
     与 ClassManager 完全对称的写法：数据由 App 统一持有（录分下拉/筛选器共用同一份），
     操作成功后 emit("changed") 让 App 重拉科目列表。
     删除三分支由后端把关：有成绩 409 / 默认科目"综合" 400 / 空科目 200。 -->
<template>
    <div class="subject-manager">
        <h2>📚 科目管理</h2>

        <div class="row">
            <input v-model.trim="newName" placeholder="新科目名称，如：物理" @keyup.enter="createSubject" />
            <button :disabled="!newName || creating" @click="createSubject">
                {{ creating ? "创建中..." : "建科目" }}
            </button>
        </div>
        <p v-if="error" class="err">{{ error }}</p>

        <table v-if="subjects.length">
            <thead>
                <tr><th>科目</th><th>成绩条数</th><th>权重</th><th></th></tr>
            </thead>
            <tbody>
                <tr v-for="s in subjects" :key="s.id">
                    <td>{{ s.name }}</td>
                    <td>{{ s.count }} 条</td>
                    <td>
                        <!-- 权重 0.1~10，默认 1；改动后点"存权重"提交，全站平均立即按新权重算 -->
                        <input
                            class="weight-input"
                            type="number"
                            min="0.1"
                            max="10"
                            step="0.1"
                            v-model="weightDrafts[s.id]"
                            :aria-label="`${s.name} 权重`"
                        />
                        <button
                            class="save-weight"
                            :disabled="!weightChanged(s) || savingId === s.id"
                            @click="saveWeight(s)"
                        >
                            {{ savingId === s.id ? "保存中…" : "存权重" }}
                        </button>
                    </td>
                    <td>
                        <!-- 默认科目禁删并给出原因；有成绩的科目后端 409 拦截 -->
                        <button
                            class="del"
                            :disabled="s.name === '综合'"
                            :title="s.name === '综合' ? '综合是默认科目，不允许删除' : ''"
                            @click="removeSubject(s)"
                        >
                            {{ confirmId === s.id ? '确认删除？' : '删除' }}
                        </button>
                    </td>
                </tr>
            </tbody>
        </table>
        <p v-else class="hint">还没有科目，先建一个吧。</p>
    </div>
</template>

<script>
import { createSubject, deleteSubject, setSubjectWeight } from "../api";

export default {
    name: "SubjectManager",
    props: {
        subjects: { type: Array, required: true },  // App 统一拉取后传入
    },
    emits: ["changed"],
    data() {
        return { newName: "", creating: false, error: "", confirmId: null,
                 weightDrafts: {}, savingId: null };
    },
    watch: {
        // 科目清单变化（App 重拉/新科目）→ 同步权重草稿
        subjects: {
            immediate: true,
            handler(list) {
                for (const s of list) {
                    if (this.weightDrafts[s.id] === undefined) {
                        this.weightDrafts[s.id] = s.weight ?? 1;
                    }
                }
            },
        },
    },
    methods: {
        weightChanged(s) {
            const v = Number(this.weightDrafts[s.id]);
            return this.weightDrafts[s.id] !== "" &&
                   this.weightDrafts[s.id] !== undefined &&
                   !Number.isNaN(v) && v !== Number(s.weight ?? 1);
        },
        async saveWeight(s) {
            this.savingId = s.id;
            this.error = "";
            try {
                const res = await setSubjectWeight(s.id, Number(this.weightDrafts[s.id]));
                const data = await res.json();
                if (!res.ok) {
                    this.error = data.error || "保存失败";
                } else {
                    this.$emit("changed");   // App 重拉科目清单（草稿与新值同步）
                }
            } catch {
                this.error = "网络错误，请重试";
            } finally {
                this.savingId = null;
            }
        },
        async createSubject() {
            if (!this.newName) return;
            this.creating = true;
            this.error = "";
            try {
                const res = await createSubject(this.newName);
                const data = await res.json();
                if (!res.ok) {
                    this.error = data.error || "创建失败";
                } else {
                    this.newName = "";
                    this.$emit("changed");
                }
            } catch {
                this.error = "网络错误，请重试";
            } finally {
                this.creating = false;
            }
        },
        async removeSubject(s) {
            // 两段式确认（同 ClassManager）：第一次点变"确认删除？"，再点才真删。
            if (this.confirmId !== s.id) {
                this.confirmId = s.id;
                return;
            }
            this.confirmId = null;
            this.error = "";
            try {
                const res = await deleteSubject(s.id);
                const data = await res.json();
                if (!res.ok) {
                    this.error = data.error || "删除失败";
                } else {
                    this.$emit("changed");
                }
            } catch {
                this.error = "网络错误，请重试";
            }
        },
    },
};
</script>

<style scoped>
.subject-manager { background: rgba(255,255,255,0.82); border-radius: var(--radius); padding: 12px 16px; margin-bottom: 16px; box-shadow: var(--shadow); }
.subject-manager h2 { margin: 0 0 8px; font-size: 16px; }
.row { display: flex; gap: 8px; margin-bottom: 8px; }
.row input { flex: 1; border-radius: 8px; padding: 6px 10px; border: 1px solid #d0d7de; outline: none; }
.row input:focus { border-color: var(--primary); box-shadow: var(--ring); }
.row button { padding: 6px 14px; background: var(--grad); color: #fff; }
.err { color: #dc2626; }
.hint { color: var(--muted); }
.subject-manager table { border-collapse: collapse; width: 100%; }
.subject-manager th, .subject-manager td { border: 1px solid #e2e8f0; padding: 4px 10px; font-size: 14px; text-align: left; }
.subject-manager th { background: rgba(99, 102, 241, 0.12); }
.subject-manager tbody tr:nth-child(even) { background: rgba(99, 102, 241, 0.045); }
.del { color: #dc2626; }
.del:disabled { color: #bbb; cursor: not-allowed; }
.weight-input { width: 64px; padding: 4px 8px; border: 1px solid #d0d7de; border-radius: 6px; }
.save-weight { padding: 4px 10px; margin-left: 6px; }
.save-weight:disabled { opacity: 0.45; cursor: not-allowed; }
</style>
