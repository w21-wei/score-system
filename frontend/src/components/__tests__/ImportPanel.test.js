// ImportPanel 组件测试：mock fetch 分诊台，伪造 File 对象和 change 事件。
// 覆盖：成功报告 + changed 事件 / 失败清单渲染 / 文件级错误 / 换文件清旧报告。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ImportPanel from '../ImportPanel.vue'

const jsonResp = (data, ok = true) => ({ ok, json: async () => data })

const successReport = { total: 2, inserted: 2, updated: 0, classesCreated: 1, failed: [] }
const failedReport = {
    total: 4, inserted: 1, updated: 0,
    failed: [
        { row: 3, name: '', reason: '姓名为空' },
        { row: 4, name: '小数生', reason: '分数不是数字' },
    ],
}

beforeEach(() => {
    global.fetch = vi.fn(async () => jsonResp(successReport))
})

// 直接给组件塞文件并触发导入（绕开 jsdom 里难以模拟的文件选择对话框）
// ok=false 用于模拟后端拒绝（如非 xlsx），让组件走 error 分支
async function importWith(wrapper, report, ok = true) {
    global.fetch = vi.fn(async () => jsonResp(report, ok))
    wrapper.vm.file = new File(['fake'], 'test.xlsx')
    await wrapper.vm.doImport()
    await flushPromises()
}

describe('ImportPanel 组件', () => {
    it('成功导入：POST /api/import、展示报告、发 changed 事件', async () => {
        const wrapper = mount(ImportPanel)
        await importWith(wrapper, successReport)

        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe('/api/import')
        expect(opts.method).toBe('POST')
        expect(opts.body.get('file')).toBeTruthy()   // FormData 里确实装了文件
        expect(wrapper.text()).toContain('新增 2')
        expect(wrapper.text()).toContain('新建班级 1')   // classesCreated 字段进报告
        expect(wrapper.emitted('changed')).toBeTruthy()  // 父组件收到了刷新通知
        expect(wrapper.vm.importing).toBe(false)     // finally 解锁按钮
    })

    it('失败清单：表格逐行显示行号、姓名、原因', async () => {
        const wrapper = mount(ImportPanel)
        await importWith(wrapper, failedReport)

        expect(wrapper.text()).toContain('失败 2')
        const rows = wrapper.findAll('tbody tr')
        expect(rows.length).toBe(2)
        expect(rows[0].text()).toContain('姓名为空')
        expect(rows[1].text()).toContain('小数生')
    })

    it('文件级错误（非 xlsx）：显示 error，不发 changed', async () => {
        const wrapper = mount(ImportPanel)
        await importWith(wrapper, { error: '仅支持 .xlsx 文件' }, false)

        expect(wrapper.text()).toContain('仅支持 .xlsx 文件')
        expect(wrapper.emitted('changed')).toBeFalsy()
    })

    it('换文件：旧报告作废（防止新旧结果混淆）', async () => {
        const wrapper = mount(ImportPanel)
        await importWith(wrapper, successReport)
        expect(wrapper.vm.result).toBeTruthy()

        wrapper.vm.onFileChange({ target: { files: [new File(['x'], 'b.xlsx')] } })
        expect(wrapper.vm.result).toBeNull()
    })

    // ---- 科目前端收官：提示文案 + 新建科目计数 ----
    it('提示文案说明科目列与成绩明细回导', () => {
        const wrapper = mount(ImportPanel)
        expect(wrapper.text()).toContain('科目')
        expect(wrapper.text()).toContain('自动创建')
        expect(wrapper.text()).toContain('成绩明细')
    })

    it('报告展示新建科目数（subjectsCreated）', async () => {
        const wrapper = mount(ImportPanel)
        await importWith(wrapper, { total: 2, inserted: 2, updated: 0, classesCreated: 0, subjectsCreated: 3, failed: [] })
        expect(wrapper.text()).toContain('新建科目 3')
    })
})
