<!-- 父组件：负责"取数据 + 分发给子组件"。列表怎么画，是 StudentList 的事。 -->
<template>
    <div class="app">
        <h1>学生成绩统计（Vite 工程版 · 热更新已生效 ✨）</h1>
        <p>这一行文字是通过 Vite HMR 热更新送到你浏览器里的 —— 你没有按刷新。</p>

        <!-- :students 是 v-bind:students 的简写：把父组件的数据传给子组件的 props -->
        <p v-if="students.length === 0">正在从接口加载数据...</p>
        <StudentList v-else :students="students" />
    </div>
</template>

<script>
// 组件要先 import 进来才能在模板里使用
import StudentList from './components/StudentList.vue'

export default {
    // components：注册本模板里要用到的子组件
    components: { StudentList },

    data() {
        return {
            students: [],
        };
    },
    // 代理已把 /api 转发到 Flask:5000，浏览器视角是同源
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
</style>
