// App.vue 编排层测试（前端测试最后一关）。
// 新技能一：fetch 分诊台 —— 一个 mock 按 URL 分发不同假响应，还能记录每次调用。
// 新技能二：fake timers —— 把 300ms 防抖的"等待"快进，测试不用真等半秒。
//
// App.vue 调三类接口：
//   GET /api/students?page=&per_page=&q=  → 信封 {students,total,page,per_page,total_pages}
//   GET /api/trash                        → 数组
//   GET /api/history/xxx                  → 数组（本文件用不到）

import { describe, it, expect, vi, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import App from '../../App.vue'

// 替换 echarts（与 ChartPanel.test.js 同款）：jsdom 没有可绘图的 canvas，
// 真 echarts 会每帧报 clearRect 错误；App 内含 ChartPanel，必须同样替换。
const { initMock, setOptionMock } = vi.hoisted(() => ({
    initMock: vi.fn(),
    setOptionMock: vi.fn(),
}))
vi.mock('echarts', () => ({
    init: initMock.mockImplementation(() => ({ setOption: setOptionMock, dispose: vi.fn() })),
}))

// ---- 工具：造假响应和假信封 ----
const jsonResp = data => ({ ok: true, json: async () => data })
const mkEnvelope = (students, total, totalPages) => ({
    students, total, page: 1, per_page: 5, total_pages: totalPages,
})
const fakeRow = name => ({ name, count: 1, avg: 88, status: 'pass', statusText: '及格' })

// 分诊台：按 URL 前缀返回对应假数据；calls 记录全部请求供断言
// ChartPanel 挂载在 App 内，它的两个请求也要供给：
//   GET /api/stats/distribution      → {bands:[{label,count}]}
//   GET /api/students?per_page=1000  → {students:[{name,avg}]}（必须排在通用 students 路由前面，否则会偷吃翻页测试的信封）
function installFetchMock({ pages, trash = [] }) {
    const calls = []
    global.fetch = vi.fn(async (url) => {
        calls.push(String(url))
        const u = String(url)
        if (u.includes('per_page=1000')) {
            return jsonResp({ students: [{ name: '图表甲', avg: 90 }, { name: '图表乙', avg: null }] })
        }
        if (u === '/api/stats/distribution') {
            return jsonResp({ bands: [{ label: '优秀', count: 2 }] })
        }
        if (u.startsWith('/api/students?')) {
            return jsonResp(pages.length > 1 ? pages.shift() : pages[0])
        }
        if (u === '/api/trash') return jsonResp(trash)
        if (u === '/api/subjects') return jsonResp([{ id: 2, name: '数学', count: 1 }])
        if (u === '/api/classes') return jsonResp([{ id: 3, name: '三班', count: 1 }])
        if (u.startsWith('/api/rank')) {
            return jsonResp([{ name: '张三', rank: 1 }, { name: '李四', rank: 2 }])
        }
        return jsonResp([])
    })
    return calls
}

afterEach(() => {
    vi.useRealTimers()  // 防抖用例开了假时钟，必须还原，否则污染其他用例
})

describe('App.vue 编排层', () => {
    // ---- 初始加载 ----
    it('挂载后拉取信封：列表、页码、禁用状态全部正确', async () => {
        installFetchMock({
            pages: [mkEnvelope([fakeRow('张三'), fakeRow('李四')], 6, 2)],
        })
        const wrapper = mount(App)
        await vi.waitFor(() => expect(wrapper.text()).toContain('第 1 / 2 页 · 共 6 人'))

        expect(wrapper.findAll('tbody tr').length).toBe(2)       // 5 人一页，只给了 2 行
        const pagerBtns = wrapper.findAll('.pager button')
        expect(pagerBtns[0].attributes('disabled')).toBeDefined()  // 第 1 页：上一页禁用
        expect(pagerBtns[1].attributes('disabled')).toBeUndefined() // 下一页可用
    })

    // ---- 翻页 ----
    it('点下一页：请求带 page=2，页码更新，按钮禁用状态反转', async () => {
        const calls = installFetchMock({
            pages: [
                mkEnvelope([fakeRow('张三')], 6, 2),
                mkEnvelope([fakeRow('王五')], 6, 2),
            ],
        })
        const wrapper = mount(App)
        await vi.waitFor(() => expect(wrapper.text()).toContain('第 1 / 2 页'))

        await wrapper.findAll('.pager button')[1].trigger('click')
        await vi.waitFor(() => expect(wrapper.text()).toContain('第 2 / 2 页'))

        const studentsCall = calls.filter(c => c.includes('/api/students?')).pop()
        expect(studentsCall).toContain('page=2')
        expect(wrapper.findAll('.pager button')[0].attributes('disabled')).toBeUndefined() // 上一页解锁
        expect(wrapper.findAll('.pager button')[1].attributes('disabled')).toBeDefined()   // 下一页禁用
    })

    // ---- 边界自动纠正：页码超出总页数时回头 ----
    it('当前页超出总页数：自动退回最后一页重新拉取', async () => {
        const calls = installFetchMock({
            pages: [
                mkEnvelope([], 0, 1),  // 第一次拉取：空库，只有 1 页（但组件当前认为自己在第 2 页）
            ],
        })
        const wrapper = mount(App)
        // 等初始加载真正落地：不能用文字判断（分页控件初始就显示"第 1 / 1 页"，会提前放行）
        await vi.waitFor(() => expect(wrapper.vm.loading).toBe(false))

        // 数一下挂载已经发了几次学生请求，之后只看"新增量"
        const studentsAt = () => calls.filter(c => c.includes('/api/students?'))
        const base = studentsAt().length

        wrapper.vm.page = 2                    // 模拟"删光了第 2 页内容后还停在第 2 页"
        await wrapper.vm.refresh()
        await flushPromises()

        expect(wrapper.vm.page).toBe(1)        // 自动退回有效页
        const added = studentsAt().slice(base)
        expect(added.length).toBe(2)           // 超界拉取 1 次 + 纠正后重拉 1 次
        expect(added[added.length - 1]).toContain('page=1')
    })

    // ---- 防抖搜索 ----
    it('搜索防抖：输入后立刻不发请求，300ms 停顿后才带 q 参数搜索', async () => {
        vi.useFakeTimers()  // 从这里开始，时钟由测试掌控
        const calls = installFetchMock({
            pages: [
                mkEnvelope([fakeRow('张三')], 6, 2),
                mkEnvelope([fakeRow('王五')], 1, 1),
            ],
        })
        const wrapper = mount(App)
        await vi.advanceTimersByTimeAsync(0)   // 让 mounted 的初始拉取落地
        await flushPromises()
        const baseCount = calls.length

        await wrapper.find('.search').setValue('王')   // 模拟用户打字
        expect(calls.length).toBe(baseCount)           // 关键断言：此刻还没搜索！
        expect(calls.join()).not.toContain('q=')

        await vi.advanceTimersByTimeAsync(299)         // 差 1ms 到期
        expect(calls.length).toBe(baseCount)           // 仍然没搜

        await vi.advanceTimersByTimeAsync(1)           // 满 300ms
        await flushPromises()
        // URLSearchParams 会把中文编码成 %E7%8E%8B，断言前先解码还原
        const qCalls = calls.map(decodeURIComponent).filter(c => c.includes('q=王'))
        expect(qCalls.length).toBe(1)                  // 恰好搜了一次
        expect(qCalls[0]).toContain('page=1')          // 新搜索从第 1 页开始
    })

    // ---- 排序 ----
    it('排序下拉：变更后请求带 sort/order 并回第 1 页', async () => {
        const calls = installFetchMock({ pages: [mkEnvelope([fakeRow('张三')], 6, 2)] })
        const wrapper = mount(App)
        await vi.waitFor(() => expect(wrapper.vm.loading).toBe(false))
        const base = calls.length

        await wrapper.find('.sort-select').setValue('avg-desc')
        await flushPromises()

        const added = calls.slice(base).filter(c => c.includes('/api/students?'))
        expect(added.length).toBe(1)
        expect(added[0]).toContain('sort=avg')
        expect(added[0]).toContain('order=desc')
        expect(added[0]).toContain('page=1')
    })

    // ---- 排名列编排：App 拉 /api/rank 转 {姓名: 名次} 喂给列表 ----
    it('排名：随列表一起拉 /api/rank，切科目时带 subject_id 同口径', async () => {
        const calls = installFetchMock({ pages: [mkEnvelope([fakeRow('张三'), fakeRow('李四')], 2, 1)] })
        const wrapper = mount(App)
        await vi.waitFor(() => expect(wrapper.vm.ranks).toEqual({ 张三: 1, 李四: 2 }))
        expect(wrapper.text()).toContain('排名')          // 列头有了
        expect(wrapper.findAll('tbody tr')[0].text()).toContain('1')  // 张三显示名次

        // 切科目维度：排名请求要带同一个 subject_id（口径一致）
        await wrapper.find('.subject-filter').setValue('2')
        await vi.waitFor(() => {
            const rankCalls = calls.filter(c => c.startsWith('/api/rank'))
            expect(rankCalls.some(c => c.includes('subject_id=2'))).toBe(true)
        })
    })

    it('班内排名：班级筛选联动 rank 请求带 class_id，列头变"三班·排名"', async () => {
        const calls = installFetchMock({ pages: [mkEnvelope([fakeRow('张三')], 1, 1)] })
        const wrapper = mount(App)
        await vi.waitFor(() => expect(wrapper.vm.loading).toBe(false))

        await wrapper.find('.class-filter').setValue('3')
        await vi.waitFor(() => {
            const rankCalls = calls.filter(c => c.startsWith('/api/rank'))
            expect(rankCalls.some(c => c.includes('class_id=3'))).toBe(true)
        })
        expect(wrapper.vm.currentClassName).toBe('三班')
        expect(wrapper.text()).toContain('三班·排名')
    })

    // ---- 导出范围下拉：选谁导谁（PR #50 契约的前端入口） ----
    it('导出范围：默认老链接；选班/未分班后 href 带 class_id；选回全部恢复老链接', async () => {
        installFetchMock({ pages: [mkEnvelope([fakeRow('张三')], 1, 1)] })
        const wrapper = mount(App)
        await vi.waitFor(() => expect(wrapper.vm.loading).toBe(false))

        const href = () => wrapper.find('.export-btn').attributes('href')
        expect(href()).toBe('/api/export')                     // 默认：老链接原样

        await wrapper.find('.export-class').setValue('3')      // 选"三班"
        expect(href()).toBe('/api/export?class_id=3')

        await wrapper.find('.export-class').setValue('0')      // 未分班
        expect(href()).toBe('/api/export?class_id=0')

        await wrapper.find('.export-class').setValue('')       // 回到全部
        expect(href()).toBe('/api/export')
    })

    // ---- 导出科目下拉：该科专版报告（与范围下拉正交叠加） ----
    it('导出科目：默认老链接；选科后 href 带 subject_id；与班筛叠加', async () => {
        installFetchMock({ pages: [mkEnvelope([fakeRow('张三')], 1, 1)] })
        const wrapper = mount(App)
        await vi.waitFor(() => expect(wrapper.vm.loading).toBe(false))

        const href = () => wrapper.find('.export-btn').attributes('href')
        expect(href()).toBe('/api/export')                     // 默认：老链接原样

        // 动态绑定的 option 用 setValue 按值匹配在 happy-dom 里不稳，必须 setSelected()
        const mathOpt = wrapper.findAll('.export-subject option')
            .find(o => o.text() === '数学')
        await mathOpt.setSelected()                            // 选"数学"（mock 里 id=2）
        expect(href()).toBe('/api/export?subject_id=2')

        await wrapper.find('.export-class').setValue('3')      // 与班筛叠加
        expect(href()).toBe('/api/export?class_id=3&subject_id=2')

        const allOpt = wrapper.findAll('.export-subject option')
            .find(o => o.text() === '全部科目')
        await allOpt.setSelected()                             // 回到全部科目（value=""）
        expect(href()).toBe('/api/export?class_id=3')
    })

    // ---- 学生卡片操作中枢：点姓名开卡片，成绩+历史并行拉取 ----
    it('点姓名打开学生卡片：并行请求各科成绩和变更历史', async () => {
        installFetchMock({ pages: [mkEnvelope([fakeRow('张三')], 1, 1)] })
        const wrapper = mount(App)
        await vi.waitFor(() => expect(wrapper.vm.loading).toBe(false))

        const calls = []
        global.fetch = vi.fn(async (url) => {
            calls.push(String(url))
            const u = String(url)
            if (u.endsWith('/scores')) {
                return jsonResp([{ subject_id: 1, subject: '综合', score: 95 }])
            }
            if (u.startsWith('/api/history/')) {
                return jsonResp([{ action: '更新', old: 88, new: 95, time: '2026-12-14', operator: 'admin' }])
            }
            return jsonResp([])
        })

        await wrapper.find('.name-link').trigger('click')
        await flushPromises()

        // 两个接口各恰好请求一次（并行编排，不是先后串行触发的重复请求）
        expect(calls.filter(c => c.endsWith('/scores')).length).toBe(1)
        expect(calls.filter(c => c.includes('/api/history/')).length).toBe(1)
        // 弹窗渲染：头部概要 + 各科成绩
        expect(wrapper.text()).toContain('张三 的档案')
        expect(wrapper.text()).toContain('综合')
        expect(wrapper.vm.profileName).toBe('张三')
    })

    it('档案弹窗关闭：close 事件复位 profileName', async () => {
        installFetchMock({ pages: [mkEnvelope([fakeRow('张三')], 1, 1)] })
        const wrapper = mount(App)
        await vi.waitFor(() => expect(wrapper.vm.loading).toBe(false))
        global.fetch = vi.fn(async () => jsonResp([]))

        await wrapper.find('.name-link').trigger('click')
        await flushPromises()
        expect(wrapper.vm.profileName).toBe('张三')

        await wrapper.find('.profile-mask').trigger('click')
        expect(wrapper.vm.profileName).toBe(null)
    })
})
