// ===== 学生成绩管理系统：app.js =====
// 知识点：DOM 查询/创建、循环渲染、事件监听、数组排序
// 数据来自 data.js（由 export_html.py 从数据库自动生成），本文件只管渲染

// 找到表格的数据区（DOM 查询）
const tbody = document.querySelector("tbody");

// 渲染统计卡片：把 classStats 的值填进三个卡片
function renderCards(stats) {
    document.querySelector("#stat-total").textContent = stats.total;
    document.querySelector("#stat-max").textContent =
        stats.maxAvg === null ? "--" : stats.maxAvg.toFixed(1);
    document.querySelector("#stat-avg").textContent =
        stats.avg === null ? "--" : stats.avg.toFixed(1);
}

// 渲染函数：把一个数组变成表格行（循环渲染的标准模板）
function render(list) {
    tbody.innerHTML = ""; // 先清空旧内容
    for (const s of list) {
        const tr = document.createElement("tr");
        // 模板字符串 ${}：把对象的属性嵌进 HTML
        // 注意：avg 可能是 null（没成绩的学生），要先判空
        const avgText = s.avg === null ? "暂无" : s.avg.toFixed(1);
        tr.innerHTML = `
            <td>${s.name}</td>
            <td>${s.count}</td>
            <td>${avgText}</td>
            <td><span class="badge ${s.status}">${s.statusText}</span></td>
        `;
        tbody.appendChild(tr);
    }
}

// 事件监听：点击按钮 → 数组排序 → 重新渲染
document.querySelector("#sort-btn").addEventListener("click", () => {
    // null（没成绩）排最后：有成绩的先比，再按平均分降序
    students.sort((a, b) => {
        if (a.avg === null) return 1;
        if (b.avg === null) return -1;
        return b.avg - a.avg;
    });
    render(students);                        // 重新画表格
});

// 页面打开时：渲染卡片 + 表格各一次
renderCards(classStats);
render(students);
