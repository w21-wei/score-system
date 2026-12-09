// HistoryPanel 历史面板测试。纯展示组件 + 成绩折线图。
// 关注点：null 值兜底（'—'）、operator 缺省（|| '—'）、折线图的数据筛选与生命周期。
// echarts 用 vi.mock 顶替（动态 import 同样被拦截），happy-dom 没有可绘图的 canvas。

import { describe, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import HistoryPanel from '../HistoryPanel.vue'

const { initMock, setOptionMock } = vi.hoisted(() => ({
    initMock: vi.fn(),
    setOptionMock: vi.fn(),
}))
vi.mock('echarts', () => ({
    init: initMock.mockImplementation(() => ({ setOption: setOptionMock, dispose: vi.fn() })),
}))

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

    // ---- 折线图 ----
    it('≥2 个数值记录：初始化图表，数据按时间正序、跳过非数值记录', async () => {
        initMock.mockClear()      // 前面的用例也挂载过组件，先清零计数再断言
        setOptionMock.mockClear()
        const wrapper = mount(HistoryPanel, {
            props: {
                name: '张三',
                records: [
                    { action: 'update', old: 80, new: 95, operator: 'a', time: '2026-12-02 10:00:00' },
                    { action: '转班',   old: null, new: null, operator: 'a', time: '2026-12-02 09:00:00', oldLabel: '一班', newLabel: '二班' },
                    { action: 'add',    old: null, new: 80,   operator: 'a', time: '2026-12-01 09:00:00' },
                    { action: 'update', old: 95, new: 60,   operator: 'a', time: '2026-12-03 10:00:00' },
                ],
            },
        })
        await flushPromises()  // 动态 import 是异步的，等它落地

        expect(initMock).toHaveBeenCalledTimes(1)
        const option = setOptionMock.mock.calls[0][0]
        // 时间正序：12-01 的 80 → 12-02 的 95 → 12-03 的 60；转班记录（new=null）被跳过
        expect(option.xAxis.data).toEqual([
            '2026-12-01 09:00:00', '2026-12-02 10:00:00', '2026-12-03 10:00:00',
        ])
        expect(option.series[0].data).toEqual([80, 95, 60])
        expect(option.series[0].type).toBe('line')
        wrapper.unmount()
        expect(initMock.mock.results[0].value.dispose).toHaveBeenCalled()  // 卸载释放
    })

    it('少于 2 个数值记录：不初始化图表', async () => {
        initMock.mockClear()
        const wrapper = mount(HistoryPanel, {
            props: { name: '张三', records: [{ action: 'add', old: null, new: 80, operator: 'a', time: 't' }] },
        })
        await flushPromises()
        expect(initMock).not.toHaveBeenCalled()
    })
})
