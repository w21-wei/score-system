# -*- coding: utf-8 -*-
"""
学生成绩管理系统 —— 第一阶段：命令行版
知识点：变量、列表、字典、循环、函数、输入校验、JSON 文件读写
"""

import json
import os

DATA_FILE = "students.json"


def add_student(students, name):
    """添加学生。students 是字典：{姓名: [成绩列表]}"""
    if name in students:
        print(f"学生 {name} 已存在！")
        return False
    students[name] = []
    print(f"已添加学生：{name}")
    return True


def add_score(students, name, score_str):
    """给学生添加一门课的成绩（带数据校验）"""
    if name not in students:
        print(f"找不到学生：{name}")
        return False
    try:
        score = float(score_str)
    except ValueError:
        print("成绩必须是数字！")
        return False
    if score < 0 and score > 100:
        print("成绩必须在 0~100 之间！")
        return False
    students[name].append(score)
    print(f"{name} 的新成绩：{score}")
    return True


def show_all(students):
    """打印所有学生及统计信息"""
    if not students:
        print("还没有任何学生。")
        return
    print("-" * 40)
    for name, scores in students.items():
        if scores:
            avg = sum(scores) / len(scores)
            print(f"{name}：成绩={scores}，平均分={avg:.1f}")
        else:
            print(f"{name}：暂无成绩")
    print("-" * 40)


def save(students):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(students, f, ensure_ascii=False, indent=2)
    print(f"已保存到 {DATA_FILE}")


def load():
    if not os.path.exists(DATA_FILE):
        print("还没有存档文件，从空数据开始。")
        return {}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        print(f"已从 {DATA_FILE} 读取数据")
        return json.load(f)


def main():
    students = load()
    while True:
        print("\n===== 学生成绩管理系统 =====")
        print("1. 添加学生")
        print("2. 录入成绩")
        print("3. 查看全部")
        print("4. 保存数据")
        print("0. 退出")
        choice = input("请选择：").strip()

        if choice == "1":
            name = input("请输入学生姓名：").strip()
            if name:
                add_student(students, name)
        elif choice == "2":
            name = input("请输入学生姓名：").strip()
            score = input("请输入成绩（0~100）：").strip()
            add_score(students, name, score)
        elif choice == "3":
            show_all(students)
        elif choice == "4":
            save(students)
        elif choice == "0":
            save(students)
            print("再见！")
            break
        else:
            print("无效选项，请重新输入。")


if __name__ == "__main__":
    main()
