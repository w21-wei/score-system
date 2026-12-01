// StudentList 组件测试。
// 新技能一：props 注入 —— 用假数据渲染列表，不依赖任何后端。
// 新技能二：事件断言 —— wrapper.emitted() 检查组件向父组件广播了什么。
// 注意：alert 在 Node 里不存在，要用 vi.stubGlobal 顶替（见"改成绩填非法值"用例）。

import { describe, it, expect, vi, afterEach } from 'vitest'
import { mount } from '@vue/test-utils'
import StudentList from '../StudentList.vue'

// 三种状态各来一个学生，顺便覆盖平均分的各种形态
const fakeStudents = [
    { name: '张三', count: 2, avg: 88.5,  status: 'pass', statusText: '及格' },
    { name: '李四', count: 1, avg: 40,    status: 'fail', statusText: '不及格' },
    { name: '王五', count: 0, avg: null,  status: 'none', statusText: '暂无成绩' },
]

function mountList() {
    return mount(StudentList, { props: { students: fakeStudents } })
}

afterEach(() => {
    vi.unstubAllGlobals()  // 清掉 stubGlobal 留下的替身，避免污染下一个用例
})

describe('StudentList 组件', () => {
    // ---- 渲染 ----
    it('每个学生渲染一行，平均分保留一位小数', () => {
        const wrapper = mountList()
        const rows = wrapper.findAll('tbody tr')
        expect(rows.length).toBe(3)
        expect(rows[0].text()).toContain('张三')
        expect(rows[0].text()).toContain('88.5')   // toFixed(1) 生效
        expect(rows[2].text()).toContain('暂无')   // avg=null 显示"暂无"
    })

    it('及格/不及格/暂无 三种徽章样式正确', () => {
        const wrapper = mountList()
        const badges = wrapper.findAll('.badge')
        expect(badges[0].classes()).toContain('pass')
        expect(badges[1].classes()).toContain('fail')
        expect(badges[2].classes()).toContain('none')
    })

    // ---- 事件广播 ----
    it('点删除：向父组件广播 remove 事件并带上姓名', async () => {
        const wrapper = mountList()
        await wrapper.findAll('.del-btn')[0].trigger('click')  // 第一行的删除
        expect(wrapper.emitted('remove')).toBeTruthy()
        expect(wrapper.emitted('remove')[0]).toEqual(['张三'])
    })

    it('点历史：向父组件广播 history 事件', async () => {
        const wrapper = mountList()
        const historyBtns = wrapper.findAll('button').filter(b => b.text() === '历史')
        await historyBtns[1].trigger('click')  // 第二行的历史
        expect(wrapper.emitted('history')[0]).toEqual(['李四'])
    })

    // ---- 行内编辑 ----
    it('点改：出现编辑框并预填当前平均分；保存后广播 update', async () => {
        const wrapper = mountList()
        await wrapper.findAll('.edit-btn')[0].trigger('click')

        const input = wrapper.find('.edit-input')
        expect(input.exists()).toBe(true)
        expect(input.element.value).toBe('88.5')  // 预填旧分数

        await input.setValue('95')
        await wrapper.find('button').trigger('click')  // 保存按钮
        expect(wrapper.emitted('update')[0]).toEqual([{ name: '张三', score: 95 }])
        expect(wrapper.find('.edit-input').exists()).toBe(false)  // 编辑框已收起
    })

    it('编辑中点取消：不广播任何事件，回到展示态', async () => {
        const wrapper = mountList()
        await wrapper.findAll('.edit-btn')[0].trigger('click')
        const cancelBtn = wrapper.findAll('button').find(b => b.text() === '取消')
        await cancelBtn.trigger('click')
        expect(wrapper.find('.edit-input').exists()).toBe(false)
        expect(wrapper.emitted('update')).toBeFalsy()
    })

    it('编辑框填非法成绩：alert 拦截，不广播 update', async () => {
        const alertMock = vi.fn()
        vi.stubGlobal('alert', alertMock)  // happy-dom 没有真弹窗，用替身接住调用

        const wrapper = mountList()
        await wrapper.findAll('.edit-btn')[0].trigger('click')
        await wrapper.find('.edit-input').setValue('999')
        await wrapper.find('.edit-input').trigger('keyup.enter')

        expect(alertMock).toHaveBeenCalledOnce()
        expect(wrapper.emitted('update')).toBeFalsy()
    })
})
