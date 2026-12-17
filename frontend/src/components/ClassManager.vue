<!-- 班级管理面板：建班、看人数、删空班。
     数据由 App 统一持有（筛选下拉框和表单也要用同一份），本组件只展示 + 操作，
     操作成功后 emit("changed") 让 App 重拉班级列表和学生列表。 -->
<template>
    <div class="class-manager">
        <h2>🏫 班级管理</h2>

        <div class="row">
            <input v-model.trim="newName" placeholder="新班级名称，如：三班" @keyup.enter="createClass" />
            <button :disabled="!newName || creating" @click="createClass">
                {{ creating ? "创建中..." : "建班" }}
            </button>
        </div>
        <p v-if="error" class="err">{{ error }}</p>

        <table v-if="classes.length">
            <thead>
                <tr><th>班级</th><th>在读人数</th><th></th></tr>
            </thead>
            <tbody>
                <tr v-for="c in classes" :key="c.id">
                    <td>{{ c.name }}</td>
                    <td>{{ c.count }} 人</td>
                    <td>
                        <!-- 非空班禁用并给出原因（title 悬停可见）；两段式确认防误删 -->
                        <button
                            class="del"
                            :disabled="c.count > 0"
                            :title="c.count > 0 ? '班内还有学生，先转班再删' : ''"
                            @click="removeClass(c)"
                        >
                            {{ confirmId === c.id ? '确认删除？' : '删除' }}
                        </button>
                    </td>
                </tr>
            </tbody>
        </table>
        <p v-else class="hint">还没有班级，先建一个吧。</p>
    </div>
</template>

<script>
import { createClass, deleteClass } from "../api";

export default {
    name: "ClassManager",
    props: {
        classes: { type: Array, required: true },  // App 统一拉取后传入
    },
    emits: ["changed"],
    data() {
        return { newName: "", creating: false, error: "", confirmId: null };
    },
    methods: {
        async createClass() {
            if (!this.newName) return;
            this.creating = true;
            this.error = "";
            try {
                const res = await createClass(this.newName);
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
        async removeClass(c) {
            // 两段式确认：第一次点只把按钮变成"确认删除？"，再点才真删。
            // 不用 window.confirm——浏览器可能静默拦截它（用户勾过"不再显示"），点了就像没点。
            // 确认态不自动复位（之前 3 秒超时太短，用户根本来不及点第二下）：
            // 想反悔就再点一次别的班的删除，或刷新页面。
            if (this.confirmId !== c.id) {
                this.confirmId = c.id;
                return;
            }
            this.confirmId = null;
            this.error = "";
            try {
                const res = await deleteClass(c.id);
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
.class-manager { background: rgba(255,255,255,0.82); border-radius: var(--radius); padding: 12px 16px; margin-bottom: 16px; box-shadow: var(--shadow); }
.class-manager h2 { margin: 0 0 8px; font-size: 16px; }
.row { display: flex; gap: 8px; margin-bottom: 8px; }
.row input { flex: 1; border-radius: 8px; padding: 6px 10px; border: 1px solid #d0d7de; outline: none; }
.row input:focus { border-color: var(--primary); box-shadow: var(--ring); }
.row button { padding: 6px 14px; background: var(--grad); color: #fff; }
.err { color: #dc2626; }
.hint { color: var(--muted); }
.class-manager table { border-collapse: collapse; width: 100%; }
.class-manager th, .class-manager td { border: 1px solid #e2e8f0; padding: 4px 10px; font-size: 14px; text-align: left; }
.class-manager th { background: rgba(99, 102, 241, 0.12); }
.class-manager tbody tr:nth-child(even) { background: rgba(99, 102, 241, 0.045); }
.del { color: #dc2626; }
.del:disabled { color: #bbb; cursor: not-allowed; }
</style>
