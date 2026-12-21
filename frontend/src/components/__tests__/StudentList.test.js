// StudentList 组件测试（只读化后）。
// 列表只负责查看：姓名/班级/平均分/状态 + 点姓名开卡片。
// 所有增删改都搬进了 StudentProfile 卡片（操作中枢），这里的编辑类测试随之移除。
// 注意：alert 在 Node 里不存在的问题也随编辑功能一起离开了本组件。

import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import StudentList from '../StudentList.vue'

// 三种状态各来一个学生，顺便覆盖平均分的各种形态
const fakeStudents = [
    { name: '张三', count: 2, avg: 88.5,  status: 'pass', statusText: '及格' },
    { name: '李四', count: 1, avg: 40,    status: 'fail', statusText: '不及格' },
    { name: '王五', count: 0, avg: null,  status: 'none', statusText: '暂无成绩' },
]

function mountList(props = {}) {
    return mount(StudentList, { props: { students: fakeStudents, ...props } })
}

describe('StudentList 组件（只读）', () => {
    // ---- 渲染 ----
    it('每个学生渲染一行，平均分保留一位小数，没考显示 0+未考', () => {
        const wrapper = mountList()
        const rows = wrapper.findAll('tbody tr')
        expect(rows.length).toBe(3)
        expect(rows[0].text()).toContain('张三')
        expect(rows[0].text()).toContain('88.5')   // toFixed(1) 生效
        expect(rows[2].text()).toContain('0')      // avg=null 显示 0
        expect(rows[2].text()).toContain('未考')   // 带未考标
        // 平均分格里不再是"暂无"（状态徽章的"暂无成绩"语义不同，不在此列）
        expect(rows[2].find('td:nth-child(3)').text()).not.toContain('暂无')
    })

    it('及格/不及格/暂无 三种徽章样式正确', () => {
        const wrapper = mountList()
        const badges = wrapper.findAll('.badge')
        expect(badges[0].classes()).toContain('pass')
        expect(badges[1].classes()).toContain('fail')
        expect(badges[2].classes()).toContain('none')
    })

    // ---- 只读化：列表不再有任何操作按钮 ----
    it('只读化：行内没有任何 button（增删改全在卡片里）', () => {
        const wrapper = mountList()
        expect(wrapper.findAll('button').length).toBe(0)
    })

    // ---- 科目筛选的列头提示 ----
    it('未选科目：列头保持"平均分"，且不再有门数列', () => {
        const wrapper = mountList()
        const headers = wrapper.findAll('thead th').map(th => th.text())
        expect(headers).toContain('平均分')
        expect(headers).not.toContain('门数')     // 门数已移入档案卡片
    })

    it('选了科目：平均分列头变成"数学·平均分"', () => {
        const wrapper = mountList({ currentSubject: '数学' })
        const headers = wrapper.findAll('thead th').map(th => th.text())
        expect(headers).toContain('数学·平均分')
        expect(headers).not.toContain('平均分')
    })

    it('空列表：显示空状态引导（图标+标题+提示），不渲染数据行', () => {
        const wrapper = mountList({ students: [] })
        expect(wrapper.text()).toContain('还没有符合条件的学生')
        expect(wrapper.text()).toContain('换个筛选条件')
        expect(wrapper.findAll('tbody:nth-of-type(2) tr').length).toBe(0)
    })

    // ---- 排名列 ----
    it('排名列：ranks 映射里有名字显示名次，没有显示 —', () => {
        const wrapper = mountList({ ranks: { 张三: 1, 李四: 3 } })
        const headers = wrapper.findAll('thead th').map(th => th.text())
        expect(headers).toContain('排名')
        const rows = wrapper.findAll('tbody tr')
        expect(rows[0].text()).toContain('1')    // 张三有名次
        expect(rows[1].text()).toContain('3')    // 李四有名次
        expect(rows[2].text()).toContain('—')    // 王五无成绩 → 不在映射里
    })

    it('选了班：排名列头变"三班·排名"，未选班保持"排名"', () => {
        const w1 = mountList()
        expect(w1.findAll('thead th').map(t => t.text())).toContain('排名')
        const w2 = mountList({ rankScope: '三班' })
        expect(w2.findAll('thead th').map(t => t.text())).toContain('三班·排名')
    })

    // ---- 档案入口 ----
    it('点姓名：广播 profile 事件并带姓名（卡片入口）', async () => {
        const wrapper = mountList()
        await wrapper.findAll('.name-link')[1].trigger('click')  // 第二行姓名
        expect(wrapper.emitted('profile')[0]).toEqual(['李四'])
    })
})
