// AddForm 组件测试。
// 测试金字塔的底层是"组件测试"：不启动浏览器、不连后端，
// 把组件单独挂载到内存 DOM 里，模拟用户操作，断言结果。
// 运行方式：cd frontend && npm test

import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import AddForm from '../AddForm.vue'

describe('AddForm 组件', () => {
    // ---- 第一组：渲染 ----
    it('渲染出两个输入框和一个提交按钮', () => {
        const wrapper = mount(AddForm)
        expect(wrapper.findAll('input').length).toBe(2)
        expect(wrapper.find('button').text()).toBe('添加学生并录成绩')
    })

    // ---- 第二组：校验逻辑（不发任何网络请求） ----
    it('姓名为空时点提交：显示提示，且不发请求', async () => {
        // 派一个"哨兵"fetch：谁真敢发请求就让测试失败
        global.fetch = vi.fn(() => { throw new Error('校验不通过时不该调接口') })

        const wrapper = mount(AddForm)
        await wrapper.find('button').trigger('click')
        expect(wrapper.find('.msg').text()).toBe('请填写姓名和 0~100 的数字成绩')
        expect(global.fetch).not.toHaveBeenCalled()
    })

    it.each([101, -1, 'abc', ''])('成绩为 %s 时点提交：被拦截，不发请求', async (bad) => {
        global.fetch = vi.fn(() => { throw new Error('校验不通过时不该调接口') })

        const wrapper = mount(AddForm)
        await wrapper.findAll('input')[1].setValue(String(bad))
        await wrapper.find('button').trigger('click')
        expect(wrapper.find('.msg').text()).toBe('请填写姓名和 0~100 的数字成绩')
        expect(global.fetch).not.toHaveBeenCalled()
    })
})
