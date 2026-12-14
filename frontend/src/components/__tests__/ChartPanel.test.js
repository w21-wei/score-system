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
const fakeSubStats = [
    { id: 1, name: '数学', count: 3, avg: 80 },
    { id: 2, name: '物理', count: 1, avg: 60 },
    { id: 3, name: '综合', count: 0, avg: null },   // 无成绩科目：不进对比图
]
const fakeClsStats = [
    { id: 1, name: '一班', count: 2, avg: 90 },
    { id: 2, name: '二班', count: 1, avg: 70 },
    { id: 3, name: '三班', count: 0, avg: null },   // 空班：不进对比图
]

beforeEach(() => {
    initMock.mockClear()
    setOptionMock.mockClear()
    global.fetch = vi.fn((url) => {
        if (String(url).includes('/api/stats/distribution')) {
            return Promise.resolve({ json: async () => fakeBands })
        }
        if (String(url).includes('/api/stats/subjects')) {
            return Promise.resolve({ json: async () => fakeSubStats })
        }
        if (String(url).includes('/api/stats/classes')) {
            return Promise.resolve({ json: async () => fakeClsStats })
        }
        return Promise.resolve({ json: async () => fakeStudents })
    })
})

describe('ChartPanel 组件', () => {
    it('并行拉取分布、学生、各科、各班统计，初始化四张图', async () => {
        mount(ChartPanel)
        await flushPromises()

        expect(global.fetch).toHaveBeenCalledTimes(4)
        expect(initMock).toHaveBeenCalledTimes(4)
        expect(setOptionMock).toHaveBeenCalledTimes(4)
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

    it('各科对比图：数据降序、无成绩科目（avg=null）被过滤', async () => {
        mount(ChartPanel)
        await flushPromises()

        const subj = setOptionMock.mock.calls[2][0]
        expect(subj.xAxis.data).toEqual(['数学', '物理'])  // 80 > 60，综合(avg=null)被滤掉
        expect(subj.series[0].data).toEqual([80, 60])
        expect(subj.xAxis.data).not.toContain('综合')
    })

    it('各班对比图：数据降序、空班（avg=null）被过滤，tooltip 带人数', async () => {
        mount(ChartPanel)
        await flushPromises()

        const cls = setOptionMock.mock.calls[3][0]
        expect(cls.xAxis.data).toEqual(['一班', '二班'])   // 90 > 70，三班(avg=null)被滤掉
        expect(cls.series[0].data).toEqual([90, 70])
        expect(cls.xAxis.data).not.toContain('三班')
        // tooltip 闭包用的是过滤后的数组：dataIndex=0 应对应一班（2 人）
        // 注意 echarts 的 formatter 收到的是参数数组 p（取 p[0]），不是单个对象
        expect(cls.tooltip.formatter([{ name: '一班', value: 90, dataIndex: 0 }])).toContain('2 人')
    })

    it('卸载时释放图表实例（dispose 防泄漏）', async () => {
        const wrapper = mount(ChartPanel)
        await flushPromises()
        const pieInstance = initMock.mock.results[0].value
        const subjInstance = initMock.mock.results[2].value
        const clsInstance = initMock.mock.results[3].value
        wrapper.unmount()
        expect(pieInstance.dispose).toHaveBeenCalled()
        expect(subjInstance.dispose).toHaveBeenCalled()
        expect(clsInstance.dispose).toHaveBeenCalled()
    })
})
