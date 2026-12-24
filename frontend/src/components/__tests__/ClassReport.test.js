// ClassReport 班级报告测试。
// 覆盖：挂载拉班级清单并默认选第一个 / 报告渲染（概要/冠军/分布/名次表）/
//       切班级重新拉取 / 404 错误展示。
// vi.mock 替换 echarts（happy-dom 无画布，动态 import 在组件里）。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ClassReport from '../ClassReport.vue'

const { initMock, setOptionMock } = vi.hoisted(() => ({
    initMock: vi.fn(),
    setOptionMock: vi.fn(),
}))
vi.mock('echarts', () => ({
    init: initMock.mockImplementation(() => ({ setOption: setOptionMock, dispose: vi.fn() })),
}))

const jsonResp = (data, ok = true) => ({ ok, json: async () => data })

const classes = [{ id: 9, name: '1', count: 3 }, { id: 10, name: '2', count: 2 }]
const report9 = {
    class_name: '1', student_count: 3, overall_avg: 81.7,
    subjects: [
        { name: '综合', count: 3, avg: 83.3, top_score: 90, tops: ['甲', '乙'] },
        { name: '数学', count: 1, avg: 80, top_score: 80, tops: ['甲'] },
    ],
    distribution: [
        { key: 'fail', label: '不及格(<60)', count: 0 },
        { key: 's90', label: '优秀(90-100)', count: 1 },
    ],
    students: [
        { name: '乙', count: 1, avg: 90, rank: 1 },
        { name: '丙', count: 1, avg: 70, rank: null },
    ],
}
const report10 = {
    class_name: '2', student_count: 2, overall_avg: 55,
    subjects: [], distribution: [], students: [],
}

beforeEach(() => {
    initMock.mockClear()
    setOptionMock.mockClear()
})

function installFetch({ reports = { 9: report9, 10: report10 } } = {}) {
    const calls = []
    global.fetch = vi.fn(async (url) => {
        calls.push(String(url))
        if (url === '/api/classes') return jsonResp(classes)
        const m = url.match(/\/api\/report\/class\/(\d+)/)
        if (m) {
            const r = reports[Number(m[1])]
            if (r === null) return jsonResp({ error: `班级 ${m[1]} 不存在` }, false)
            return jsonResp(r)
        }
        return jsonResp([])
    })
    return calls
}

describe('ClassReport 班级报告', () => {
    it('挂载拉班级清单默认选第一个，报告各区块渲染齐全', async () => {
        installFetch()
        const wrapper = mount(ClassReport)
        await flushPromises()

        expect(wrapper.text()).toContain('3 人')
        expect(wrapper.text()).toContain('全科平均分：81.7')
        expect(wrapper.text()).toContain('甲、乙（90 分）')   // 并列冠军同框
        expect(wrapper.text()).toContain('甲（80 分）')
        expect(wrapper.text()).toContain('优秀(90-100)')
        const rows = wrapper.findAll('.rank-table tbody tr')
        expect(rows.length).toBe(2)
        expect(rows[0].text()).toContain('乙')
        expect(rows[1].text()).toContain('—')                // 无成绩名次留空
        expect(setOptionMock).toHaveBeenCalled()             // 各科均分柱状图真画了
    })

    it('切换班级：重新拉取对应报告', async () => {
        const calls = installFetch()
        const wrapper = mount(ClassReport)
        await flushPromises()
        const base = calls.length

        await wrapper.find('select').setValue('10')
        await flushPromises()
        expect(calls.slice(base).some(c => c.includes('/api/report/class/10'))).toBe(true)
        expect(wrapper.text()).toContain('2 人')
    })

    it('班不存在（404）：错误信息展示，不留旧报告', async () => {
        installFetch({ reports: { 9: null } })
        const wrapper = mount(ClassReport)
        await flushPromises()
        expect(wrapper.text()).toContain('不存在')
        expect(wrapper.vm.report).toBe(null)
    })
})
