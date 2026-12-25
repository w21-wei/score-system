// api.js：数据层（前端重构 2026-12-16）。
// 全部后端 URL 只住在这一个文件里——组件不再自己拼地址，
// 改后端路由/参数时只动这里（与后端 Blueprint 拆分是同一分层思想的另一端）。
//
// 约定：每个函数只负责"拼 URL + 发请求"，返回原始 Response——
// 组件照旧自己判断 res.ok、解析 res.json()，行为与直接 fetch 完全一致，
// 因此现有测试（mock 全局 fetch 按 URL 分发）零改动。
//
// jsonBody：POST/PUT 的三件套（method + headers + body）收拢成一个助手，
// 消灭各组件里重复的 headers: { "Content-Type": "application/json" }。

const jsonBody = (data, method = "POST") => ({
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
});

// ---- 学生与回收站 ----
export const fetchStudents = (queryString) => fetch("/api/students?" + queryString);
export const fetchTrash = () => fetch("/api/trash");
export const addStudent = (payload) => fetch("/api/students", jsonBody(payload));
export const deleteStudent = (name) =>
    fetch(`/api/students/${encodeURIComponent(name)}`, { method: "DELETE" });
export const restoreStudent = (name) =>
    fetch(`/api/students/${encodeURIComponent(name)}/restore`, { method: "POST" });
export const purgeStudent = (name) =>
    fetch(`/api/trash/${encodeURIComponent(name)}`, { method: "DELETE" });
export const transferClass = (name, classId) =>
    fetch(`/api/students/${encodeURIComponent(name)}/class`, jsonBody({ class_id: classId }, "PUT"));
export const fetchStudentScores = (name) =>
    fetch(`/api/students/${encodeURIComponent(name)}/scores`);
export const fetchBatchScores = (classId, subjectId) =>
    fetch(`/api/scores/batch?class_id=${classId}&subject_id=${subjectId}`);
export const saveBatchScores = (payload) => fetch("/api/scores/batch", jsonBody(payload));
export const fetchRankTrend = (name, subjectId) =>
    fetch(`/api/students/${encodeURIComponent(name)}/rank-trend?subject_id=${subjectId}`);

// ---- 成绩与历史 ----
export const addScore = (payload) => fetch("/api/scores", jsonBody(payload));
export const updateScore = (name, payload) =>
    fetch(`/api/scores/${encodeURIComponent(name)}`, jsonBody(payload, "PUT"));
export const deleteScore = (name, subjectId) =>
    fetch(`/api/scores/${encodeURIComponent(name)}/${subjectId}`, { method: "DELETE" });
export const fetchHistory = (name) =>
    fetch(`/api/history/${encodeURIComponent(name)}`);

// ---- 班级与科目 ----
export const fetchClasses = () => fetch("/api/classes");
export const createClass = (name) => fetch("/api/classes", jsonBody({ name }));
export const deleteClass = (id) => fetch(`/api/classes/${id}`, { method: "DELETE" });
export const fetchSubjects = () => fetch("/api/subjects");
export const createSubject = (name) => fetch("/api/subjects", jsonBody({ name }));
export const deleteSubject = (id) => fetch(`/api/subjects/${id}`, { method: "DELETE" });
export const setSubjectWeight = (id, weight) =>
    fetch(`/api/subjects/${id}/weight`, jsonBody({ weight }, "PUT"));

// ---- 分析与排名 ----
export const fetchRank = (queryString) => fetch("/api/rank?" + queryString);
export const fetchDistribution = () => fetch("/api/stats/distribution");
export const fetchHeatmap = () => fetch("/api/stats/heatmap");
export const fetchAllStudentsForChart = () => fetch("/api/students?per_page=1000");
export const fetchStatsSubjects = () => fetch("/api/stats/subjects");
export const fetchStatsClasses = () => fetch("/api/stats/classes");
export const fetchChampions = () => fetch("/api/champions");
export const updatePassword = (payload) => fetch("/api/password", jsonBody(payload, "PUT"));
export const fetchClassReport = (classId) => fetch(`/api/report/class/${classId}`);

// ---- Excel 进出 ----
export const importExcel = (formData) => fetch("/api/import", {
    method: "POST",
    body: formData,   // FormData 不能手写 Content-Type（浏览器要自动带 multipart 边界）
});
