<!-- 子组件：表格展示 + 行内编辑 UI。
     编辑框的开关状态是本组件自己的"局部状态"；
     保存时通过 $emit('update', 数据) 把新成绩交给父组件调接口。 -->
<template>
    <table>
        <thead>
            <tr>
                <th>姓名</th>
                <th>班级</th>
                <!-- 按科目筛选时列头带科目名：让"平均分是哪科的一眼可辨" -->
                <th>{{ currentSubject ? `${currentSubject}·门数` : '门数' }}</th>
                <th>{{ currentSubject ? `${currentSubject}·平均分` : '平均分' }}</th>
                <th>状态</th>
                <th>操作</th>
            </tr>
        </thead>
        <tbody>
            <tr v-for="s in students" :key="s.name">
                <td>
                    <!-- 姓名可点击：打开学生详情档案（App 编排弹窗） -->
                    <a href="javascript:void(0)" class="name-link" @click="$emit('profile', s.name)">{{ s.name }}</a>
                </td>
                <td>{{ s.className || '未分班' }}</td>
                <td>{{ s.count }}</td>
                <!-- 平均分格双态：正在编辑的行显示输入框 + 科目下拉 -->
                <td>
                    <template v-if="editingName === s.name">
                        <input
                            v-model="editScore"
                            class="edit-input"
                            @keyup.enter="saveEdit"
                        >
                        <select v-model="editSubjectId" class="edit-subject-select">
                            <option value="">综合</option>
                            <option v-for="sub in subjects" :key="sub.id" :value="sub.id">{{ sub.name }}</option>
                        </select>
                    </template>
                    <span v-else>{{ s.avg === null ? '暂无' : s.avg.toFixed(1) }}</span>
                </td>
                <td>
                    <!-- 转班模式：班级格变成下拉框 -->
                    <select v-if="transferringName === s.name" v-model="transferClassId" class="transfer-select">
                        <option :value="0">未分班</option>
                        <option v-for="c in classes" :key="c.id" :value="c.id">{{ c.name }}</option>
                    </select>
                    <span v-else>{{ s.className || '未分班' }}</span>
                </td>
                <td><span class="badge" :class="s.status">{{ s.statusText }}</span></td>
                <td>
                    <template v-if="transferringName === s.name">
                        <button @click="confirmTransfer">确认</button>
                        <button class="del-btn" @click="cancelTransfer">取消</button>
                    </template>
                    <template v-else-if="editingName === s.name">
                        <button @click="saveEdit">保存</button>
                        <button class="del-btn" @click="cancelEdit">取消</button>
                    </template>
                    <template v-else>
                        <button class="edit-btn" @click="startEdit(s)">改</button>
                        <button class="edit-btn" @click="startTransfer(s)">转班</button>
                        <button class="del-btn" @click="$emit('remove', s.name)">删除</button>
                        <button class="del-btn" @click="$emit('history', s.name)">历史</button>
                    </template>
                </td>
            </tr>
        </tbody>
    </table>
</template>

<script>
export default {
    props: {
        students: { type: Array, required: true },
        classes: { type: Array, default: () => [] },  // 转班下拉框的选项（App 统一持有）
        subjects: { type: Array, default: () => [] }, // 改分科目下拉的选项（综合永远在，不在列表里）
        currentSubject: { type: String, default: '' }, // 当前科目筛选的名字（''=全部科目聚合）
    },
    emits: ['remove', 'update', 'history', 'transfer', 'profile'],
    data() {
        return {
            editingName: null, // 正在编辑谁（局部 UI 状态）
            editScore: "",     // 编辑框里的新成绩
            editSubjectId: "", // 编辑时选的科目（""=综合，数字=科目 id）
            transferringName: null, // 正在给谁转班
            transferClassId: 0,     // 转班目标（数字：0=未分班，N=班级 id）
        };
    },
    methods: {
        startTransfer(s) {
            this.transferringName = s.name;
            this.transferClassId = s.classId || 0;  // 预选当前所在班
        },
        cancelTransfer() {
            this.transferringName = null;
            this.transferClassId = 0;
        },
        confirmTransfer() {
            if (this.transferClassId === (this.students.find(s => s.name === this.transferringName)?.classId || 0)) {
                alert("已在该班，无需转班");
                return;
            }
            // 广播"转班"事件 → 父组件调 PUT 接口
            this.$emit('transfer', { name: this.transferringName, class_id: Number(this.transferClassId) });
            this.cancelTransfer();
        },
        startEdit(s) {
            this.editingName = s.name;
            this.editScore = s.avg === null ? "" : s.avg; // 预填当前分数
            this.editSubjectId = "";  // 每次进编辑态都重置回"综合"
        },
        cancelEdit() {
            this.editingName = null;
            this.editScore = "";
            this.editSubjectId = "";
        },
        saveEdit() {
            const score = parseFloat(this.editScore);
            if (isNaN(score) || score < 0 || score > 100) {
                alert("请输入 0~100 的数字成绩");
                return;
            }
            // 校验通过 → 广播"更新"事件并携带数据 → 父组件调 PUT 接口
            // 选了具体科目时带 subject_id（后端只覆盖该科），""（综合）时不带
            const payload = { name: this.editingName, score: score };
            if (this.editSubjectId !== "") {
                payload.subject_id = Number(this.editSubjectId);
            }
            this.$emit('update', payload);
            this.cancelEdit();
        },
    },
};
</script>

<style scoped>
table {
    border-collapse: collapse;
    background: #ffffff;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
    border-radius: 8px;
    overflow: hidden;
    width: 100%;
    margin-bottom: 16px;
}

th {
    background: #3498db;
    color: #ffffff;
    padding: 12px 24px;
}

td {
    padding: 12px 24px;
    text-align: center;
    border-top: 1px solid #ecf0f1;
}

.name-link {
    color: #2c3e50;
    font-weight: bold;
    text-decoration: none;
    border-bottom: 1px dashed #7f8c8d;
}

.name-link:hover { color: #3498db; border-bottom-color: #3498db; }

tbody tr:hover {
    background: #eaf4fd;
}

.del-btn {
    background: none;
    border: none;
    color: #c0392b;
    cursor: pointer;
    font-size: 13px;
}

.del-btn:hover { text-decoration: underline; }

.edit-btn {
    background: none;
    border: none;
    color: #3498db;
    cursor: pointer;
    font-size: 13px;
    margin-right: 8px;
}

.edit-btn:hover { text-decoration: underline; }

.edit-input {
    width: 64px;
    padding: 4px 6px;
    border: 1px solid #3498db;
    border-radius: 4px;
    outline: none;
}

.edit-subject-select {
    margin-left: 6px;
    padding: 4px 6px;
    border: 1px solid #3498db;
    border-radius: 4px;
}

.badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 10px;
    font-size: 13px;
}

.badge.pass { background: #d4efdf; color: #1e8449; }
.badge.fail { background: #fadbd8; color: #c0392b; }
.badge.none { background: #eaeded; color: #7f8c8d; }
</style>
