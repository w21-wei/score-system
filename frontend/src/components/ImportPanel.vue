<!-- Excel 批量导入面板：选文件 → 上传 → 展示导入报告（成功/更新/失败清单）。
     本文件用 Options API（与本项目其他组件一致）；契约见 REQUIREMENTS.md。
     注意：fetch 发 FormData 时绝不手动设置 Content-Type，
     浏览器会自动生成带 boundary（文件边界标记）的请求头。 -->
<template>
    <div class="import-panel">
        <h2>📥 批量导入成绩</h2>
        <p class="hint">选择 .xlsx 文件（表头：姓名、分数，可选"班级"列——不存在的班会自动创建；可选"科目"列——不填默认综合科，科目不存在会自动创建），已有学生按"姓名+科目"覆盖更新。</p>
        <p class="hint">提示：导出的 Excel 里有"成绩明细"表（姓名/科目/分数），改完分数可以直接导回来。</p>

        <input type="file" accept=".xlsx" @change="onFileChange" />
        <button :disabled="!file || importing" @click="doImport">
            {{ importing ? "导入中..." : "开始导入" }}
        </button>

        <p v-if="error" class="err">{{ error }}</p>

        <!-- 导入报告：只有拿到结果才显示 -->
        <div v-if="result" class="report">
            <p>
                共 {{ result.total }} 行 ·
                <span class="ok">新增 {{ result.inserted }}</span> ·
                <span class="ok">更新 {{ result.updated }}</span> ·
                <span class="ok">新建班级 {{ result.classesCreated || 0 }}</span> ·
                <span class="ok">新建科目 {{ result.subjectsCreated || 0 }}</span> ·
                <span :class="result.failed.length ? 'bad' : 'ok'">
                    失败 {{ result.failed.length }}
                </span>
            </p>
            <table v-if="result.failed.length">
                <thead>
                    <tr><th>行号</th><th>姓名</th><th>原因</th></tr>
                </thead>
                <tbody>
                    <tr v-for="(f, i) in result.failed" :key="i">
                        <td>{{ f.row }}</td>
                        <td>{{ f.name || "（空）" }}</td>
                        <td>{{ f.reason }}</td>
                    </tr>
                </tbody>
            </table>
        </div>
    </div>
</template>

<script>
import { importExcel } from "../api";

export default {
    name: "ImportPanel",
    emits: ["changed"],   // 导入成功后通知父组件刷新列表和统计
    data() {
        return {
            file: null,       // 用户选中的文件对象
            importing: false, // 上传中：按钮禁用防重复点击
            result: null,     // 后端返回的导入报告
            error: "",        // 文件级错误（非 xlsx、超限等）
        };
    },
    methods: {
        onFileChange(e) {
            this.file = e.target.files[0] || null;
            this.result = null;  // 换了文件，旧报告作废
            this.error = "";
        },
        async doImport() {
            if (!this.file) return;
            this.importing = true;
            this.error = "";
            try {
                const fd = new FormData();
                fd.append("file", this.file);  // 字段名必须与后端 request.files["file"] 一致
                const res = await importExcel(fd);
                const data = await res.json();
                if (!res.ok) {
                    this.error = data.error || "导入失败";
                } else {
                    this.result = data;
                    this.$emit("changed");  // 让父组件重新拉列表/统计
                }
            } catch {
                this.error = "网络错误，请重试";
            } finally {
                this.importing = false;  // 无论成败都解锁按钮
            }
        },
    },
};
</script>

<style scoped>
.import-panel { background: rgba(255,255,255,0.82); border-radius: var(--radius); padding: 12px 16px; margin-bottom: 16px; box-shadow: var(--shadow); }
.import-panel h2 { margin: 0 0 4px; font-size: 16px; }
.hint { color: var(--muted); font-size: 13px; margin: 0 0 8px; }
.err { color: #dc2626; }
.report { margin-top: 8px; }
.ok { color: #059669; font-weight: bold; }
.bad { color: #dc2626; font-weight: bold; }
.report table { border-collapse: collapse; margin-top: 4px; }
.report th, .report td { border: 1px solid #e2e8f0; padding: 2px 10px; font-size: 13px; }
.report th { background: rgba(99, 102, 241, 0.12); }
</style>
