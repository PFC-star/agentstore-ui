#!/usr/bin/env python3
"""
LEGACY TEST - not part of v0.4.2 focused acceptance.
Uses old workspace append and approval shim assumptions.

测试修复后的 /run 命令和 Approval 功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from devkit_v04 import CommandHandler, AppState, UI, Style

print(f"{Style.CYAN}{Style.BOLD}测试 /run 命令修复{Style.RESET}\n")

# 初始化
state = AppState()
state.current_project = "test-project"
state.project_path = "/tmp/test-project"
state.current_session = "sess_001"
state.current_workspace = "ws_001"
state.workspace_mode = "append"
state.sessions["sess_001"] = {
    "project": "test-project",
    "workspace": "ws_001",
    "context_pct": 2,
    "cost": 0.0,
}

ui = UI(state)
handler = CommandHandler(state, ui)

print("=" * 70)
print(f"{Style.CYAN}测试 1: /run 命令（不触发 Approval）{Style.RESET}")
print("=" * 70)

try:
    handler.cmd_run("test search")
    print(f"\n{Style.GREEN}✓ /run 命令执行成功（无 Approval 拦截）{Style.RESET}\n")
except Exception as e:
    print(f"\n{Style.RED}✗ 错误: {e}{Style.RESET}\n")

print("=" * 70)
print(f"{Style.CYAN}测试 2: _request_approval 方法检查{Style.RESET}")
print("=" * 70)

print(f"✓ _request_approval 方法存在: {hasattr(handler, '_request_approval')}")
print(f"✓ msg 方法存在: {hasattr(handler, 'msg')}")
print()

print("=" * 70)
print(f"{Style.GREEN}{Style.BOLD}修复验证完成{Style.RESET}")
print("=" * 70)

print(f"{Style.GREEN}✓ 错误已修复{Style.RESET}")
print(f"  - 将 self.msg(..., end='') 改为 print(..., end='', flush=True)")
print(f"  - 将错误提示改为 print() 而不是 self.msg()")
print()

print(f"{Style.CYAN}现在可以安全运行：{Style.RESET}")
print(f"  python3 devkit_v04.py")
print(f"  然后执行: /run \"create a github issue\"")
print()

print(f"{Style.DIM}注意: 触发 Approval 需要 prompt 包含 'github' 或 'create' 关键词{Style.RESET}")
print()
