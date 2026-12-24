<!-- 设置面板：在线修改登录密码（契约见 REQUIREMENTS.md《密码可修改》）。
     三栏表单（当前/新/确认）+ 前置校验 + busy 防连点。
     成功后提示重新登录——Basic Auth 凭据由浏览器缓存，改完旧凭据会 401 弹登录框，
     这是协议特性：面板要提前把话说清楚，不让用户以为改坏了。 -->
<template>
    <div class="settings-panel">
        <h3>⚙ 修改登录密码</h3>
        <p class="hint">
            改完立即生效。浏览器缓存了旧凭据——修改成功后，下一个请求会自动弹出登录框，
            输入新密码即可（这是 Basic Auth 的协议特性，不是故障）。
        </p>
        <div class="form-col">
            <input type="password" v-model="current" placeholder="当前密码" autocomplete="current-password">
            <input type="password" v-model="newPwd" placeholder="新密码（至少 8 位）" autocomplete="new-password">
            <input type="password" v-model="confirm" placeholder="确认新密码" autocomplete="new-password">
            <button :disabled="!canSubmit || busy" @click="submit">确认修改</button>
        </div>
        <p v-if="error" class="err">{{ error }}</p>
        <p v-if="successMsg" class="success-msg">✅ {{ successMsg }}</p>
    </div>
</template>

<script>
import { updatePassword } from "../api";

export default {
    name: "SettingsPanel",
    data() {
        return {
            current: "", newPwd: "", confirm: "",
            error: "", successMsg: "", busy: false,
        };
    },
    computed: {
        // 三栏都填了才可点（强度/一致性校验放 submit，错误就地展示）
        canSubmit() {
            return this.current !== "" && this.newPwd !== "" && this.confirm !== "";
        },
    },
    methods: {
        async submit() {
            if (this.busy) return;                 // 防连点（与卡片写操作同一把锁的思路）
            this.error = ""; this.successMsg = "";
            if (this.newPwd.length < 8) { this.error = "新密码至少需要 8 位"; return; }
            if (this.newPwd !== this.confirm) { this.error = "两次输入的新密码不一致"; return; }
            if (this.newPwd === this.current) { this.error = "新密码不能与当前密码相同"; return; }
            this.busy = true;
            try {
                const res = await updatePassword({ current: this.current, new: this.newPwd });
                const data = await res.json();
                if (!res.ok) {
                    this.error = data.error || "修改失败";
                    return;
                }
                this.current = this.newPwd = this.confirm = "";
                this.successMsg = data.message || "密码已修改，请用新密码重新登录";
            } finally {
                this.busy = false;
            }
        },
    },
};
</script>

<style scoped>
.settings-panel { max-width: 420px; }
.hint { color: var(--muted); font-size: 13px; line-height: 1.6; }
.form-col { display: flex; flex-direction: column; gap: 10px; margin-top: 12px; }
.form-col input {
    padding: 8px 12px;
    border: 1px solid var(--primary); border-radius: 8px; outline: none;
    transition: box-shadow 0.15s;
}
.form-col input:focus { box-shadow: var(--ring); }
.form-col button {
    align-self: flex-start;
    background: linear-gradient(135deg, #6366f1, #4f46e5); border: none; color: #fff;
    border-radius: 8px; padding: 8px 18px; cursor: pointer;
}
.form-col button:disabled { opacity: 0.5; cursor: not-allowed; }
.err { color: #dc2626; }
.success-msg {
    color: #059669; background: #dcfce7;
    padding: 6px 14px; border-radius: 8px; font-size: 13px;
}
</style>
