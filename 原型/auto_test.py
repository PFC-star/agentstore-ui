#!/usr/bin/env python3
"""
自动化测试 DevKit 原型
模拟用户输入，验证核心流程
"""

import sys
import time
from pathlib import Path

# 添加原型目录到路径
sys.path.insert(0, str(Path(__file__).parent))

def test_commands():
    """测试命令序列"""
    print("=== DevKit 原型自动化测试 ===\n")

    # 测试命令序列
    commands = [
        ("模块加载", "import devkit_prototype"),
        ("AppState 创建", "state = devkit_prototype.AppState()"),
        ("状态保存", "state.save()"),
        ("状态加载", "loaded = devkit_prototype.AppState.load()"),
        ("项目添加", "loaded.add_project('test', '/tmp/test', 'basic')"),
        ("项目查询", "p = loaded.get_project('test')"),
    ]

    passed = 0
    failed = 0

    for name, code in commands:
        try:
            exec(code, globals())
            print(f"✓ {name}")
            passed += 1
        except Exception as e:
            print(f"✗ {name}: {e}")
            failed += 1

    print(f"\n结果: {passed} 通过, {failed} 失败")

    if failed == 0:
        print("\n✓ 所有测试通过！原型可以正常使用。")
        print("\n下一步：")
        print("  1. 运行: python devkit_prototype.py")
        print("  2. 输入: /login alice")
        print("  3. 输入: /new")
        print("  4. 按照向导输入项目信息")
        return 0
    else:
        print("\n✗ 有测试失败，请检查代码。")
        return 1

if __name__ == "__main__":
    sys.exit(test_commands())
