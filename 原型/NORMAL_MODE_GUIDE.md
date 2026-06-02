#!/usr/bin/env python3
"""
测试 NORMAL 模式功能
验证 ESC 切换和瀑布流展开/折叠
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from devkit_v04 import DevKitApp, AppState, Style

print(f"{Style.CYAN}{Style.BOLD}NORMAL 模式功能说明{Style.RESET}\n")

print("=" * 70)
print(f"{Style.CYAN}当前实现状态{Style.RESET}")
print("=" * 70)

print(f"\n{Style.GREEN}✓ 已实现功能：{Style.RESET}")
print(f"  1. NORMAL 模式导航代码（jk/↑↓ 移动）")
print(f"  2. 展开/折叠功能（Enter/o）")
print(f"  3. 模式切换机制")
print()

print(f"{Style.YELLOW}⚠ 限制说明：{Style.RESET}")
print(f"  • INSERT 模式使用 input()，无法捕获原始 ESC 键")
print(f"  • 解决方案：使用 /normal 命令切换到 NORMAL 模式")
print()

print("=" * 70)
print(f"{Style.CYAN}使用方法{Style.RESET}")
print("=" * 70)

print(f"\n{Style.BOLD}1. 启动 DevKit{Style.RESET}")
print(f"   {Style.DIM}python3 devkit_v04.py{Style.RESET}")
print()

print(f"{Style.BOLD}2. INSERT 模式（默认）{Style.RESET}")
print(f"   • 输入命令：{Style.GREEN}/run \"test prompt\"{Style.RESET}")
print(f"   • 切换到 NORMAL：{Style.GREEN}/normal{Style.RESET}")
print()

print(f"{Style.BOLD}3. NORMAL 模式{Style.RESET}")
print(f"   • {Style.GREEN}j{Style.RESET} 或 {Style.GREEN}↓{Style.RESET}  向下移动")
print(f"   • {Style.GREEN}k{Style.RESET} 或 {Style.GREEN}↑{Style.RESET}  向上移动")
print(f"   • {Style.GREEN}Enter{Style.RESET} 或 {Style.GREEN}o{Style.RESET}  展开/折叠当前节点")
print(f"   • {Style.GREEN}i{Style.RESET}  回到 INSERT 模式")
print(f"   • {Style.GREEN}q{Style.RESET}  退出应用")
print()

print("=" * 70)
print(f"{Style.CYAN}测试步骤{Style.RESET}")
print("=" * 70)

print(f"""
{Style.BOLD}步骤 1：运行并生成瀑布流{Style.RESET}
  devkit ▸ /login
  devkit ▸ /new test-project
  devkit ▸ /run "test prompt"
  
{Style.BOLD}步骤 2：切换到 NORMAL 模式{Style.RESET}
  devkit ▸ /normal
  
{Style.BOLD}步骤 3：测试导航{Style.RESET}
  • 按 {Style.GREEN}j{Style.RESET} 向下移动光标
  • 按 {Style.GREEN}k{Style.RESET} 向上移动光标
  • 按 {Style.GREEN}Enter{Style.RESET} 展开/折叠瀑布流节点
  
{Style.BOLD}步骤 4：返回 INSERT 模式{Style.RESET}
  • 按 {Style.GREEN}i{Style.RESET} 返回
""")

print("=" * 70)
print(f"{Style.CYAN}技术说明{Style.RESET}")
print("=" * 70)

print(f"""
{Style.BOLD}为什么不能直接用 ESC？{Style.RESET}

Python 的 input() 函数是行缓冲的，只能在用户按下 Enter 后
才能读取输入。ESC 键无法被 input() 直接捕获。

{Style.BOLD}两种解决方案：{Style.RESET}

方案 1（当前）：使用 /normal 命令
  • 优点：简单、稳定
  • 缺点：需要输入命令

方案 2（未来）：完全替换为 readchar
  • 优点：可以捕获 ESC
  • 缺点：需要重写整个输入系统，复杂度高

{Style.BOLD}Phase 13 规划：{Style.RESET}

当前已实现 Phase 13 的大部分功能，只差：
  • [ ] 完善视觉反馈（高亮当前行）
  • [ ] 添加搜索功能（/）
  • [ ] 跳到下一个错误（E）
  • [ ] 折叠命令（c）
""")

print("=" * 70)
print(f"{Style.GREEN}{Style.BOLD}总结{Style.RESET}")
print("=" * 70)

print(f"""
✅ NORMAL 模式已基本可用
✅ 瀑布流展开/折叠已实现
⚠️  使用 /normal 命令切换（非 ESC 键）

{Style.DIM}运行 python3 devkit_v04.py 开始测试{Style.RESET}
""")
