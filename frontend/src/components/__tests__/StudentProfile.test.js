// StudentProfile 卡片（操作中枢）测试。
// 覆盖：概要渲染 / 成绩表行内改分 / 删单科两段式 / 加成绩（只列没分的科目）/
//       转班 / 删学生两段式 / 内嵌 HistoryPanel / 遮罩关闭。
// vi.mock 替换 echarts（happy-dom 无画布，HistoryPanel 内部会动态 import）。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import StudentProfile from '../StudentProfile.vue'

const { initMock, setOptionMock } = vi.hoisted(() => ({
    initMock: vi.fn(),
    setOptionMock: vi.fn(),
}))
vi.mock('echarts', () => ({
    init: initMock.mockImplementation(() => ({ setOption: setOptionMock, dispose: vi.fn() })),
}))

const jsonResp = (data, ok = true) => ({ ok, json: async () => data })

const student = {
    name: '张三', className: '三班', count: 2, avg: 75,
    classId: 3, status: 'pass', statusText: '及格',
}
const scores = [
    { subject_id: 1, subject: '综合', score: 80 },
    { subject_id: 2, subject: '数学', score: 90 },
]
const subjects = [
    { id: 1, name: '综合' },
    { id: 2, name: '数学' },
    { id: 3, name: '物理' },   // 张三还没物理成绩 → 加成绩下拉里应该有
]
const records = [
    { action: '更新', old: 80, new: 90, time: '2026-12-15 10:00', operator: 'admin' },
]
const classes = [{ id: 3, name: '三班' }, { id: 4, name: '四班' }]

beforeEach(() => {
    initMock.mockClear()
    setOptionMock.mockClear()
    global.fetch = vi.fn(async () => jsonResp({ message: 'ok' }))
})

function mountCard(props = {}) {
    return mount(StudentProfile, {
        props: { student, scores, records, classes, subjects, ...props },
    })
}

