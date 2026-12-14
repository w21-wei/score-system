<!-- 添加表单组件：收集输入、调接口，成功后广播 refresh 让父组件刷新数据 -->
<template>
    <div class="form">
        <input v-model="newName" placeholder="姓名">
        <select v-model="newSubject" class="subject-select">
            <option value="">综合</option>
            <option v-for="s in nonDefaultSubjects" :key="s.id" :value="s.id">{{ s.name }}</option>
        </select>
        <select v-model="newClass" class="class-select">
            <option value="">未分班</option>
            <option v-for="c in classes" :key="c.id" :value="c.id">{{ c.name }}</option>
        </select>
        <input v-model="newScore" placeholder="成绩 0~100">
        <button @click="submitForm">添加学生并录成绩</button>
        <span class="msg">{{ message }}</span>
    </div>
</template>

<script>
export default {
    props: {
        classes: { type: Array, default: () => [] },  // App 统一持有的班级清单
        subjects: { type: Array, default: () => [] }, // App 统一持有的科目清单
    },
    computed: {
        // "综合"是后端默认科目（不传 subject_id 就是它），下拉框里不重复展示
        nonDefaultSubjects() {
            return this.subjects.filter(s => s.name !== "综合");
        },
    },
    data() {
        return {
            newName: "",
            newSubject: "",  // "" = 综合；选中后值为科目 id（数字）
            newClass: "",  // "" = 未分班；选中班级后值为班级 id（数字）
            newScore: "",
            message: "",  // 表单自己的反馈文字（局部状态，不干扰全局）
        };
    },
    emits: ['refresh'],
    methods: {
        async submitForm() {
            const name = this.newName.trim();
            const score = parseFloat(this.newScore);
            if (!name || isNaN(score) || score < 0 || score > 100) {
                this.message = "请填写姓名和 0~100 的数字成绩";
                return;
            }
            // 班级可选：没选就不发 class_id 字段（后端视为未分班）
            const payload = { name };
            if (this.newClass !== "") payload.class_id = this.newClass;
            // fetch POST 三件套：method + headers + body
            await fetch("/api/students", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            // 录成绩：科目可选，没选就不发 subject_id（后端视为综合）
            const scorePayload = { name: name, score: score };
            if (this.newSubject !== "") scorePayload.subject_id = this.newSubject;
            const res = await fetch("/api/scores", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(scorePayload),
            });
            const result = await res.json();
            this.message = result.message || result.error;
            if (res.ok) {
                this.newName = "";
                this.newScore = "";
                this.$emit('refresh');  // 通知父组件重新拉数据
            }
        },
    },
};
</script>

<style scoped>
.form {
    display: flex;
    gap: 10px;
    align-items: center;
    margin-bottom: 16px;
    flex-wrap: wrap;
}

.form input {
    padding: 8px 12px;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    outline: none;
}

.form input:focus {
    border-color: #3498db;
}

.form button {
    padding: 8px 16px;
    border: none;
    border-radius: 6px;
    background: #3498db;
    color: #ffffff;
    cursor: pointer;
}

.msg {
    font-size: 13px;
    color: #e67e22;
}
</style>
