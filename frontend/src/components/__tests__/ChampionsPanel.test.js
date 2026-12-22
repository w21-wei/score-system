// ChampionsPanel 组件测试：fetch 分诊台 + 分组渲染断言。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ChampionsPanel from '../ChampionsPanel.vue'

const fakeChampions = [
    { subject: '数学', name: '张三', score: 90 },
    { subject: '数学', name: '李四', score: 90 },   // 同分并列
    { subject: '综合', name: '王五', score: 100 },
]

beforeEach(() => {
    global.fetch = vi.fn(async (url) => {
        if (String(url) === '/api/champions') {
            return { ok: true, json: async () => fakeChampions }
        }
        return { ok: false, json: async () => ({}) }
    })
})

describe('ChampionsPanel 状元榜', () => {
    it('按科目分组渲染，并列得主同组并排', async () => {
        const wrapper = mount(ChampionsPanel)
        await flushPromises()

        const cards = wrapper.findAll('.champ-card')
        expect(cards.length).toBe(2)                      // 数学、综合两组
        const mathCard = cards.find(c => c.text().includes('数学'))
        expect(mathCard.text()).toContain('张三')
        expect(mathCard.text()).toContain('李四')         // 并列都上
        expect(mathCard.findAll('.champ-name').length).toBe(2)
    })

    it('空榜单：显示占位文案', async () => {
        global.fetch = vi.fn(async () => ({ ok: true, json: async () => [] }))
        const wrapper = mount(ChampionsPanel)
        await flushPromises()
        expect(wrapper.text()).toContain('状元榜虚位以待')
    })

    it('加载失败：显示重试提示，不渲染卡片', async () => {
        global.fetch = vi.fn(async () => ({ ok: false, json: async () => ({}) }))
        const wrapper = mount(ChampionsPanel)
        await flushPromises()
        expect(wrapper.text()).toContain('数据加载失败')
        expect(wrapper.findAll('.champ-card').length).toBe(0)
    })
})
