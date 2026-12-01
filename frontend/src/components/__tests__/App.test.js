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

// ---- 工具：造假响应和假信封 ----
const jsonResp = data => ({ ok: true, json: async () => data })
const mkEnvelope = (students, total, totalPages) => ({
    students, total, page: 1, per_page: 5, total_pages: totalPages,
})
const fakeRow = name => ({ name, count: 1, avg: 88, status: 'pass', statusText: '及格' })

// 分诊台：按 URL 前缀返回对应假数据；calls 记录全部请求供断言
function installFetchMock({ pages, trash = [] }) {
    const calls = []
    global.fetch = vi.fn(async (url) => {
        calls.push(String(url))
        const u = String(url)
        if (u.startsWith('/api/students?')) {
            return jsonResp(pages.length > 1 ? pages.shift() : pages[0])
        }
        if (u === '/api/trash') return jsonResp(trash)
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
        await vi.waitFor(() => expect(wrapper.text()).toContain('第 1 / 1 页'))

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
})
