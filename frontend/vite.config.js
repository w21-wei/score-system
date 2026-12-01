// Vite 配置：告诉 Vite 用 Vue 插件（处理 .vue 文件），
// 并把 /api 开头的请求转发给 Flask（解决开发期跨域）
// defineConfig 从 vitest/config 导入：它完全兼容 vite 的配置，
// 额外允许 test 字段（vitest 的配置也住在这里，一份文件管构建和测试）
import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
    plugins: [vue()],
    server: {
        proxy: {
            '/api': 'http://127.0.0.1:5000',
        },
    },
    test: {
        environment: 'happy-dom',  // 测试在模拟浏览器环境里跑（Node 内存中的 DOM）
        globals: true,             // 测试文件里可以直接用 describe/it/expect，不用逐个 import
    },
})
