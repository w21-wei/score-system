// HistoryPanel 历史面板测试。纯展示组件，收尾练手。
// 关注点：null 值的兜底显示（'—'）和 operator 缺省（|| '—'）。

import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import HistoryPanel from '../HistoryPanel.vue'

const records = [
    { action: 'add',    old: null, new: 80,   operator: 'admin', time: '2026-12-01 09:00:00' },
    { action: 'update', old: 80,   new: 95,   operator: 'admin', time: '2026-12-01 10:00:00' },
    { action: 'delete', old: 95,   new: null, operator: null,    time: '2026-12-01 11:00:00' },
]

describe('HistoryPanel 组件', () => {
    it('标题带上学生姓名', () => {
        const wrapper = mount(HistoryPanel, { props: { name: '张三', records } })
        expect(wrapper.find('h3').text()).toContain('张三')
    })

    it('空记录：显示"暂无变更记录"，没有表格', () => {
        const wrapper = mount(HistoryPanel, { props: { name: '张三', records: [] } })
        expect(wrapper.text()).toContain('暂无变更记录')
        expect(wrapper.find('table').exists()).toBe(false)
    })

    it('每条记录渲染一行；null 显示破折号，operator 缺省也显示破折号', () => {
        const wrapper = mount(HistoryPanel, { props: { name: '张三', records } })
        const rows = wrapper.findAll('tbody tr')
        expect(rows.length).toBe(3)
        expect(rows[0].text()).toContain('—')  // old=null
        expect(rows[2].text()).toContain('—')  // new=null
        expect(rows[2].text()).toContain('—')  // operator=null（|| 兜底）
        expect(rows[1].text()).toContain('80') // 正常旧值
        expect(rows[1].text()).toContain('95') // 正常新值
    })

    it('点关闭：广播 close 事件', async () => {
        const wrapper = mount(HistoryPanel, { props: { name: '张三', records } })
        await wrapper.find('.close-btn').trigger('click')
        expect(wrapper.emitted('close')).toBeTruthy()
    })
})
