// StudentList 组件测试。
// 新技能一：props 注入 —— 用假数据渲染列表，不依赖任何后端。
// 新技能二：事件断言 —— wrapper.emitted() 检查组件向父组件广播了什么。
// 注意：alert 在 Node 里不存在，要用 vi.stubGlobal 顶替（见"改成绩填非法值"用例）。

import { describe, it, expect, vi, afterEach } from 'vitest'
import { mount } from '@vue/test-utils'
import StudentList from '../StudentList.vue'

// 三种状态各来一个学生，顺便覆盖平均分的各种形态
const fakeStudents = [
    { name: '张三', count: 2, avg: 88.5,  status: 'pass', statusText: '及格' },
    { name: '李四', count: 1, avg: 40,    status: 'fail', statusText: '不及格' },
    { name: '王五', count: 0, avg: null,  status: 'none', statusText: '暂无成绩' },
]

function mountList() {
    return mount(StudentList, { props: { students: fakeStudents } })
}

afterEach(() => {
    vi.unstubAllGlobals()  // 清掉 stubGlobal 留下的替身，避免污染下一个用例
})

describe('StudentList 组件', () => {
    // ---- 渲染 ----
    it('每个学生渲染一行，平均分保留一位小数', () => {
        const wrapper = mountList()
        const rows = wrapper.findAll('tbody tr')
        expect(rows.length).toBe(3)
        expect(rows[0].text()).toContain('张三')
        expect(rows[0].text()).toContain('88.5')   // toFixed(1) 生效
        expect(rows[2].text()).toContain('暂无')   // avg=null 显示"暂无"
    })

    it('及格/不及格/暂无 三种徽章样式正确', () => {
        const wrapper = mountList()
        const badges = wrapper.findAll('.badge')
        expect(badges[0].classes()).toContain('pass')
        expect(badges[1].classes()).toContain('fail')
        expect(badges[2].classes()).toContain('none')
    })

    // ---- 科目筛选的列头提示（让"平均分是哪科的一眼可辨"） ----
    it('未选科目：列头保持"门数/平均分"', () => {
        const wrapper = mountList()
        const headers = wrapper.findAll('thead th').map(th => th.text())
        expect(headers).toContain('门数')
        expect(headers).toContain('平均分')
    })

    it('选了科目：列头变成"数学·门数/数学·平均分"', () => {
        const wrapper = mount(StudentList, {
            props: { students: fakeStudents, currentSubject: '数学' },
        })
        const headers = wrapper.findAll('thead th').map(th => th.text())
        expect(headers).toContain('数学·门数')
        expect(headers).toContain('数学·平均分')
        expect(headers).not.toContain('门数')
    })

    // ---- 事件广播 ----
    it('点删除：向父组件广播 remove 事件并带上姓名', async () => {
        const wrapper = mountList()
        await wrapper.findAll('.del-btn')[0].trigger('click')  // 第一行的删除
        expect(wrapper.emitted('remove')).toBeTruthy()
        expect(wrapper.emitted('remove')[0]).toEqual(['张三'])
    })

    it('点历史：向父组件广播 history 事件', async () => {
        const wrapper = mountList()
        const historyBtns = wrapper.findAll('button').filter(b => b.text() === '历史')
        await historyBtns[1].trigger('click')  // 第二行的历史
        expect(wrapper.emitted('history')[0]).toEqual(['李四'])
    })

    it('点姓名：广播 profile 事件并带姓名（档案入口）', async () => {
        const wrapper = mountList()
        await wrapper.findAll('.name-link')[1].trigger('click')  // 第二行姓名
        expect(wrapper.emitted('profile')[0]).toEqual(['李四'])
    })

    // ---- 行内编辑 ----
    it('点改：出现编辑框并预填当前平均分；保存后广播 update', async () => {
        const wrapper = mountList()
        await wrapper.findAll('.edit-btn')[0].trigger('click')

        const input = wrapper.find('.edit-input')
        expect(input.exists()).toBe(true)
        expect(input.element.value).toBe('88.5')  // 预填旧分数

        await input.setValue('95')
        await wrapper.find('button').trigger('click')  // 保存按钮
        expect(wrapper.emitted('update')[0]).toEqual([{ name: '张三', score: 95 }])
        expect(wrapper.find('.edit-input').exists()).toBe(false)  // 编辑框已收起
    })

    it('编辑中点取消：不广播任何事件，回到展示态', async () => {
        const wrapper = mountList()
        await wrapper.findAll('.edit-btn')[0].trigger('click')
        const cancelBtn = wrapper.findAll('button').find(b => b.text() === '取消')
        await cancelBtn.trigger('click')
        expect(wrapper.find('.edit-input').exists()).toBe(false)
        expect(wrapper.emitted('update')).toBeFalsy()
    })

    it('编辑框填非法成绩：alert 拦截，不广播 update', async () => {
        const alertMock = vi.fn()
        vi.stubGlobal('alert', alertMock)  // happy-dom 没有真弹窗，用替身接住调用

        const wrapper = mountList()
        await wrapper.findAll('.edit-btn')[0].trigger('click')
        await wrapper.find('.edit-input').setValue('999')
        await wrapper.find('.edit-input').trigger('keyup.enter')

        expect(alertMock).toHaveBeenCalledOnce()
        expect(wrapper.emitted('update')).toBeFalsy()
    })

    // ---- 科目化改分（科目前端收官） ----
    it('编辑态渲染科目下拉，默认综合，且综合不在科目列表里', async () => {
        const wrapper = mount(StudentList, {
            props: {
                students: fakeStudents,
                subjects: [{ id: 2, name: '数学' }, { id: 3, name: '物理' }],
            },
        })
        await wrapper.findAll('.edit-btn')[0].trigger('click')

        const sel = wrapper.find('.edit-subject-select')
        expect(sel.exists()).toBe(true)
        const texts = sel.findAll('option').map(o => o.text())
        expect(texts[0]).toBe('综合')                    // 默认项永远是综合
        expect(texts).toContain('数学')
        expect(texts).toContain('物理')
        expect(texts.filter(t => t === '综合').length).toBe(1)  // 综合不重复（它不进 subjects prop）
        expect(sel.element.value).toBe('')               // 默认选中综合
    })

    it('选了科目保存：update 事件带上 subject_id（数字）', async () => {
        const wrapper = mount(StudentList, {
            props: {
                students: fakeStudents,
                subjects: [{ id: 2, name: '数学' }],
            },
        })
        await wrapper.findAll('.edit-btn')[0].trigger('click')
        await wrapper.find('.edit-input').setValue('95')
        // 教训复用：select.setValue 按值匹配在 happy-dom 里对动态绑定 option 不稳，
        // 必须用 option.setSelected() 让 v-model 拿到 option 的真实 :value（数字 2）
        await wrapper.findAll('.edit-subject-select option')[1].setSelected()
        await wrapper.find('.edit-input').trigger('keyup.enter')

        expect(wrapper.emitted('update')[0]).toEqual([{ name: '张三', score: 95, subject_id: 2 }])
    })

    it('不选科目保存：update 事件不带 subject_id（老语义不变）', async () => {
        const wrapper = mount(StudentList, {
            props: {
                students: fakeStudents,
                subjects: [{ id: 2, name: '数学' }],
            },
        })
        await wrapper.findAll('.edit-btn')[0].trigger('click')
        await wrapper.find('.edit-input').setValue('95')
        await wrapper.find('.edit-input').trigger('keyup.enter')

        expect(wrapper.emitted('update')[0]).toEqual([{ name: '张三', score: 95 }])
        expect(wrapper.emitted('update')[0][0]).not.toHaveProperty('subject_id')
    })

    // ---- 转班（行内下拉模式，交互仿"改成绩"） ----
    it('转班：行内下拉选班，确认后广播 transfer 事件并复位', async () => {
        const wrapper = mount(StudentList, {
            props: { students: fakeStudents, classes: [{ id: 3, name: '三班' }] },
        })
        const row = wrapper.findAll('tbody tr')[0]
        await row.findAll('button')[1].trigger('click')            // 点"转班"
        expect(row.find('.transfer-select').exists()).toBe(true)   // 班级格变下拉框
        await row.findAll('option')[1].setSelected()               // 选"三班"（规范写法，见 AddForm 的教训）
        await row.findAll('button')[0].trigger('click')            // 点"确认"

        expect(wrapper.emitted('transfer')[0]).toEqual([{ name: '张三', class_id: 3 }])
        expect(row.find('.transfer-select').exists()).toBe(false)  // 模式退出
    })

    it('转班同班拦截：alert 提示且不广播', async () => {
        const alertMock = vi.fn()
        vi.stubGlobal('alert', alertMock)
        const wrapper = mount(StudentList, {
            props: { students: fakeStudents, classes: [{ id: 3, name: '三班' }] },
        })
        const row = wrapper.findAll('tbody tr')[0]
        await row.findAll('button')[1].trigger('click')   // 预选 = 当前班（未分班 0）
        await row.findAll('button')[0].trigger('click')   // 直接确认

        expect(alertMock).toHaveBeenCalledOnce()
        expect(wrapper.emitted('transfer')).toBeFalsy()
    })

    it('转班点取消：复位回展示态，不广播', async () => {
        const wrapper = mount(StudentList, {
            props: { students: fakeStudents, classes: [] },
        })
        const row = wrapper.findAll('tbody tr')[0]
        await row.findAll('button')[1].trigger('click')
        await row.findAll('button')[1].trigger('click')   // 取消

        expect(row.find('.transfer-select').exists()).toBe(false)
        expect(wrapper.emitted('transfer')).toBeFalsy()
    })
})