describe('StudentProfile 卡片（操作中枢）', () => {
    // ---- 渲染 ----
    it('头部概要：门数/平均分从各科成绩算全貌，班级来自列表数据', () => {
        const wrapper = mountCard()
        const summary = wrapper.find('.summary')
        expect(summary.text()).toContain('三班')
        expect(summary.text()).toContain('门数：2 门有成绩')
        expect(summary.text()).toContain('平均分：85.0')   // (80+90)/2
        expect(summary.find('.badge').classes()).toContain('pass')
    })

    it('各科成绩表逐行渲染：真实行有改/删，未考行只显示 0 且只有改', () => {
        const wrapper = mountCard()
        const rows = wrapper.findAll('.score-table tbody tr')
        expect(rows.length).toBe(3)                 // subjects 全集：综合/数学/物理
        expect(rows[0].text()).toContain('综合')
        expect(rows[1].text()).toContain('数学')
        expect(rows[2].text()).toContain('物理')
        expect(rows[2].text()).toContain('0')       // 未考显示 0
        const pendingButtons = rows[2].findAll('.mini-btn').map(b => b.text())
        expect(pendingButtons).toEqual(['改'])      // 未考行没有删（数据库没行）
    })

    it('无成绩时：全部科目显示 0 行 + 门数 0 + 平均分暂无', () => {
        const wrapper = mountCard({ scores: [] })
        expect(wrapper.find('.summary').text()).toContain('门数：0 门有成绩')
        expect(wrapper.find('.summary').text()).toContain('平均分：暂无')
        const rows = wrapper.findAll('.score-table tbody tr')
        expect(rows.length).toBe(3)                 // 三科都是 0 行
        expect(rows.every(r => r.text().includes('0'))).toBe(true)
    })

    // ---- 防连点（busy 锁） ----
    it('加成绩防连点：请求飞行中按钮禁用 + 方法入口守卫，重复点击只发一发', async () => {
        let resolvePost
        global.fetch = vi.fn((url, opts) => {
            if (url === '/api/scores' && opts?.method === 'POST') {
                // 挂起的 Promise：手动放行，模拟慢网络里的"飞行中"窗口
                return new Promise(r => { resolvePost = () => r(jsonResp({ message: 'ok' })) })
            }
            return Promise.resolve(jsonResp({ message: 'ok' }))
        })
        const wrapper = mountCard()
        await flushPromises()
        await wrapper.find('.add-row select').setValue('3')              // 选物理
        await wrapper.find('.add-row input[placeholder="0~100"]').setValue('77')
        const btn = wrapper.findAll('.add-row button').find(b => b.text() === '加成绩')

        await btn.trigger('click')                                        // 第一发：飞行中
        expect(wrapper.vm.busy).toBe(true)
        expect(btn.attributes('disabled')).toBeDefined()                  // 按钮禁用
        await btn.trigger('click')                                        // 连点第二下
        await flushPromises()
        // 只发了一发 POST（入口守卫 + disabled 双保险）
        expect(global.fetch.mock.calls.filter(c => c[0] === '/api/scores').length).toBe(1)

        resolvePost()                                                     // 请求落地
        await flushPromises()
        expect(wrapper.vm.busy).toBe(false)                               // 解锁，可继续录分
    })

    it('加成绩下拉只列还没分的科目（综合/数学有分了，只剩物理）', () => {
        const wrapper = mountCard()
        const opts = wrapper.find('.add-row select').findAll('option')
            .map(o => o.text()).filter(t => t !== '选择科目')
        expect(opts).toEqual(['物理'])
    })

    // ---- 名次走势 ----
    it('名次走势：默认折叠零请求；点开默认综合科画折线，切科目带 subject_id，空记录显示提示', async () => {
        const calls = []
        global.fetch = vi.fn(async (url) => {
            calls.push(String(url))
            const u = String(url)
            if (u.includes('/rank-trend')) {
                return jsonResp({
                    subject: u.includes('subject_id=2') ? '数学' : '综合',
                    // 数学科没记录 → 空数组走提示分支
                    points: u.includes('subject_id=2') ? [] : [
                        { time: '2026-12-20T10:00:00', score: 90, rank: 1 },
                    ],
                })
            }
            return jsonResp({ message: 'ok' })
        })
        const wrapper = mountCard()
        await flushPromises()
        // 折叠时零请求（卡片打开只发原有的 3 类请求，走势懒加载）
        expect(calls.filter(c => c.includes('/rank-trend')).length).toBe(0)

        await wrapper.find('.trend-toggle').trigger('click')   // 展开
        await flushPromises()
        // 默认综合科（subjects 里找名字），请求带 subject_id=1
        expect(calls.some(c => c.includes('/rank-trend?subject_id=1'))).toBe(true)
        expect(wrapper.vm.trendEmpty).toBe(false)
        expect(setOptionMock).toHaveBeenCalled()            // 折线真画了

        await wrapper.find('.trend-row select').setValue('2')   // 切到数学
        await flushPromises()
        expect(calls.some(c => c.includes('/rank-trend?subject_id=2'))).toBe(true)
        expect(wrapper.vm.trendEmpty).toBe(true)            // 没记录 → 显示"还没有名次记录"
        expect(wrapper.text()).toContain('该科还没有名次记录')
    })

    // ---- 改分 ----
    it('行内改分：点改出现输入框并预填，保存发 PUT 带 subject_id，发 changed', async () => {
        const wrapper = mountCard()
        const row = wrapper.findAll('.score-table tbody tr')[1]  // 数学行
        await row.findAll('.mini-btn')[0].trigger('click')       // 点"改"

        const input = row.find('.edit-input')
        expect(input.element.value).toBe('90')                   // 预填旧分
        await input.setValue('95')
        await row.findAll('button').find(b => b.text() === '保存').trigger('click')
        await flushPromises()

        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe('/api/scores/' + encodeURIComponent('张三'))
        expect(opts.method).toBe('PUT')
        expect(JSON.parse(opts.body)).toEqual({ score: 95, subject_id: 2 })
        expect(wrapper.emitted('changed')).toBeTruthy()
    })

    it('改分非法值：就地报错，不发请求', async () => {
        const wrapper = mountCard()
        const row = wrapper.findAll('.score-table tbody tr')[0]
        await row.findAll('.mini-btn')[0].trigger('click')
        await row.find('.edit-input').setValue('999')
        await row.findAll('button').find(b => b.text() === '保存').trigger('click')
        await flushPromises()

        expect(wrapper.text()).toContain('0~100')
        expect(global.fetch).not.toHaveBeenCalled()
    })

    // ---- 删单科（两段式） ----
    it('删单科：第一点只变"确认删除？"，第二点才发 DELETE 并发 changed', async () => {
        const wrapper = mountCard()
        const row = wrapper.findAll('.score-table tbody tr')[0]
        await row.findAll('.mini-btn')[1].trigger('click')       // 点"删"（进入确认态）
        expect(row.text()).toContain('确认删除？')
        expect(global.fetch).not.toHaveBeenCalled()

        await row.findAll('button').find(b => b.text() === '确认删除？').trigger('click')
        await flushPromises()

        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe(`/api/scores/${encodeURIComponent('张三')}/1`)
        expect(opts.method).toBe('DELETE')
        expect(wrapper.emitted('changed')).toBeTruthy()
    })

    // ---- 加成绩 ----
    it('加成绩：POST 带 name/score/subject_id，发 changed，表单复位', async () => {
        const wrapper = mountCard()
        await wrapper.find('.add-row select').findAll('option')[1].setSelected()  // 物理
        await wrapper.find('.add-row .edit-input').setValue('70')
        await wrapper.find('.add-row button').trigger('click')
        await flushPromises()

        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe('/api/scores')
        expect(opts.method).toBe('POST')
        expect(JSON.parse(opts.body)).toEqual({ name: '张三', score: 70, subject_id: 3 })
        expect(wrapper.emitted('changed')).toBeTruthy()
        expect(wrapper.vm.addVal).toBe('')                       // 表单复位
    })

    // ---- 卡片内一键加新科目 ----
    it('点"＋新科目"切换到名字输入框，"←选已有"切回下拉', async () => {
        const wrapper = mountCard()
        expect(wrapper.find('.add-row select').exists()).toBe(true)

        await wrapper.findAll('button').find(b => b.text() === '＋新科目').trigger('click')
        expect(wrapper.find('.add-row select').exists()).toBe(false)
        expect(wrapper.find('.new-name-input').exists()).toBe(true)

        await wrapper.findAll('button').find(b => b.text() === '←选已有').trigger('click')
        expect(wrapper.find('.add-row select').exists()).toBe(true)
        expect(wrapper.find('.new-name-input').exists()).toBe(false)
    })

    it('new 模式两连发：先 POST /api/subjects 建科目，再 POST /api/scores 带返回的 id', async () => {
        global.fetch = vi.fn(async (url, opts = {}) => {
            if (url === '/api/subjects' && opts.method === 'POST')
                return jsonResp({ message: '已创建科目：化学', id: 9 })
            return jsonResp({ message: 'ok' })
        })
        const wrapper = mountCard()
        await wrapper.findAll('button').find(b => b.text() === '＋新科目').trigger('click')
        await wrapper.find('.new-name-input').setValue('化学')
        await wrapper.findAll('.add-row input')[1].setValue('88')   // 分数框（第 2 个 input）
        await wrapper.findAll('button').find(b => b.text() === '加成绩').trigger('click')
        await flushPromises()

        expect(global.fetch.mock.calls.length).toBe(2)
        const [u1, o1] = global.fetch.mock.calls[0]
        expect(u1).toBe('/api/subjects')
        expect(o1.method).toBe('POST')
        expect(JSON.parse(o1.body)).toEqual({ name: '化学' })
        const [u2, o2] = global.fetch.mock.calls[1]
        expect(u2).toBe('/api/scores')
        expect(o2.method).toBe('POST')
        expect(JSON.parse(o2.body)).toEqual({ name: '张三', score: 88, subject_id: 9 })
        expect(wrapper.emitted('changed')).toBeTruthy()
        expect(wrapper.vm.addMode).toBe('pick')   // 完成后自动切回下拉模式
    })

    it('重名 409：查科目清单复用已有 id，照常加成绩', async () => {
        global.fetch = vi.fn(async (url, opts = {}) => {
            if (url === '/api/subjects' && opts.method === 'POST')
                return { ok: false, status: 409, json: async () => ({ error: '科目 物理 已存在' }) }
            if (url === '/api/subjects')            // GET 清单（复用路径）
                return jsonResp([{ id: 1, name: '综合' }, { id: 3, name: '物理' }])
            return jsonResp({ message: 'ok' })
        })
        const wrapper = mountCard()
        await wrapper.findAll('button').find(b => b.text() === '＋新科目').trigger('click')
        await wrapper.find('.new-name-input').setValue('物理')
        await wrapper.findAll('.add-row input')[1].setValue('77')
        await wrapper.findAll('button').find(b => b.text() === '加成绩').trigger('click')
        await flushPromises()

        expect(global.fetch.mock.calls.length).toBe(3)   // 建(409) + 查清单 + 加成绩
        const [u3, o3] = global.fetch.mock.calls[2]
        expect(u3).toBe('/api/scores')
        expect(JSON.parse(o3.body)).toEqual({ name: '张三', score: 77, subject_id: 3 })
        expect(wrapper.emitted('changed')).toBeTruthy()
    })

    // ---- 未考行直接改（初始 0 显示层） ----
    it('未考行点改：POST 新建真实成绩行（不是 PUT），发 changed', async () => {
        const wrapper = mountCard()
        const row = wrapper.findAll('.score-table tbody tr')[2]  // 物理（未考 0 行）
        await row.findAll('.mini-btn')[0].trigger('click')       // 点"改"

        const input = row.find('.edit-input')
        expect(input.element.value).toBe('0')                    // 预填 0
        await input.setValue('88')
        await row.findAll('button').find(b => b.text() === '保存').trigger('click')
        await flushPromises()

        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe('/api/scores')                          // POST 新建，不是 PUT
        expect(opts.method).toBe('POST')
        expect(JSON.parse(opts.body)).toEqual({ name: '张三', score: 88, subject_id: 3 })
        expect(wrapper.emitted('changed')).toBeTruthy()
    })

    // ---- 保存成功提示 ----
    it('改分保存成功：显示绿色成功气泡，2.5 秒后自动消失', async () => {
        vi.useFakeTimers()
        const wrapper = mountCard()
        const row = wrapper.findAll('.score-table tbody tr')[1]  // 数学行
        await row.findAll('.mini-btn')[0].trigger('click')
        await row.find('.edit-input').setValue('95')
        await row.findAll('button').find(b => b.text() === '保存').trigger('click')
        await vi.advanceTimersByTimeAsync(0)                      // 让 promise 微任务落地

        expect(wrapper.text()).toContain('成绩已保存：数学 95 分')

        await vi.advanceTimersByTimeAsync(2500)                   // 快进 2.5 秒
        expect(wrapper.text()).not.toContain('成绩已保存')
        vi.useRealTimers()
    })

    // ---- 数据加载失败韧性 ----
    it('loadFailed=true：显示加载失败横幅，不渲染任何成绩行（不用 0 冒充数据）', () => {
        const wrapper = mountCard({ loadFailed: true })
        expect(wrapper.text()).toContain('成绩数据加载失败')
        expect(wrapper.findAll('.score-table tbody tr').length).toBe(0)
        expect(wrapper.find('.load-failed').exists()).toBe(true)
    })

    // ---- 班内排名徽章 ----
    it('真实行带 class_rank 时显示"班内第N"徽章，未考行/无名次不显示', () => {
        const scored = [
            { subject_id: 1, subject: '综合', score: 80, class_rank: 1 },
            { subject_id: 2, subject: '数学', score: 90 },   // 无名次（如未分班旧数据）
        ]
        const wrapper = mountCard({ scores: scored })
        const rows = wrapper.findAll('.score-table tbody tr')
        expect(rows[0].text()).toContain('班内第1')
        expect(rows[1].text()).not.toContain('班内第')
    })

    // ---- 名次一览（前端聚合） ----
    it('名次一览：参赛科数/冠军数/最好最差计算正确，无名次时隐藏', () => {
        const scored = [
            { subject_id: 1, subject: '综合', score: 80, class_rank: 1 },
            { subject_id: 2, subject: '数学', score: 90, class_rank: 3 },
            { subject_id: 3, subject: '物理', score: 60, class_rank: 5 },
        ]
        const wrapper = mountCard({ scores: scored })
        expect(wrapper.find('.rank-summary').text()).toContain('参赛 3 科')
        expect(wrapper.find('.rank-summary').text()).toContain('冠军×1')
        expect(wrapper.find('.rank-summary').text()).toContain('最好第1')
        expect(wrapper.find('.rank-summary').text()).toContain('最差第5')

        const none = mountCard({ scores: [] })          // 全是未考 0 行 → 无名次 → 隐藏
        expect(none.find('.rank-summary').exists()).toBe(false)
    })

    // ---- 转班 ----
    it('转班：概要里点转班出下拉，选四班确认后发 PUT，发 changed', async () => {
        const wrapper = mountCard()
        await wrapper.findAll('.mini-btn')[0].trigger('click')   // 概要里的"转班"
        expect(wrapper.find('.summary .inline-select').exists()).toBe(true)

        // 选"四班"（下拉第 2 个 option：0=未分班, 1=三班, 2=四班）
        await wrapper.find('.summary .inline-select').findAll('option')[2].setSelected()
        await wrapper.findAll('button').find(b => b.text() === '确认').trigger('click')
        await flushPromises()

        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe(`/api/students/${encodeURIComponent('张三')}/class`)
        expect(opts.method).toBe('PUT')
        expect(JSON.parse(opts.body)).toEqual({ class_id: 4 })
        expect(wrapper.emitted('changed')).toBeTruthy()
    })

    // ---- 删学生（两段式，进回收站） ----
    it('删学生：两段式确认后 DELETE 学生，发 changed + close', async () => {
        const wrapper = mountCard()
        await wrapper.find('.del-student-row .del-text').trigger('click')  // 第一点
        expect(wrapper.text()).toContain('移入回收站')
        expect(global.fetch).not.toHaveBeenCalled()

        await wrapper.findAll('button').find(b => b.text() === '确认移入').trigger('click')
        await flushPromises()

        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe(`/api/students/${encodeURIComponent('张三')}`)
        expect(opts.method).toBe('DELETE')
        expect(wrapper.emitted('changed')).toBeTruthy()
        expect(wrapper.emitted('close')).toBeTruthy()            // 人走了卡片关
    })

    // ---- 历史 + 关闭 ----
    it('内嵌 HistoryPanel：复用历史渲染而不是重复造轮子', () => {
        const wrapper = mountCard()
        expect(wrapper.text()).toContain('张三 的成绩变更历史')
        expect(wrapper.text()).toContain('更新')
        expect(wrapper.text()).toContain('admin')
    })

    it('点遮罩关闭：广播 close 事件', async () => {
        const wrapper = mountCard()
        await wrapper.find('.profile-mask').trigger('click')
        expect(wrapper.emitted('close')).toBeTruthy()
    })
})
