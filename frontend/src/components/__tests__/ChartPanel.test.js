// ChartPanel 组件测试：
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
// 热力图：两班两科，二班没考物理 → 该格缺席
const fakeHeatmap = {
    classes: ['一班', '二班'],
    subjects: ['数学', '物理'],
    data: [[0, 0, 85.5], [0, 1, 60], [1, 0, 70]],
}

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
        if (String(url).includes('/api/stats/heatmap')) {
            return Promise.resolve({ json: async () => fakeHeatmap })
        }
        return Promise.resolve({ json: async () => fakeStudents })
    })
})

describe('ChartPanel 组件', () => {
    it('并行拉取分布、学生、各科、各班、热力图，初始化五张图', async () => {
        mount(ChartPanel)
        await flushPromises()

        expect(global.fetch).toHaveBeenCalledTimes(5)
        expect(initMock).toHaveBeenCalledTimes(5)
        expect(setOptionMock).toHaveBeenCalledTimes(5)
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

    it('热力图：坐标转成 echarts 的 [列,行,值]，visualMap 存在', async () => {
        mount(ChartPanel)
        await flushPromises()

        const heat = setOptionMock.mock.calls[4][0]
        expect(heat.xAxis.data).toEqual(['数学', '物理'])      // 列 = 科目
        expect(heat.yAxis.data).toEqual(['一班', '二班'])      // 行 = 班级
        // 后端 [行号,列号,值] → echarts [列号,行号,值]；二班没考物理 → 缺席不补 0
        expect(heat.series[0].data).toEqual([[0, 0, 85.5], [1, 0, 60], [0, 1, 70]])
        expect(heat.series[0].type).toBe('heatmap')
        expect(heat.visualMap).toBeTruthy()
        // tooltip 闭包：value = [列(科), 行(班), 值]（echarts 约定）
        expect(heat.tooltip.formatter({ value: [0, 0, 85.5] })).toContain('一班·数学')
        expect(heat.tooltip.formatter({ value: [0, 1, 70] })).toContain('二班·数学')
    })
})
