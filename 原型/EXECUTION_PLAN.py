#!/usr/bin/env python3
"""
完整功能验证与问题修复计划
按照交互设计文档逐一验证并修复问题
"""

import sys
import os
import subprocess
sys.path.insert(0, os.path.dirname(__file__))

from devkit_v04 import Style

print(f"{Style.CYAN}{Style.BOLD}DevKit 完整功能验证与修复计划{Style.RESET}\n")

print("=" * 70)
print(f"{Style.CYAN}Phase 13-14 实施计划{Style.RESET}")
print("=" * 70)

tasks = [
    ("Phase 13.1", "完善 NORMAL 模式视觉反馈", [
        "高亮当前光标所在行",
        "显示可导航消息计数",
        "优化展开/折叠动画",
    ]),
    ("Phase 13.2", "实现搜索功能 (/)", [
        "增量搜索",
        "高亮匹配项",
        "n/N 跳转",
    ]),
    ("Phase 13.3", "实现错误跳转 (E)", [
        "定位第一个错误",
        "E 键跳转到下一个错误",
        "W 键跳转到下一个警告",
    ]),
    ("Phase 13.4", "实现折叠命令 (c)", [
        "c 键折叠当前节点",
        "za 递归折叠/展开",
    ]),
    ("Phase 14.1", "完整 J1 旅程测试", [
        "步骤 1-17 全流程测试",
        "记录所有问题",
        "修复发现的问题",
    ]),
    ("Phase 14.2", "边界情况测试", [
        "空输入测试",
        "错误命令测试",
        "中断测试 (Ctrl+C)",
        "参数错误测试",
    ]),
    ("Phase 14.3", "性能优化", [
        "大文件处理",
        "长 trace 滚动",
        "内存占用优化",
    ]),
    ("Phase 14.4", "文档完善", [
        "README.md",
        "USAGE.md",
        "TROUBLESHOOTING.md",
    ]),
]

print()
for task_id, task_name, subtasks in tasks:
    print(f"{Style.BOLD}{task_id}: {task_name}{Style.RESET}")
    for subtask in subtasks:
        print(f"  • {subtask}")
    print()

print("=" * 70)
print(f"{Style.CYAN}当前已知问题{Style.RESET}")
print("=" * 70)
print()

issues = [
    ("P0", "ESC 键无法切换到 NORMAL", "已实现 /normal 命令作为替代"),
    ("P1", "Pydantic 警告", "✓ 已修复"),
    ("P1", "状态持久化影响首次启动测试", "需清理 ~/.trismind_devkit_state.json"),
    ("P2", "NORMAL 模式缺少视觉反馈", "待实现高亮"),
    ("P2", "错误跳转功能缺失", "待实现 E/W 键"),
    ("P2", "搜索功能缺失", "待实现 / 搜索"),
]

for priority, issue, status in issues:
    color = Style.RED if priority == "P0" else Style.YELLOW if priority == "P1" else Style.DIM
    print(f"  {color}[{priority}]{Style.RESET} {issue}")
    print(f"       {Style.DIM}{status}{Style.RESET}")
    print()

print("=" * 70)
print(f"{Style.GREEN}{Style.BOLD}执行策略{Style.RESET}")
print("=" * 70)
print()

print(f"{Style.BOLD}1. 优先修复 P0/P1 问题{Style.RESET}")
print(f"   • 确保核心功能可用")
print()

print(f"{Style.BOLD}2. 实现 Phase 13 关键功能{Style.RESET}")
print(f"   • NORMAL 模式视觉反馈")
print(f"   • 错误跳转 (E)")
print()

print(f"{Style.BOLD}3. 完整 J1 旅程验证{Style.RESET}")
print(f"   • 手动运行每个步骤")
print(f"   • 记录所有问题")
print(f"   • 逐一修复")
print()

print(f"{Style.BOLD}4. 生成最终报告{Style.RESET}")
print(f"   • 功能清单")
print(f"   • 已知限制")
print(f"   • 使用文档")
print()

print("=" * 70)
print(f"{Style.CYAN}开始执行{Style.RESET}")
print("=" * 70)
print()

print(f"运行以下命令开始测试：")
print(f"  {Style.GREEN}source venv/bin/activate{Style.RESET}")
print(f"  {Style.GREEN}rm -f ~/.trismind_devkit_state.json{Style.RESET}")
print(f"  {Style.GREEN}python3 devkit_v04.py{Style.RESET}")
print()
