<!-- 第一个 .vue 单文件组件：三段式结构
     <template> 骨架 | <script> 逻辑 | <style> 皮肤 -->
<template>
    <div class="app">
        <h1>学生成绩统计（Vite 工程版 · 热更新已生效 🚀）</h1>
        <p>这一行文字是通过 Vite HMR 热更新送到你浏览器里的 —— 你没有按刷新。</p>
        <p v-if="students.length === 0">正在从接口加载数据...</p>
        <ul v-else>
            <!-- v-for 循环渲染，和 CDN 版语法完全一样 -->
            <li v-for="s in students" :key="s.name">
                {{ s.name }} — {{ s.avg === null ? '暂无' : s.avg.toFixed(1) }} 分
                <span class="badge" :class="s.status">{{ s.statusText }}</span>
            </li>
        </ul>
    </div>
</template>

<script>
export default {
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

.badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 10px;
    font-size: 13px;
}

.badge.pass { background: #d4efdf; color: #388451; }
.badge.fail { background: #fadbd8; color: #c0392b; }
.badge.none { background: #eaeded; color: #7f8c8d; }
</style>
