// TrashPanel 回收站测试。套路与 StudentList 相同：
// props 注入假数据 → 断言渲染 → 点击按钮 → 断言带参事件。
// 新增一个关注点：空态（v-if / v-else 的两个分支都要走到）。

import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import TrashPanel from '../TrashPanel.vue'

describe('TrashPanel 组件', () => {
    it('空回收站：显示提示文字，没有表格', () => {
        const wrapper = mount(TrashPanel, { props: { trash: [] } })
        expect(wrapper.text()).toContain('回收站是空的')
        expect(wrapper.find('table').exists()).toBe(false)
    })

    it('有被删学生：每个渲染一行，显示姓名', () => {
        const trash = [
            { id: 1, name: '张三' },
            { id: 2, name: '李四' },
        ]
        const wrapper = mount(TrashPanel, { props: { trash } })
        const rows = wrapper.findAll('tbody tr')
        expect(rows.length).toBe(2)
        expect(rows[0].text()).toContain('张三')
        expect(rows[1].text()).toContain('李四')
    })

    it('点还原：广播 restore 事件并带姓名', async () => {
        const wrapper = mount(TrashPanel, {
            props: { trash: [{ id: 1, name: '张三' }] },
        })
        await wrapper.findAll('button').filter(b => b.text() === '还原')[0].trigger('click')
        expect(wrapper.emitted('restore')[0]).toEqual(['张三'])
    })

    it('点彻底删除：广播 purge 事件并带姓名', async () => {
        const wrapper = mount(TrashPanel, {
            props: { trash: [{ id: 1, name: '张三' }] },
        })
        await wrapper.findAll('button').filter(b => b.text() === '彻底删除')[0].trigger('click')
        expect(wrapper.emitted('purge')[0]).toEqual(['张三'])
    })
})
