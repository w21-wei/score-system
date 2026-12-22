<!-- 状元榜组件：每科最高分得主（同分并列都上）。
     纯只读展示——数据由 fetchChampions 拉取，失败显示重试提示。 -->
<template>
    <div class="champions">
        <p v-if="error" class="err">{{ error }}</p>
        <p v-else-if="groups.length === 0" class="empty">还没有任何成绩，状元榜虚位以待</p>
        <div v-else class="champ-grid">
            <div v-for="g in groups" :key="g.subject" class="champ-card">
                <div class="champ-subject">📚 {{ g.subject }}</div>
                <div class="champ-names">
                    <span v-for="c in g.champions" :key="c.name" class="champ-name">
                        {{ c.name }}<span class="champ-score">{{ c.score }}分</span>
                    </span>
                </div>
            </div>
        </div>
    </div>
</template>

<script>
import { fetchChampions } from "../api";

export default {
    name: "ChampionsPanel",
    data() {
        return { groups: [], error: "" };
    },
    async mounted() {
        try {
            const res = await fetchChampions();
            if (!res.ok) throw new Error(res.status);
            const list = await res.json();
            // 扁平列表 → 按科目分组（并列得主同组）
            const map = new Map();
            list.forEach(r => {
                if (!map.has(r.subject)) map.set(r.subject, []);
                map.get(r.subject).push({ name: r.name, score: r.score });
            });
            this.groups = [...map.entries()].map(([subject, champions]) => ({ subject, champions }));
        } catch {
            this.error = "状元榜数据加载失败，请稍后重试";
        }
    },
};
</script>

<style scoped>
.champ-grid { display: flex; gap: 16px; flex-wrap: wrap; }
.champ-card {
    background: rgba(255, 255, 255, 0.82);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    padding: 14px 20px;
    min-width: 220px;
}
.champ-subject { font-size: 16px; font-weight: bold; color: var(--text); margin-bottom: 8px; }
.champ-name {
    display: inline-block; margin: 0 10px 6px 0;
    padding: 4px 12px; background: rgba(99, 102, 241, 0.12);
    border-radius: 8px; font-size: 15px;
}
.champ-score { margin-left: 6px; color: var(--primary); font-weight: bold; }
.empty { color: var(--muted); }
.err { color: #dc2626; }
</style>
