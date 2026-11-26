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
            students: [],   // 在读学生（is_deleted = 0）
            classStats: { total: null, maxAvg: null, avg: null },
            keyword: "",    // 搜索关键字，v-model 双向绑定到输入框
            newName: "",    // 表单：新学生姓名
            newScore: "",   // 表单：新成绩
            message: "",    // 操作反馈文字
            trash: [],      // 回收站：被打删除标记的学生
            showTrash: false, // 回收站面板开/关
            editingName: null, // 行内编辑：正在改谁（null = 没人在编辑）
            editScore: "",     // 行内编辑：输入框里的新成绩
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
        // 从接口重新拉取全部数据（在读 + 回收站 + 统计）
        async refresh() {
            const res = await fetch("/api/students");
            this.students = await res.json();
            const res2 = await fetch("/api/stats");
            this.classStats = await res2.json();
            const res3 = await fetch("/api/trash");
            this.trash = await res3.json();
        },

        // 提交表单：先加学生（已存在不中断），再录成绩，最后刷新
        async submitForm() {
            const name = this.newName.trim();
            const score = parseFloat(this.newScore);
            if (!name || isNaN(score) || score < 0 || score > 100) {
                this.message = "请填写姓名和 0~100 的数字成绩";
                return;
            }
            // fetch 的 POST 三件套：method + headers + body(JSON 字符串)
            await fetch("/api/students", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ name: name }),
            });
            const res = await fetch("/api/scores", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ name: name, score: score }),
            });
            const result = await res.json();  // 接口返回 {message} 或 {error}
            this.message = result.message || result.error;
            if (res.ok) {                     // 2xx 状态码
                this.newName = "";
                this.newScore = "";
                await this.refresh();         // 数据变了 → 重新拉取 → 页面自动更新
            }
        },

        // 删除前先弹窗确认 —— 删除不可逆，永远问一句
        confirmDelete(name) {
            if (confirm(`确定删除 ${name} 吗？其全部成绩将一并删除！`)) {
                this.deleteStudent(name);
            }
        },

        async deleteStudent(name) {
            // encodeURIComponent：把中文/引号转成 URL 安全编码
            const res = await fetch(`/api/students/${encodeURIComponent(name)}`, {
                method: "DELETE",
            });
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) {
                await this.refresh();  // 数据变了 → 重新拉取 → 页面自动更新
            }
        },

        // 从回收站还原
        async restoreStudent(name) {
            const res = await fetch(
                `/api/students/${encodeURIComponent(name)}/restore`,
                { method: "POST" }
            );
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },

        // 彻底删除：真删，不可还原，必须二次确认
        async purgeStudent(name) {
            if (!confirm(`彻底删除 ${name}？此操作不可恢复！`)) return;
            const res = await fetch(`/api/trash/${encodeURIComponent(name)}`, {
                method: "DELETE",
            });
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) await this.refresh();
        },

        // 行内编辑：进入编辑态（输入框预填当前平均分）
        startEdit(s) {
            this.editingName = s.name;
            this.editScore = s.avg === null ? "" : s.avg;
        },

        cancelEdit() {
            this.editingName = null;
            this.editScore = "";
        },

        // 保存修改：PUT 接口整体更新成绩，成功后退出编辑态并刷新
        async saveEdit() {
            const score = parseFloat(this.editScore);
            if (isNaN(score) || score < 0 || score > 100) {
                this.message = "请输入 0~100 的数字成绩";
                return;
            }
            const res = await fetch(
                `/api/scores/${encodeURIComponent(this.editingName)}`,
                {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ score: score }),
                }
            );
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) {
                this.cancelEdit();
                await this.refresh();
            }
        },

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
    async mounted() {
        await this.refresh();  // 复用 refresh，提交表单后也是调它
    },
}).mount("#app"); // 挂载：让 Vue 接管 id="app" 那个 div
