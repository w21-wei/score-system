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
                        <!-- 空班才可删：人数为 0 时按钮可用（后端同样兜底校验） -->
                        <button class="del" :disabled="c.count > 0" @click="removeClass(c)">删除</button>
                    </td>
                </tr>
            </tbody>
        </table>
        <p v-else class="hint">还没有班级，先建一个吧。</p>
    </div>
</template>

<script>
export default {
    name: "ClassManager",
    props: {
        classes: { type: Array, required: true },  // App 统一拉取后传入
    },
    emits: ["changed"],
    data() {
        return { newName: "", creating: false, error: "" };
    },
    methods: {
        async createClass() {
            if (!this.newName) return;
            this.creating = true;
            this.error = "";
            try {
                const res = await fetch("/api/classes", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ name: this.newName }),
                });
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
            // 用浏览器原声 confirm 二次确认，防误删
            if (!window.confirm(`确定删除班级「${c.name}」？`)) return;
            this.error = "";
            try {
                const res = await fetch(`/api/classes/${c.id}`, { method: "DELETE" });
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
.class-manager { background: #fff; border-radius: 8px; padding: 12px 16px; margin-bottom: 16px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }
.class-manager h2 { margin: 0 0 8px; font-size: 16px; }
.row { display: flex; gap: 8px; margin-bottom: 8px; }
.row input { flex: 1; }
.err { color: #c0392b; }
.hint { color: #888; }
.class-manager table { border-collapse: collapse; width: 100%; }
.class-manager th, .class-manager td { border: 1px solid #ddd; padding: 4px 10px; font-size: 14px; text-align: left; }
.del { color: #c0392b; }
.del:disabled { color: #bbb; cursor: not-allowed; }
</style>
