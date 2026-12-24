// StudentCompare 学生对比测试。
// 覆盖：选 0/1 人提示不出图 / 选 2 人出雷达图（未考 null 断点、真实 0 分照画）/
//       对照表格子（含班内排名、未考 "—"）/ 4 人并行拉取 / 拉取失败横幅。
// vi.mock 替换 echarts（happy-dom 无画布，动态 import 在组件里）。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import StudentCompare from '../StudentCompare.vue'

const { initMock, setOptionMock } = vi.hoisted(() => ({
    initMock: vi.fn(),
    setOptionMock: vi.fn(),
}))
vi.mock('echarts', () => ({
    init: initMock.mockImplementation(() => ({
        setOption: setOptionMock, dispose: vi.fn(), clear: vi.fn(),
    })),
}))

const jsonResp = (data, ok = true) => ({ ok, json: async () => data })

const roster = {
    students: [
        { name: '甲', avg: 85 }, { name: '乙', avg: 90 },
        { name: '丙', avg: null }, { name: '丁', avg: 0 },
    ],
}
const subjects = [{ id: 1, name: '综合' }, { id: 2, name: '数学' }]

const scoreOf = {
    甲: [
        { subject_id: 1, subject: '综合', score: 90, class_rank: 2 },
        { subject_id: 2, subject: '数学', score: 80, class_rank: 1 },
    ],
    乙: [{ subject_id: 1, subject: '综合', score: 90, class_rank: 1 }],
    丙: [],                                                    // 什么都没考
    丁: [{ subject_id: 1, subject: '综合', score: 0, class_rank: 3 }], // 真实 0 分（考了）
}

function installFetch({ failName = null } = {}) {
    const calls = []
    global.fetch = vi.fn(async (url) => {
        calls.push(String(url))
        if (url === '/api/students?per_page=1000') return jsonResp(roster)
        if (url === '/api/subjects') return jsonResp(subjects)
        const m = url.match(/\/api\/students\/(.+)\/scores$/)
        if (m) {
            const name = decodeURIComponent(m[1])
            if (name === failName) return jsonResp({ error: `学生 ${name} 不存在` }, false)
            return jsonResp(scoreOf[name] || [])
        }
        return jsonResp([])
    })
    return calls
}

beforeEach(() => {
    initMock.mockClear()
    setOptionMock.mockClear()
})

const selectN = (wrapper, n) => wrapper.find(`select[aria-label="对比学生 ${n}"]`)
// 动态绑定的 option 用 setValue 按值匹配在 happy-dom 里不稳，必须 option.setSelected()；
// 选项文本带均分后缀（"甲（85）"），按 option 的 value 属性匹配而不是文本
async function pick(wrapper, slot, name) {
    const opt = selectN(wrapper, slot).findAll('option')
        .find(o => o.element.value === name)
    await opt.setSelected()
}
// 取最近一次雷达绘制（换人会多次 setOption，断言要对着最新状态）
const radarCall = () => {
    const calls = setOptionMock.mock.calls.map(c => c[0]).filter(o => o.series?.[0]?.type === 'radar')
    return calls[calls.length - 1]
}

describe('StudentCompare 学生对比', () => {
    it('选 0/1 人：只有提示语不出图；选够 2 人出雷达图', async () => {
        installFetch()
        const wrapper = mount(StudentCompare)
        await flushPromises()

        expect(wrapper.text()).toContain('选 2~4 个学生开始对比')
        expect(setOptionMock).not.toHaveBeenCalled()

        await pick(wrapper, 1, '甲')
        await flushPromises()
        expect(wrapper.text()).toContain('选 2~4 个学生开始对比')   // 还是 1 人，不出图

        await pick(wrapper, 2, '乙')
        await flushPromises()
        const opt = radarCall()
        expect(opt).toBeDefined()
        expect(opt.radar.indicator.map(i => i.name)).toEqual(['综合', '数学'])
        expect(opt.radar.indicator.every(i => i.max === 100)).toBe(true)
        // 甲：综合 90 + 数学 80（全考全画）；乙：只考综合 → 数学位 null（断点不画 0）
        expect(opt.series[0].data[0].value).toEqual([90, 80])
        expect(opt.series[0].data[1].value).toEqual([90, null])
    })

    it('未考与真实 0 分在数据上分得清：0 照画，没考是 null，表格 "—"', async () => {
        installFetch()
        const wrapper = mount(StudentCompare)
        await flushPromises()

        await pick(wrapper, 1, '丙')      // 丙：什么都没考
        await pick(wrapper, 2, '丁')      // 丁：综合真实 0 分
        await flushPromises()

        const opt = radarCall()
        expect(opt.series[0].data[0].value).toEqual([null, null])  // 丙：全线断点
        expect(opt.series[0].data[1].value).toEqual([0, null])     // 丁：0 是 0，不是断点

        const rows = wrapper.findAll('.cmp-table tbody tr')
        expect(rows[0].text()).toContain('综合')
        expect(rows[0].text()).toContain('0（班内第3）')            // 丁的真实 0 分 + 名次
        expect(rows[0].text()).toContain('—')                      // 丙没考
        expect(rows[1].text()).toContain('数学')
        expect(rows[1].text()).toContain('—')
    })

    it('对照表展示班内排名；换人重新拉取（名单变 = 全量重拉保新鲜）', async () => {
        const calls = installFetch()
        const wrapper = mount(StudentCompare)
        await flushPromises()

        await pick(wrapper, 1, '甲')
        await pick(wrapper, 2, '乙')
        await flushPromises()
        const rows = wrapper.findAll('.cmp-table tbody tr')
        expect(rows[0].text()).toContain('90（班内第2）')           // 甲综合
        expect(rows[0].text()).toContain('90（班内第1）')           // 乙综合（同校同组并列）

        const base = calls.filter(c => c.includes('/scores')).length  // 甲乙各一次 = 2
        await pick(wrapper, 2, '丙')                                  // 乙 → 丙
        await flushPromises()
        const after = calls.filter(c => c.includes('/scores')).length
        expect(after - base).toBe(2)       // 名单变 → 甲丙全部重拉（不搞缓存，每次都新鲜）
        expect(wrapper.text()).not.toContain('90（班内第1）')         // 乙的格子已不在
    })

    it('4 个学生全部并行拉取（选到 4 人时最后一批 = 4 个请求）', async () => {
        const calls = installFetch()
        const wrapper = mount(StudentCompare)
        await flushPromises()

        await pick(wrapper, 1, '甲')
        await pick(wrapper, 2, '乙')
        await flushPromises()
        const base = calls.filter(c => c.includes('/scores')).length  // 2

        await pick(wrapper, 3, '丙')
        await flushPromises()
        expect(calls.filter(c => c.includes('/scores')).length - base).toBe(3)  // 甲乙丙

        await pick(wrapper, 4, '丁')
        await flushPromises()
        expect(calls.filter(c => c.includes('/scores')).length - base).toBe(7)  // +4 人
        expect(radarCall().series[0].data.length).toBe(4)             // 四条线同图
    })

    it('成绩拉取失败：红横幅，不出图不画误导内容', async () => {
        installFetch({ failName: '甲' })
        const wrapper = mount(StudentCompare)
        await flushPromises()

        await pick(wrapper, 1, '甲')
        await pick(wrapper, 2, '乙')
        await flushPromises()

        expect(wrapper.text()).toContain('「甲」的成绩加载失败')
        expect(setOptionMock).not.toHaveBeenCalled()
    })
})
