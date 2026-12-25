// BatchScoreEntry 批量录分工作台测试。
// 覆盖：选班+科拉现况预填（已有分填入、未考留空）/ 只提交有改动的行
// （预填同值不算改动——防"更新 80→80"审计噪音）/ 部分失败红字展示 / 保存后刷新。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import BatchScoreEntry from '../BatchScoreEntry.vue'

const jsonResp = (data, ok = true) => ({ ok, json: async () => data })

const classes = [{ id: 3, name: '三班', count: 2 }]
const subjects = [{ id: 2, name: '数学' }]
const roster = [
    { name: '甲', score: 80, class_rank: 1 },   // 已有分 → 预填
    { name: '乙', score: null, class_rank: null }, // 未考 → 留空
]

function installFetch({ postResult = { total: 2, saved: 2, failed: [] } } = {}) {
    const calls = []
    global.fetch = vi.fn(async (url, opts) => {
        calls.push({ url: String(url), opts })
        if (url === '/api/classes') return jsonResp(classes)
        if (url === '/api/subjects') return jsonResp(subjects)
        if (url.startsWith('/api/scores/batch?')) return jsonResp(roster)
        if (url === '/api/scores/batch' && opts?.method === 'POST') {
            return jsonResp(postResult, postResult.saved > 0 || postResult.failed?.length)
        }
        return jsonResp([])
    })
    return calls
}

beforeEach(() => {})

const classSel = w => w.find('select[aria-label="批量录分班级"]')
const subjectSel = w => w.find('select[aria-label="批量录分科目"]')
// 动态绑定的 option 用 setValue 按值匹配在 happy-dom 里不稳，必须 option.setSelected()
async function pickOption(sel, value) {
    const opt = sel.findAll('option').find(o => o.element.value === value)
    await opt.setSelected()
}
const saveBtn = w => w.find('.save-btn')
const scoreInput = (w, name) => w.find(`input[aria-label="${name} 的分数"]`)

async function mountAndReady() {
    const wrapper = mount(BatchScoreEntry)
    await flushPromises()
    await pickOption(classSel(wrapper), '3')
    await pickOption(subjectSel(wrapper), '2')
    await flushPromises()
    return wrapper
}

describe('BatchScoreEntry 批量录分', () => {
    it('选班+科拉现况：已有分预填，未考留空；未改动时保存按钮禁用', async () => {
        installFetch()
        const wrapper = await mountAndReady()

        expect(wrapper.findAll('.batch-table tbody tr').length).toBe(2)
        expect(scoreInput(wrapper, '甲').element.value).toBe('80')   // 预填已有分
        expect(scoreInput(wrapper, '乙').attributes('placeholder')).toBe('未考')
        expect(saveBtn(wrapper).text()).toContain('0 行')
        expect(saveBtn(wrapper).attributes('disabled')).toBeDefined() // 无改动 → 禁用
    })

    it('只提交有改动的行：同值不重发（防审计噪音），未考行填数 = 新增', async () => {
        const calls = installFetch()
        const wrapper = await mountAndReady()

        await scoreInput(wrapper, '甲').setValue('80')   // 与现况同值
        expect(saveBtn(wrapper).text()).toContain('0 行') // 同值不算改动

        await scoreInput(wrapper, '甲').setValue('85')   // 80 → 85
        await scoreInput(wrapper, '乙').setValue('90')   // 未考 → 填数
        expect(saveBtn(wrapper).text()).toContain('2 行')
        expect(saveBtn(wrapper).attributes('disabled')).toBeUndefined()

        await saveBtn(wrapper).trigger('click')
        await flushPromises()

        const post = calls.find(c => c.url === '/api/scores/batch' && c.opts?.method === 'POST')
        const body = JSON.parse(post.opts.body)
        expect(body.subject_id).toBe(2)
        expect(body.scores).toEqual([{ name: '甲', score: 85 }, { name: '乙', score: 90 }])
        expect(wrapper.text()).toContain('✅ 已保存 2 行')
    })

    it('部分失败：红字展示失败行与原因；成功行数如实显示', async () => {
        installFetch({ postResult: { total: 2, saved: 1, failed: [{ name: '乙', reason: '分数超出 0~100' }] } })
        const wrapper = await mountAndReady()

        await scoreInput(wrapper, '甲').setValue('85')
        await scoreInput(wrapper, '乙').setValue('200')
        await saveBtn(wrapper).trigger('click')
        await flushPromises()

        expect(wrapper.text()).toContain('✅ 已保存 1 行')
        expect(wrapper.text()).toContain('❌ 乙：分数超出 0~100')
    })

    it('保存成功后重拉现况（网格立即反映新分数）', async () => {
        const calls = installFetch()
        const wrapper = await mountAndReady()
        const getsBefore = calls.filter(c => c.url.startsWith('/api/scores/batch?')).length

        await scoreInput(wrapper, '甲').setValue('85')
        await saveBtn(wrapper).trigger('click')
        await flushPromises()

        const getsAfter = calls.filter(c => c.url.startsWith('/api/scores/batch?')).length
        expect(getsAfter).toBe(getsBefore + 1)      // 保存后多了一次 GET
    })
})
