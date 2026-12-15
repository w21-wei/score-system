// StudentProfile 档案弹窗组件测试。
// 纯展示组件：数据全靠 props 注入，断言渲染 + close 事件。
// 内嵌 HistoryPanel（含动态 import echarts），必须像 ChartPanel 一样 mock 掉。

import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import StudentProfile from '../StudentProfile.vue'

// jsdom 无 canvas，真 echarts 会每帧报错——与 ChartPanel.test.js 同款替换
vi.mock('echarts', () => ({
    init: vi.fn(() => ({ setOption: vi.fn(), dispose: vi.fn() })),
}))

const student = {
    name: '张三', className: '三班', count: 2, avg: 75,
    status: 'pass', statusText: '及格',
}
const scores = [
    { subject_id: 1, subject: '综合', score: 80 },
    { subject_id: 2, subject: '数学', score: 90 },
]
const records = [
    { action: '更新', old: 80, new: 90, time: '2026-12-14 10:00', operator: 'admin' },
]

function mountProfile(props = {}) {
    return mount(StudentProfile, {
        props: { student, scores, records, ...props },
    })
}

describe('StudentProfile 档案弹窗', () => {
    it('头部概要：门数/平均分从各科成绩算全貌（班级来自列表数据）', () => {
        const wrapper = mountProfile()
        const summary = wrapper.find('.summary')
        expect(summary.text()).toContain('三班')
        expect(summary.text()).toContain('门数：2 门有成绩')   // scores.length，不是列表行的 count
        expect(summary.text()).toContain('平均分：85.0')       // (80+90)/2，与下方成绩表一致
        expect(summary.find('.badge').classes()).toContain('pass')
    })

    it('无成绩时：门数 0、平均分暂无', () => {
        const wrapper = mountProfile({ scores: [] })
        expect(wrapper.find('.summary').text()).toContain('门数：0 门有成绩')
        expect(wrapper.find('.summary').text()).toContain('平均分：暂无')
    })

    it('各科成绩表逐行渲染', () => {
        const wrapper = mountProfile()
        const rows = wrapper.findAll('.score-table tbody tr')
        expect(rows.length).toBe(2)
        expect(rows[0].text()).toContain('综合')
        expect(rows[1].text()).toContain('数学')
        expect(rows[1].text()).toContain('90')
    })

    it('无成绩时显示占位文案', () => {
        const wrapper = mountProfile({ scores: [] })
        expect(wrapper.text()).toContain('暂无成绩记录')
        expect(wrapper.find('.score-table').exists()).toBe(false)
    })

    it('内嵌 HistoryPanel：复用历史渲染而不是重复造轮子', () => {
        const wrapper = mountProfile()
        expect(wrapper.text()).toContain('张三 的成绩变更历史')
        expect(wrapper.text()).toContain('更新')
        expect(wrapper.text()).toContain('admin')
    })

    it('点遮罩关闭：广播 close 事件', async () => {
        const wrapper = mountProfile()
        await wrapper.find('.profile-mask').trigger('click')
        expect(wrapper.emitted('close')).toBeTruthy()
    })

    it('HistoryPanel 自带的关闭按钮也能关整个档案', async () => {
        const wrapper = mountProfile()
        await wrapper.find('.close-btn').trigger('click')
        expect(wrapper.emitted('close')).toBeTruthy()
    })
})
