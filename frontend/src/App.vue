<!-- 根组件：只负责取数据、搜索筛选、响应所有子组件的事件、调接口 -->
<template>
    <div class="app">
        <h1>学生成绩统计（Vite 工程版）</h1>

        <!-- 组件化后的页面结构：每个功能一个组件，App 只做编排 -->
        <AddForm @refresh="refresh" />

        <input
            v-model="keyword"
            class="search"
            placeholder="输入姓名关键字，实时筛选..."
        >

        <p v-if="message" class="msg">{{ message }}</p>

        <p v-if="students.length === 0 && trash.length === 0">正在从接口加载数据...</p>

        <StudentList
            v-else
            :students="filtered"
            @remove="handleRemove"
            @update="handleUpdate"
            @history="showHistory"
        />

        <button @click="showTrash = !showTrash">♻️ 回收站（{{ trash.length }}）</button>

        <TrashPanel
            v-if="showTrash"
            :trash="trash"
            @restore="handleRestore"
            @purge="handlePurge"
        />

        <HistoryPanel
            v-if="historyFor"
            :name="historyFor"
            :records="historyList"
            @close="historyFor = null"
        />
    </div>
</template>

<script>
import AddForm from './components/AddForm.vue'
import StudentList from './components/StudentList.vue'
import TrashPanel from './components/TrashPanel.vue'
import HistoryPanel from './components/HistoryPanel.vue'

export default {
    components: { AddForm, StudentList, TrashPanel, HistoryPanel },

    data() {
        return {
            students: [],
            trash: [],
            showTrash: false,
            keyword: "",
            message: "",      // 全局操作反馈（删除/还原/更新等）
            historyFor: null, // 正在查看谁的变更历史（null = 面板关闭）
            historyList: [],  // 历史记录数据
        };
    },

    computed: {
        filtered() {
            const kw = this.keyword.trim();
            if (!kw) return this.students;
            return this.students.filter(s => s.name.includes(kw));
        },
    },

    async mounted() {
        await this.refresh();
    },

    methods: {
        async refresh() {
            const res = await fetch("/api/students");
            this.students = await res.json();
            const res2 = await fetch("/api/trash");
            this.trash = await res2.json();
        },

        // 拉取指定学生的变更历史并打开面板
        async showHistory(name) {
            const res = await fetch(`/api/history/${encodeURIComponent(name)}`);
            this.historyList = await res.json();
            this.historyFor = name;
        },

        async handleRemove(name) {
            if (!confirm(`确定将 ${name} 移入回收站吗？`)) return;
            const res = await fetch(`/api/students/${encodeURIComponent(name)}`, {
                method: "DELETE",
            });
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },

        // 子组件行内编辑保存后广播 update，这里调 PUT 接口
        async handleUpdate({ name, score }) {
            const res = await fetch(`/api/scores/${encodeURIComponent(name)}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ score: score }),
            });
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },

        async handleRestore(name) {
            const res = await fetch(
                `/api/students/${encodeURIComponent(name)}/restore`,
                { method: "POST" }
            );
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },

        async handlePurge(name) {
            if (!confirm(`彻底删除 ${name}？此操作不可恢复！`)) return;
            const res = await fetch(`/api/trash/${encodeURIComponent(name)}`, {
                method: "DELETE",
            });
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },
    },
};
</script>

<style>
.app {
    font-family: "Microsoft YaHei", sans-serif;
    max-width: 600px;
    margin: 40px auto;
}

.search {
    width: 100%;
    padding: 10px 14px;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    outline: none;
    margin-bottom: 16px;
    box-sizing: border-box;
}

.search:focus {
    border-color: #3498db;
}

.msg {
    font-size: 13px;
    color: #e67e22;
}
</style>
