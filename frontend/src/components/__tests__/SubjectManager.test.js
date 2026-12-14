// SubjectManager 组件测试：与 ClassManager 同款 mock fetch 分诊台。
// 覆盖：建科目成功 / 重名报错就地显示 / 两段式确认删科目 / 默认科目"综合"禁删 / 409 错误就地显示。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import SubjectManager from '../SubjectManager.vue'

const jsonResp = (data, ok = true, status = ok ? 200 : 400) => ({ ok, status, json: async () => data })

beforeEach(() => {
    global.fetch = vi.fn(async () => jsonResp({ message: '已创建科目', id: 1 }))
})

describe('SubjectManager 组件', () => {
    it('建科目成功：POST /api/subjects 带名称，清空输入框，发 changed', async () => {
        const wrapper = mount(SubjectManager, { props: { subjects: [] } })
        await wrapper.find('input').setValue('物理')
        await wrapper.findAll('button')[0].trigger('click')
        await flushPromises()

        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe('/api/subjects')
        expect(JSON.parse(opts.body)).toEqual({ name: '物理' })
        expect(wrapper.vm.newName).toBe('')
        expect(wrapper.emitted('changed')).toBeTruthy()
    })

    it('重名 409：错误就地显示，不发 changed，输入保留', async () => {
        global.fetch = vi.fn(async () => jsonResp({ error: '科目 物理 已存在' }, false))
        const wrapper = mount(SubjectManager, { props: { subjects: [] } })
        await wrapper.find('input').setValue('物理')
        await wrapper.findAll('button')[0].trigger('click')
        await flushPromises()

        expect(wrapper.text()).toContain('科目 物理 已存在')
        expect(wrapper.emitted('changed')).toBeFalsy()
        expect(wrapper.vm.newName).toBe('物理')
    })

    it('删空科目：两段式确认——第一点只变文案，第二点才发 DELETE', async () => {
        const wrapper = mount(SubjectManager, {
            props: { subjects: [{ id: 7, name: '体育', count: 0 }] },
        })
        const del = wrapper.find('.del')
        await del.trigger('click')                        // 第一次：只进入确认态
        expect(del.text()).toBe('确认删除？')
        expect(global.fetch).not.toHaveBeenCalled()

        await del.trigger('click')                        // 第二次：真删
        await flushPromises()
        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe('/api/subjects/7')
        expect(opts.method).toBe('DELETE')
        expect(wrapper.emitted('changed')).toBeTruthy()
    })

    it('默认科目"综合"：删除按钮禁用且带原因提示', () => {
        const wrapper = mount(SubjectManager, {
            props: { subjects: [{ id: 1, name: '综合', count: 5 }] },
        })
        const del = wrapper.find('.del')
        expect(del.attributes('disabled')).toBeDefined()
        expect(del.attributes('title')).toContain('不允许删除')
    })

    it('后端 409 拒删（还有成绩）：错误就地显示，不发 changed', async () => {
        global.fetch = vi.fn(async () => jsonResp({ error: '该科目下还有 3 条成绩，先删成绩再删科目' }, false))
        const wrapper = mount(SubjectManager, {
            props: { subjects: [{ id: 2, name: '数学', count: 3 }] },
        })
        const del = wrapper.find('.del')
        await del.trigger('click')
        await del.trigger('click')
        await flushPromises()

        expect(wrapper.text()).toContain('该科目下还有 3 条成绩')
        expect(wrapper.emitted('changed')).toBeFalsy()
    })
})
