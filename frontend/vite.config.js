// Vite 配置：告诉 Vite 用 Vue 插件（处理 .vue 文件），
// 并把 /api 开头的请求转发给 Flask（解决开发期跨域）
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
    plugins: [vue()],
    server: {
        proxy: {
            '/api': 'http://127.0.0.1:5000',
        },
    },
})
