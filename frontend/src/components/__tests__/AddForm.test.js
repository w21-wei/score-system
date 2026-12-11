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

    // ---- 第三组：成功路径（fetch 返回我们编排的数据，不连真后端） ----
    it('合法输入：依次调两个接口，清空输入框，广播 refresh', async () => {
        // mock fetch：每次调用返回 { ok: true, json: async () => ({message}) }
        global.fetch = vi.fn().mockResolvedValue({
            ok: true,
            json: async () => ({ message: '学生添加成功' }),
        })

        const wrapper = mount(AddForm)
        await wrapper.findAll('input')[0].setValue('张三')
        await wrapper.findAll('input')[1].setValue('88')
        await wrapper.find('button').trigger('click')
        await vi.waitFor(() => expect(wrapper.emitted('refresh')).toBeTruthy())

        // 断言两次调用的地址、方法、请求体都对
        expect(global.fetch).toHaveBeenCalledTimes(2)
        const [url1, opts1] = global.fetch.mock.calls[0]
        expect(url1).toBe('/api/students')
        expect(opts1.method).toBe('POST')
        expect(JSON.parse(opts1.body)).toEqual({ name: '张三' })
        const [url2, opts2] = global.fetch.mock.calls[1]
        expect(url2).toBe('/api/scores')
        expect(JSON.parse(opts2.body)).toEqual({ name: '张三', score: 88 })

        expect(wrapper.find('.msg').text()).toBe('学生添加成功')
        expect(wrapper.findAll('input')[0].element.value).toBe('')  // 输入框已清空
        expect(wrapper.findAll('input')[1].element.value).toBe('')
    })

    // ---- 分班：选中班级时请求体带 class_id ----
    it('选中班级：请求体带 class_id；下拉框渲染出全部班级', async () => {
        global.fetch = vi.fn().mockResolvedValue({
            ok: true,
            json: async () => ({ message: '学生添加成功' }),
        })

        const wrapper = mount(AddForm, {
            props: { classes: [{ id: 2, name: '三班' }, { id: 7, name: '五班' }] },
        })
        // 下拉框渲染 + 默认选中"未分班"（断言锁定班级下拉框，别数到科目框头上）
        const classOptions = wrapper.find('.class-select').findAll('option')
        expect(classOptions.length).toBe(3)                       // 未分班 + 两个班
        expect(wrapper.find('.class-select').element.value).toBe('')

        await wrapper.findAll('input')[0].setValue('李四')
        // 规范写法：直接把"三班"选项标记为选中（用 class 定位班级框，别碰科目框）
        await wrapper.find('.class-select').findAll('option')[1].setSelected()
        await wrapper.findAll('input')[1].setValue('90')
        await wrapper.find('button').trigger('click')
        await vi.waitFor(() => expect(wrapper.emitted('refresh')).toBeTruthy())

        const body = JSON.parse(global.fetch.mock.calls[0][1].body)
        expect(body).toEqual({ name: '李四', class_id: 2 })  // 带上了班级
    })

    // ---- 第四组：失败路径（后端返回错误，比如姓名重复 409） ----
    it('后端报错：显示错误信息，不清空输入，不广播 refresh', async () => {
        global.fetch = vi.fn().mockResolvedValue({
            ok: false,
            json: async () => ({ error: '学生已存在' }),
        })

        const wrapper = mount(AddForm)
        await wrapper.findAll('input')[0].setValue('张三')
        await wrapper.findAll('input')[1].setValue('88')
        await wrapper.find('button').trigger('click')
        await vi.waitFor(() => expect(wrapper.find('.msg').text()).toBe('学生已存在'))

        expect(wrapper.emitted('refresh')).toBeFalsy()           // 没通知父组件
        expect(wrapper.findAll('input')[0].element.value).toBe('张三')  // 输入保留，方便改错重试
    })
})
