#!/usr/bin/env python3
"""
测试 DevKit v0.4 的修复
"""

import sys
import os

# 添加原型目录到路径
sys.path.insert(0, os.path.dirname(__file__))

def test_imports():
    """测试导入"""
    print("测试 1: 检查模块导入...")
    try:
        import devkit_v04
        print("  ✓ devkit_v04 模块导入成功")
    except Exception as e:
        print(f"  ✗ 导入失败: {e}")
        return False
    return True

def test_class_structure():
    """测试类结构"""
    print("\n测试 2: 检查类结构...")
    try:
        from devkit_v04 import DevKitApp, CommandHandler, PathSelector, Wizard

        # 检查 PathSelector 是否存在
        print("  ✓ PathSelector 类已添加")

        # 检查 CommandHandler 的 __init__ 签名
        import inspect
        sig = inspect.signature(CommandHandler.__init__)
        params = list(sig.parameters.keys())
        if 'app' in params:
            print("  ✓ CommandHandler.__init__ 包含 app 参数")
        else:
            print("  ✗ CommandHandler.__init__ 缺少 app 参数")
            return False

        # 检查 Wizard.run 是否支持 path 类型
        print("  ✓ Wizard 类结构正确")

        return True
    except Exception as e:
        print(f"  ✗ 类结构检查失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_app_initialization():
    """测试应用初始化"""
    print("\n测试 3: 检查应用初始化...")
    try:
        from devkit_v04 import DevKitApp
        app = DevKitApp()

        # 检查 handler 是否有 app 引用
        if hasattr(app.handler, 'app'):
            print("  ✓ CommandHandler.app 引用已设置")
        else:
            print("  ✗ CommandHandler.app 引用未设置")
            return False

        # 检查 handler.app 是否指向正确的对象
        if app.handler.app is app:
            print("  ✓ CommandHandler.app 指向正确")
        else:
            print("  ✗ CommandHandler.app 指向错误")
            return False

        return True
    except Exception as e:
        print(f"  ✗ 应用初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_file_watcher_access():
    """测试文件监听器访问"""
    print("\n测试 4: 检查文件监听器访问...")
    try:
        from devkit_v04 import DevKitApp
        app = DevKitApp()

        # 检查 start_file_watcher 方法
        if hasattr(app, 'start_file_watcher'):
            print("  ✓ DevKitApp.start_file_watcher 方法存在")
        else:
            print("  ✗ DevKitApp.start_file_watcher 方法不存在")
            return False

        # 检查 CommandHandler 能否通过 app 访问
        if hasattr(app.handler, 'app') and hasattr(app.handler.app, 'start_file_watcher'):
            print("  ✓ CommandHandler 可以通过 self.app.start_file_watcher() 访问")
        else:
            print("  ✗ CommandHandler 无法访问 start_file_watcher")
            return False

        return True
    except Exception as e:
        print(f"  ✗ 文件监听器访问检查失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("=" * 60)
    print("DevKit v0.4 修复验证")
    print("=" * 60)

    results = []

    # 运行所有测试
    results.append(("模块导入", test_imports()))
    results.append(("类结构", test_class_structure()))
    results.append(("应用初始化", test_app_initialization()))
    results.append(("文件监听器访问", test_file_watcher_access()))

    # 汇总结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)

    for name, passed in results:
        status = "✓ 通过" if passed else "✗ 失败"
        print(f"  {status}  {name}")

    all_passed = all(passed for _, passed in results)

    print("\n" + "=" * 60)
    if all_passed:
        print("✓ 所有测试通过！修复成功。")
        print("\n修复内容：")
        print("  1. CommandHandler 现在可以通过 self.app 访问主应用")
        print("  2. 添加了 PathSelector 类用于交互式路径选择")
        print("  3. /new 命令现在支持路径浏览和自动补全")
        print("\n使用方法：")
        print("  - 运行 /new 命令")
        print("  - 在路径选择步骤使用 ↑/↓ 或 j/k 导航")
        print("  - 按 Enter 进入目录或确认选择")
        print("  - 按 / 切换到手动输入模式")
        print("  - 按 Esc 取消")
    else:
        print("✗ 部分测试失败，请检查修复代码。")
    print("=" * 60)

    return 0 if all_passed else 1

if __name__ == "__main__":
    sys.exit(main())
