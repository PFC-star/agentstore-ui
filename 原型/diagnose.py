#!/usr/bin/env python3
"""
诊断 DevKit 原型的输入问题
"""

import sys
import json
from pathlib import Path

print("=== DevKit 原型诊断 ===\n")

# 1. 检查状态文件
state_file = Path.home() / ".devkit_prototype_state.json"
print(f"1. 状态文件: {state_file}")
if state_file.exists():
    print("   ✓ 存在")
    try:
        with open(state_file) as f:
            state = json.load(f)
        print(f"   - logged_in: {state.get('logged_in', False)}")
        print(f"   - current_project: {state.get('current_project', 'None')}")
        print(f"   - edit_mode: {state.get('edit_mode', 'INSERT')}")
        print(f"   - plan_mode_active: {state.get('plan_mode_active', False)}")

        # 检查是否有问题
        if state.get('edit_mode') == 'NORMAL':
            print("   ⚠ 警告: edit_mode 是 NORMAL，这可能导致输入被禁用")
        if state.get('plan_mode_active'):
            print("   ⚠ 警告: plan_mode_active 是 True，这可能导致输入被禁用")
    except Exception as e:
        print(f"   ✗ 读取失败: {e}")
else:
    print("   - 不存在（首次运行）")

print()

# 2. 检查依赖
print("2. 依赖检查:")
try:
    import textual
    print(f"   ✓ textual {textual.__version__}")
except ImportError as e:
    print(f"   ✗ textual 未安装: {e}")

try:
    import rich
    print(f"   ✓ rich (已安装)")
except ImportError as e:
    print(f"   ✗ rich 未安装: {e}")

print()

# 3. 建议
print("3. 建议:")
if state_file.exists():
    print("   - 删除状态文件重新开始:")
    print(f"     rm {state_file}")
    print()
print("   - 运行最小化测试:")
print("     python minimal_test.py")
print()
print("   - 如果最小化测试正常，说明主程序有问题")
print("   - 如果最小化测试也不行，说明是 Textual 或终端问题")
