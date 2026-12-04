<!-- 根组件：编排中心。搜索/分页都由服务端完成，前端只发送参数、消费信封。 -->
<template>
    <div class="app">
        <h1>学生成绩统计（Vite 工程版）</h1>

        <AddForm @refresh="refresh" />

        <!-- v-model 输入关键字；watch 里做了 300ms 防抖后再搜索 -->
        <input
            v-model="keyword"
            class="search"
            placeholder="输入姓名关键字，实时筛选..."
        >

        <p v-if="message" class="msg">{{ message }}</p>
        <p v-if="loading">正在从接口加载数据...</p>

        <ChartPanel v-if="!loading" />

        <!-- 导入成功后调 refresh()：列表和统计立即反映新数据 -->
        <ImportPanel v-if="!loading" @changed="refresh" />

        <StudentList
            v-if="!loading"
            :students="students"
            @remove="handleRemove"
            @update="handleUpdate"
            @history="showHistory"
        />

        <!-- 分页控件：边界时按钮自动禁用（:disabled） -->
        <div class="pager" v-if="totalPages > 0">
            <button :disabled="page <= 1" @click="goPage(page - 1)">← 上一页</button>
            <span>第 {{ page }} / {{ totalPages }} 页 · 共 {{ total }} 人</span>
            <button :disabled="page >= totalPages" @click="goPage(page + 1)">下一页 →</button>
        </div>

        <!-- 导出用 <a> 链接而非 fetch：浏览器对链接会自动带上缓存的基本认证凭据，
             并按 Content-Disposition 直接弹出下载 -->
        <a class="export-btn" href="/api/export">📥 导出 Excel</a>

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
import ChartPanel from './components/ChartPanel.vue'
import ImportPanel from './components/ImportPanel.vue'

export default {
    components: { AddForm, StudentList, TrashPanel, HistoryPanel, ChartPanel, ImportPanel },

    data() {
        return {
            students: [],     // 当前页的学生（来自信封）
            trash: [],
            showTrash: false,
            keyword: "",      // 搜索关键字（watch + 防抖后触发搜索）
            message: "",
            historyFor: null,
            historyList: [],
            page: 1,          // 当前页码
            perPage: 5,       // 每页条数
            total: 0,         // 总人数（信封提供）
            totalPages: 1,    // 总页数（信封提供）
            loading: true,
            searchTimer: null, // 防抖计时器
        };
    },

    // watch：keyword 每次变化 → 清掉上一个计时器 → 300ms 后才真正搜索。
    // 防抖（debounce）：用户连续打字时只在停顿后才发请求，避免每敲一个字就查一次库。
    watch: {
        keyword() {
            clearTimeout(this.searchTimer);
            this.searchTimer = setTimeout(() => {
                this.page = 1;  // 新搜索从第 1 页开始
                this.refresh();
            }, 300);
        },
    },

    async mounted() {
        await this.refresh();
    },

    methods: {
        // 拉取指定页：带 page/per_page/q 参数，消费信封
        async refresh() {
            const params = new URLSearchParams({
                page: this.page,
                per_page: this.perPage,
            });
            if (this.keyword.trim()) params.set("q", this.keyword.trim());

            const res = await fetch("/api/students?" + params.toString());
            const data = await res.json();
            this.students = data.students;
            this.total = data.total;
            this.totalPages = Math.max(1, data.total_pages);
            this.loading = false;

            // 边界处理：删除最后一页的最后一行后，当前页可能超出总页数 → 回到有效页
            if (this.page > this.totalPages) {
                this.page = this.totalPages;
                return this.refresh();  // 用正确页码重新拉一次
            }

            const res2 = await fetch("/api/trash");
            this.trash = await res2.json();
        },

        goPage(p) {
            this.page = p;
            this.refresh();
        },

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

.pager {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: center;
    margin: 16px 0;
    font-size: 14px;
}

.pager button {
    padding: 6px 14px;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    background: #ffffff;
    cursor: pointer;
}

.pager button:disabled {
    opacity: 0.4;
    cursor: not-allowed;
}

.export-btn {
    display: inline-block;
    margin: 8px 0 16px;
    padding: 8px 16px;
    border-radius: 6px;
    background: #27ae60;
    color: #ffffff;
    text-decoration: none;
    font-size: 14px;
}
</style>
