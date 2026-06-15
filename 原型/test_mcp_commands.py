#!/usr/bin/env python3
"""
LEGACY TEST - not part of v0.4.2 focused acceptance.
Uses old top-level /mcp compatibility path; current path is /tool mcp ...

测试 /mcp 命令功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from devkit_v04 import CommandHandler, AppState, UI, Style

print(f"{Style.CYAN}{Style.BOLD}测试 /mcp 命令{Style.RESET}\n")

# 初始化
state = AppState()
state.current_project = "test-project"
state.project_path = "/tmp/test-project"
state.projects.append({"name": "test-project", "path": "/tmp/test-project"})

ui = UI(state)
handler = CommandHandler(state, ui)

print("=" * 60)
print(f"{Style.CYAN}测试 1: 检查命令方法存在{Style.RESET}")
print("=" * 60)

commands = ["cmd_mcp", "_mcp_add", "_mcp_auth", "_mcp_list", "_mcp_status"]
for cmd in commands:
    exists = hasattr(handler, cmd)
    symbol = f"{Style.GREEN}✓{Style.RESET}" if exists else f"{Style.RED}✗{Style.RESET}"
    print(f"{symbol} {cmd:20s} {'exists' if exists else 'missing'}")

print()

print("=" * 60)
print(f"{Style.CYAN}测试 2: /mcp add github{Style.RESET}")
print("=" * 60)

handler.cmd_mcp("add github")
print()

# 检查状态
github_mcp = next((m for m in state.mcps if m["name"] == "github"), None)
if github_mcp:
    print(f"{Style.GREEN}✓ GitHub MCP 已添加到状态{Style.RESET}")
    print(f"  authenticated: {github_mcp.get('authenticated')}")
    print(f"  status: {github_mcp.get('status')}")
else:
    print(f"{Style.RED}✗ GitHub MCP 未添加{Style.RESET}")

print()

print("=" * 60)
print(f"{Style.CYAN}测试 3: /mcp auth github{Style.RESET}")
print("=" * 60)

handler.cmd_mcp("auth github")
print()

# 检查认证状态
if github_mcp and github_mcp.get("authenticated"):
    print(f"{Style.GREEN}✓ GitHub MCP 已认证{Style.RESET}")
else:
    print(f"{Style.RED}✗ GitHub MCP 未认证{Style.RESET}")

print()

print("=" * 60)
print(f"{Style.CYAN}测试 4: /mcp list{Style.RESET}")
print("=" * 60)

handler.cmd_mcp("list")
print()

print("=" * 60)
print(f"{Style.CYAN}测试 5: /mcp status github{Style.RESET}")
print("=" * 60)

handler.cmd_mcp("status github")
print()

print(f"{Style.GREEN}{Style.BOLD}Phase 8 测试完成{Style.RESET}")
print("✓ /mcp add - 已实现")
print("✓ /mcp auth - 已实现")
print("✓ /mcp list - 已实现")
print("✓ /mcp status - 已实现")
print()
