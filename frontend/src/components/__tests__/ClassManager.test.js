// ClassManager 组件测试：mock fetch 分诊台。
// 覆盖：建班成功 / 重名报错就地显示 / 两段式确认删空班 / 非空班删除按钮禁用。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ClassManager from '../ClassManager.vue'

const jsonResp = (data, ok = true, status = ok ? 200 : 400) => ({ ok, status, json: async () => data })

beforeEach(() => {
    global.fetch = vi.fn(async () => jsonResp({ message: '已创建班级', id: 1 }))
})

describe('ClassManager 组件', () => {
    it('建班成功：POST /api/classes 带名称，清空输入框，发 changed', async () => {
        const wrapper = mount(ClassManager, { props: { classes: [] } })
        await wrapper.find('input').setValue('三班')
        await wrapper.findAll('button')[0].trigger('click')
        await flushPromises()

        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe('/api/classes')
        expect(JSON.parse(opts.body)).toEqual({ name: '三班' })
        expect(wrapper.vm.newName).toBe('')          // 成功后输入框清空
        expect(wrapper.emitted('changed')).toBeTruthy()
    })

    it('重名 409：错误就地显示，不发 changed，输入保留', async () => {
        global.fetch = vi.fn(async () => jsonResp({ error: '班级 三班 已存在' }, false))
        const wrapper = mount(ClassManager, { props: { classes: [] } })
        await wrapper.find('input').setValue('三班')
        await wrapper.findAll('button')[0].trigger('click')
        await flushPromises()

        expect(wrapper.text()).toContain('班级 三班 已存在')
        expect(wrapper.emitted('changed')).toBeFalsy()
        expect(wrapper.vm.newName).toBe('三班')      // 失败不清空，方便改名重试
    })

    it('删空班：两段式确认——第一点只变文案，第二点才发 DELETE', async () => {
        const wrapper = mount(ClassManager, {
            props: { classes: [{ id: 5, name: '空班', count: 0 }] },
        })
        const del = wrapper.find('.del')
        await del.trigger('click')                        // 第一次：只进入确认态
        expect(del.text()).toBe('确认删除？')
        expect(global.fetch).not.toHaveBeenCalled()       // 还没发请求

        await del.trigger('click')                        // 第二次：真删
        await flushPromises()
        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe('/api/classes/5')
        expect(opts.method).toBe('DELETE')
        expect(wrapper.emitted('changed')).toBeTruthy()
    })

    it('非空班：删除按钮禁用且带原因提示（前端提前拦截，后端 409 兜底）', () => {
        const wrapper = mount(ClassManager, {
            props: { classes: [{ id: 6, name: '满班', count: 3 }] },
        })
        const del = wrapper.find('.del')
        expect(del.attributes('disabled')).toBeDefined()
        expect(del.attributes('title')).toContain('先转班再删')
    })
})
