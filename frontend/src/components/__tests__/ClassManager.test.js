// ClassManager 组件测试：mock fetch 分诊台 + stubGlobal 顶替 confirm 弹窗。
// 覆盖：建班成功 / 重名报错就地显示 / 删空班 / 非空班删除按钮禁用。
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ClassManager from '../ClassManager.vue'

const jsonResp = (data, ok = true, status = ok ? 200 : 400) => ({ ok, status, json: async () => data })

beforeEach(() => {
    global.fetch = vi.fn(async () => jsonResp({ message: '已创建班级', id: 1 }, true))
    vi.stubGlobal('confirm', vi.fn(() => true))  // confirm 弹窗自动化：默认都点"确定"
})

afterEach(() => {
    vi.unstubAllGlobals()  // 恢复被顶替的全局函数，防止污染其他测试文件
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

    it('删空班：confirm 确认后发 DELETE，发 changed', async () => {
        const wrapper = mount(ClassManager, {
            props: { classes: [{ id: 5, name: '空班', count: 0 }] },
        })
        await wrapper.find('.del').trigger('click')
        await flushPromises()

        expect(confirm).toHaveBeenCalledWith('确定删除班级「空班」？')
        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe('/api/classes/5')
        expect(opts.method).toBe('DELETE')
        expect(wrapper.emitted('changed')).toBeTruthy()
    })

    it('非空班：删除按钮禁用（前端提前拦截，后端 409 兜底）', () => {
        const wrapper = mount(ClassManager, {
            props: { classes: [{ id: 6, name: '满班', count: 3 }] },
        })
        expect(wrapper.find('.del').attributes('disabled')).toBeDefined()
    })
})
