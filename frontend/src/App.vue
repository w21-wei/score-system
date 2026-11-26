<!-- 父组件：取数据、搜索筛选、响应子组件的事件（删除/还原/彻底删除） -->
<template>
    <div class="app">
        <h1>学生成绩统计（Vite 工程版）</h1>

        <input
            v-model="keyword"
            class="search"
            placeholder="输入姓名关键字，实时筛选..."
        >

        <p v-if="message" class="msg">{{ message }}</p>

        <p v-if="students.length === 0">正在从接口加载数据...</p>

        <!-- @remove：监听子组件广播的"删除"事件，交给 handleRemove 处理 -->
        <StudentList v-else :students="filtered" @remove="handleRemove" />

        <!-- 回收站开关 -->
        <button @click="showTrash = !showTrash">♻️ 回收站（{{ trash.length }}）</button>

        <!-- v-if 条件渲染 + 两个事件监听 -->
        <TrashPanel
            v-if="showTrash"
            :trash="trash"
            @restore="handleRestore"
            @purge="handlePurge"
        />
    </div>
</template>

<script>
import StudentList from './components/StudentList.vue'
import TrashPanel from './components/TrashPanel.vue'

export default {
    components: { StudentList, TrashPanel },

    data() {
        return {
            students: [],
            trash: [],        // 回收站列表
            showTrash: false, // 回收站面板开关
            keyword: "",
            message: "",      // 操作反馈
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
        // 拉取全部数据：在读 + 回收站
        async refresh() {
            const res = await fetch("/api/students");
            this.students = await res.json();
            const res2 = await fetch("/api/trash");
            this.trash = await res2.json();
        },

        // 子组件喊"remove"时被调用：确认后调软删除接口
        async handleRemove(name) {
            if (!confirm(`确定将 ${name} 移入回收站吗？`)) return;
            const res = await fetch(`/api/students/${encodeURIComponent(name)}`, {
                method: "DELETE",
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

        // 彻底删除：不可逆，二次确认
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
