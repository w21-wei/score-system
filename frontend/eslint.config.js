// ESLint 平面配置（eslint 10）：与后端 pyflakes 对齐的前端质量闸。
// 规则取"防错优先"（essential + 核心 no-unused-vars），不带风格类规则——
// 风格留给约定，防错交给闸门。
import js from "@eslint/js";
import pluginVue from "eslint-plugin-vue";

export default [
  { ignores: ["dist/**", "node_modules/**"] },
  js.configs.recommended,
  ...pluginVue.configs["flat/essential"],
  {
    // 运行时全局（浏览器 + vitest/node 都提供）：fetch 系/定时器/确认框
    languageOptions: {
      globals: {
        fetch: "readonly",
        FormData: "readonly",
        URLSearchParams: "readonly",
        setTimeout: "readonly",
        clearTimeout: "readonly",
        confirm: "readonly",
      },
    },
  },
  {
    rules: {
      // 组件名单词数（StudentList 等都是两词 ✓，但 AddForm 也两词；关掉避免噪音）
      "vue/multi-word-component-names": "off",
      // 未使用变量：只报变量，不管函数参数（事件回调常带用不到的参数）
      "no-unused-vars": ["error", { args: "none" }],
    },
  },
  {
    // 测试文件跑在 vitest/happy-dom 环境：global/File 是环境提供的全局
    files: ["**/__tests__/**/*.js"],
    languageOptions: {
      globals: {
        global: "readonly",
        File: "readonly",
      },
    },
  },
];
