// ===== 学生成绩管理系统：app.js =====
// 知识点：数组、对象、DOM 查询/创建、循环渲染、事件监听、数组排序

// 数据源：一个数组，里面每个元素是一个对象（dict 的 JS 亲戚）
// 现在写死在 JS 里；将来会换成"从后端接口获取"
const students = [
    { name: "王五", count: 1, avg: 88.0, status: "pass", statusText: "及格" },
    { name: "孙七", count: 1, avg: 88.0, status: "pass", statusText: "及格" },
    { name: "O'Brien", count: 1, avg: 91.0, status: "pass", statusText: "及格" },
];

// 找到表格的数据区（DOM 查询）
const tbody = document.querySelector("tbody");

// 渲染函数：把一个数组变成表格行（循环渲染的标准模板）
function render(list) {
    tbody.innerHTML = ""; // 先清空旧内容
    for (const s of list) {
        const tr = document.createElement("tr");
        // 模板字符串 ${}：把对象的属性嵌进 HTML
        tr.innerHTML = `
            <td>${s.name}</td>
            <td>${s.count}</td>
            <td>${s.avg.toFixed(1)}</td>
            <td><span class="badge ${s.status}">${s.statusText}</span></td>
        `;
        tbody.appendChild(tr);
    }
}

// 事件监听：点击按钮 → 数组排序 → 重新渲染
document.querySelector("#sort-btn").addEventListener("click", () => {
    students.sort((a, b) => b.avg - a.avg); // 按平均分从高到低
    render(students);                        // 重新画表格
});

// 页面打开时先渲染一次
render(students);
