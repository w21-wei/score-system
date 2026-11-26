<!-- 父组件：负责取数据、搜索筛选，把筛选结果分发给子组件展示 -->
<template>
    <div class="app">
        <h1>学生成绩统计（Vite 工程版）</h1>

        <!-- 搜索框：v-model 双向绑定 keyword -->
        <input
            v-model="keyword"
            class="search"
            placeholder="输入姓名关键字，实时筛选..."
        >

        <p v-if="students.length === 0">正在从接口加载数据...</p>

        <!-- 注意传的是 filtered（筛选结果），不是原始 students -->
        <StudentList v-else :students="filtered" />
    </div>
</template>

<script>
import StudentList from './components/StudentList.vue'

export default {
    components: { StudentList },

    data() {
        return {
            students: [],
            keyword: "",   // 搜索关键字
        };
    },

    // computed 留在父组件：筛选是"数据逻辑"，子组件只管展示
    computed: {
        filtered() {
            const kw = this.keyword.trim();
            if (!kw) return this.students;
            return this.students.filter(s => s.name.includes(kw));
        },
    },

    async mounted() {
        const res = await fetch("/api/students");
        this.students = await res.json();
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
</style>
