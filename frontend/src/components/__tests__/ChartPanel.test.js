// ChartPanel 组件测试（从记账本移植的方法）：
// vi.mock 替换 echarts（happy-dom 无画布），全局 fetch 分诊台替换接口。
// 注意：本组件用 Options API + 原生 fetch（与本项目风格一致）。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ChartPanel from '../ChartPanel.vue'

const { initMock, setOptionMock } = vi.hoisted(() => ({
    initMock: vi.fn(),
    setOptionMock: vi.fn(),
}))
vi.mock('echarts', () => ({
    init: initMock.mockImplementation(() => ({ setOption: setOptionMock, dispose: vi.fn() })),
}))

const fakeBands = {
    bands: [
        { key: 'fail', label: '不及格(<60)', count: 1 },
        { key: 's90', label: '优秀(90-100)', count: 2 },
    ],
}
const fakeStudents = {
    students: [
        { name: '张三', avg: 88.5, count: 2, status: 'pass' },
        { name: '李四', avg: 92, count: 1, status: 'pass' },
        { name: '王五', avg: null, count: 0, status: 'none' },   // 无成绩：不进柱状图
    ],
}

beforeEach(() => {
    initMock.mockClear()
    setOptionMock.mockClear()
    global.fetch = vi.fn((url) => {
        if (String(url).includes('/api/stats/distribution')) {
            return Promise.resolve({ json: async () => fakeBands })
        }
        return Promise.resolve({ json: async () => fakeStudents })
    })
})

describe('ChartPanel 组件', () => {
    it('并行拉取分布和学生数据，初始化两张图', async () => {
        mount(ChartPanel)
        await flushPromises()

        expect(global.fetch).toHaveBeenCalledTimes(2)
        expect(initMock).toHaveBeenCalledTimes(2)
        expect(setOptionMock).toHaveBeenCalledTimes(2)
    })

    it('饼图数据：来自 distribution 且过滤掉 0 人的档', async () => {
        mount(ChartPanel)
        await flushPromises()

        const pie = setOptionMock.mock.calls[0][0]
        expect(pie.series[0].data).toEqual([
            { name: '不及格(<60)', value: 1 },
            { name: '优秀(90-100)', value: 2 },
        ])
    })

    it('柱状图：按平均分降序，无成绩的学生被过滤', async () => {
        mount(ChartPanel)
        await flushPromises()

        const bar = setOptionMock.mock.calls[1][0]
        expect(bar.yAxis.data).toEqual(['李四', '张三'])   // 92 > 88.5，降序
        expect(bar.series[0].data).toEqual([92, 88.5])
        expect(bar.yAxis.data).not.toContain('王五')
    })

    it('卸载时释放图表实例（dispose 防泄漏）', async () => {
        const wrapper = mount(ChartPanel)
        await flushPromises()
        const pieInstance = initMock.mock.results[0].value
        wrapper.unmount()
        expect(pieInstance.dispose).toHaveBeenCalled()
    })
})
