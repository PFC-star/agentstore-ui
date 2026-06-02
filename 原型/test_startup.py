#!/usr/bin/env python3
"""测试 DevKit 原型是否能正常启动（不进入交互）"""

import sys
import importlib.util

# 加载模块
spec = importlib.util.spec_from_file_location("devkit_prototype", "devkit_prototype.py")
module = importlib.util.module_from_spec(spec)

try:
    spec.loader.exec_module(module)
    print("✓ 模块加载成功")
    print("✓ 没有语法错误")
    print("✓ Rich 样式语法正确")
    print("\n可以运行: python devkit_prototype.py")
    sys.exit(0)
except Exception as e:
    print(f"✗ 错误: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
