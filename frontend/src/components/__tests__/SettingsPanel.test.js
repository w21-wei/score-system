// SettingsPanel 改密面板测试。
// 覆盖：前置校验（短密码/两次不一致）/ 后端 401/400 错误展示 / 成功清空 + 提示重新登录 / busy 防连点。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import SettingsPanel from '../SettingsPanel.vue'

const jsonResp = (data, ok = true) => ({ ok, json: async () => data })

beforeEach(() => {
    global.fetch = vi.fn(async () => jsonResp({ message: 'ok' }))
})

async function filled(wrapper, { current = 'changeme2026', newPwd = 'newpass123', confirm = 'newpass123' } = {}) {
    const inputs = wrapper.findAll('input')
    await inputs[0].setValue(current)
    await inputs[1].setValue(newPwd)
    await inputs[2].setValue(confirm)
    return inputs
}

describe('SettingsPanel 改密面板', () => {
    it('前置校验：短密码/两次不一致/与旧密码相同 → 就地报错，不发请求', async () => {
        const wrapper = mount(SettingsPanel)
        await filled(wrapper, { newPwd: 'short', confirm: 'short' })
        await wrapper.find('button').trigger('click')
        expect(wrapper.text()).toContain('至少需要 8 位')
        expect(global.fetch).not.toHaveBeenCalled()

        await filled(wrapper, { newPwd: 'newpass123', confirm: 'different9' })
        await wrapper.find('button').trigger('click')
        expect(wrapper.text()).toContain('不一致')
        expect(global.fetch).not.toHaveBeenCalled()

        await filled(wrapper, { current: 'samepass9', newPwd: 'samepass9', confirm: 'samepass9' })
        await wrapper.find('button').trigger('click')
        expect(wrapper.text()).toContain('不能与当前密码相同')
        expect(global.fetch).not.toHaveBeenCalled()
    })

    it('后端拒绝（当前密码错 401）：错误信息展示，表单保留可重试', async () => {
        global.fetch = vi.fn(async () => jsonResp({ error: '当前密码不正确' }, false))
        const wrapper = mount(SettingsPanel)
        await filled(wrapper)
        await wrapper.find('button').trigger('click')
        await flushPromises()
        expect(wrapper.text()).toContain('当前密码不正确')
        expect(wrapper.vm.current).toBe('changeme2026')   // 表单没清，方便改错重试
    })

    it('成功：三栏清空 + 提示重新登录；请求体带 current/new', async () => {
        global.fetch = vi.fn(async () => jsonResp({
            message: '密码已修改（操作人 admin），请用新密码重新登录',
            notice: '浏览器缓存了旧凭据，下一个请求会弹出登录框',
        }))
        const wrapper = mount(SettingsPanel)
        await filled(wrapper)
        await wrapper.find('button').trigger('click')
        await flushPromises()
        const [url, opts] = global.fetch.mock.calls[0]
        expect(url).toBe('/api/password')
        expect(opts.method).toBe('PUT')
        expect(JSON.parse(opts.body)).toEqual({ current: 'changeme2026', new: 'newpass123' })
        expect(wrapper.text()).toContain('重新登录')
        expect(wrapper.vm.current).toBe('')               // 成功后清空三栏
        expect(wrapper.vm.newPwd).toBe('')
    })

    it('防连点：请求飞行中重复点击只发一发', async () => {
        let resolvePut
        global.fetch = vi.fn(() => new Promise(r => { resolvePut = () => r(jsonResp({ message: 'ok' })) }))
        const wrapper = mount(SettingsPanel)
        await filled(wrapper)
        const btn = wrapper.find('button')
        await btn.trigger('click')
        expect(wrapper.vm.busy).toBe(true)
        expect(btn.attributes('disabled')).toBeDefined()
        await btn.trigger('click')
        expect(global.fetch.mock.calls.length).toBe(1)    // 入口守卫拦住第二发
        resolvePut()
        await flushPromises()
        expect(wrapper.vm.busy).toBe(false)
    })
})
