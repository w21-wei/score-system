// ===== 学生成绩管理系统：app.js（Vue 版）=====
// 对比旧版：querySelector / createElement / innerHTML / appendChild
//          / for 循环渲染 / render() 手动重画 —— 全部删除了。
// 现在只剩两件事：数据是什么、事件来了改数据。页面交给 Vue。

const { createApp } = Vue;

createApp({
    // data：这个应用的"数据仓库"。Vue 会接管这些数据，
    // 它们一变化，用到它们的页面位置自动更新（响应式）。
    data() {
        return {
            students: [],   // 先空着：页面打开时接口数据还没回来
            classStats: { total: null, maxAvg: null, avg: null },
            keyword: "",    // 搜索关键字，v-model 双向绑定到输入框
        };
    },

    // computed：由现有数据"算出来"的新数据。
    // filtered 依赖 students 和 keyword —— 任一变化，它自动重算，
    // 而 v-for 用它做循环，所以表格实时跟着筛选条件变。
    computed: {
        filtered() {
            const kw = this.keyword.trim();
            if (!kw) return this.students;  // 空关键字 → 显示全部
            return this.students.filter(s => s.name.includes(kw));  // 包含即命中
        },
    },

    // methods：模板里 @click / {{ }} 能调用的函数
    methods: {
        sortByAvg() {
            this.students.sort((a, b) => {
                if (a.avg === null) return 1;   // 没成绩的排最后
                if (b.avg === null) return -1;
                return b.avg - a.avg;
            });
            // 注意这里：没有 render！没有 innerHTML！
            // 数组一变，表格自动重排 —— 这就是响应式。
        },

        // 格式化：null 显示 --，数字保留一位小数
        fmt(v) {
            return v === null ? "--" : v.toFixed(1);
        },
    },
    // mounted：Vue 把页面挂载完成后自动执行一次 —— 发起 HTTP 请求取数据
    // async/await：用"等待"的写法处理异步请求，比回调嵌套可读性好得多
    async mounted() {
        const res = await fetch("/api/students");   // 等 HTTP 响应到达
        this.students = await res.json();           // 把 JSON 文本解析成数组
        // students 一变，v-for 自动重画表格（响应式，无需任何手动渲染）

        const res2 = await fetch("/api/stats");
        this.classStats = await res2.json();        // 卡片数字自动更新
    },
}).mount("#app"); // 挂载：让 Vue 接管 id="app" 那个 div
