#!/usr/bin/env python3
"""
LEGACY TEST - not part of v0.4.2 focused acceptance.
Uses old CommandHandler/UI shim and historical journey names.

J1 旅程完整验证测试
逐步测试每个命令，对照交互设计文档验证
"""

import sys
import os
import time
sys.path.insert(0, os.path.dirname(__file__))

from devkit_v04 import DevKitApp, AppState, UI, CommandHandler, Style

print(f"{Style.CYAN}{Style.BOLD}J1 旅程验证测试{Style.RESET}\n")
print(f"{Style.DIM}对照交互设计文档 v0.4 § 23.2{Style.RESET}\n")

# 初始化
state = AppState()
ui = UI(state)
handler = CommandHandler(state, ui)

issues = []

def test_step(step_num, title, test_func):
    """测试单个步骤"""
    print(f"\n{'='*70}")
    print(f"{Style.CYAN}步骤 {step_num}: {title}{Style.RESET}")
    print(f"{'='*70}\n")

    try:
        result = test_func()
        if result is True:
            print(f"{Style.GREEN}✓ 步骤 {step_num} 通过{Style.RESET}")
            return True
        else:
            print(f"{Style.RED}✗ 步骤 {step_num} 失败: {result}{Style.RESET}")
            issues.append((step_num, title, result))
            return False
    except Exception as e:
        print(f"{Style.RED}✗ 步骤 {step_num} 异常: {e}{Style.RESET}")
        issues.append((step_num, title, str(e)))
        return False

# ============================================================================
# 步骤 1: 首次启动 Onboarding
# ============================================================================
def test_step_1():
    """验证首次启动 banner"""
    # 检查初始状态
    if state.logged_in:
        return "初始状态应该未登录"
    if state.current_project:
        return "初始状态应该没有项目"

    # 验证 Topbar 字段
    topbar = ui.render_topbar()
    if "not logged in" not in topbar and "(no project)" not in topbar:
        return "Topbar 应显示未登录状态"

    print(f"  {Style.DIM}Topbar: {topbar[:60]}...{Style.RESET}")
    return True

test_step(1, "首次启动 Onboarding", test_step_1)

# ============================================================================
# 步骤 2: /login 登录
# ============================================================================
def test_step_2():
    """验证登录功能"""
    # 执行登录
    handler.cmd_login("alice@example.com")

    # 验证状态变化
    if not state.logged_in:
        return "/login 后应该是已登录状态"

    if state.account != "alice@example.com":
        return f"账号应为 alice@example.com，实际为 {state.account}"

    if not state.online:
        return "登录后应该是 Online 状态"

    # 验证 Topbar 更新
    topbar = ui.render_topbar()
    if "alice@example.com" not in topbar:
        return "Topbar 应显示账号"

    if "Online" not in topbar:
        return "Topbar 应显示 Online 状态"

    print(f"  {Style.GREEN}✓ 已登录: {state.account}{Style.RESET}")
    print(f"  {Style.GREEN}✓ 状态: Online{Style.RESET}")
    return True

test_step(2, "/login 登录", test_step_2)

# ============================================================================
# 步骤 3: /new 新建项目（交互式向导）
# ============================================================================
def test_step_3():
    """验证项目创建"""
    # 使用快速模式创建项目
    test_project = "/tmp/test-market-research-agent"
    handler.cmd_new(f"market-research-agent {test_project} full")

    # 验证项目创建
    if state.current_project != "market-research-agent":
        return f"当前项目应为 market-research-agent，实际为 {state.current_project}"

    if state.project_path != test_project:
        return f"项目路径不匹配"

    # 验证自动创建 session 和 workspace
    if not state.current_session:
        return "应自动创建 session"

    if not state.current_workspace:
        return "应自动创建 workspace"

    print(f"  {Style.GREEN}✓ 项目: {state.current_project}{Style.RESET}")
    print(f"  {Style.GREEN}✓ Session: {state.current_session}{Style.RESET}")
    print(f"  {Style.GREEN}✓ Workspace: {state.current_workspace} ({state.workspace_mode}){Style.RESET}")
    return True

test_step(3, "/new 新建项目", test_step_3)

# ============================================================================
# 步骤 4: /edit agent.yaml
# ============================================================================
def test_step_4():
    """验证 /edit 命令存在"""
    if not hasattr(handler, 'cmd_edit'):
        return "/edit 命令不存在"

    print(f"  {Style.GREEN}✓ /edit 命令已实现{Style.RESET}")
    print(f"  {Style.DIM}(需手动测试: 打开编辑器、保存、Schema 校验){Style.RESET}")
    return True

test_step(4, "/edit agent.yaml", test_step_4)

# ============================================================================
# 步骤 5: /skill new, /tool new, /prompt new
# ============================================================================
def test_step_5():
    """验证资源骨架生成"""
    commands = [
        ('cmd_skill', '/skill new'),
        ('cmd_tool', '/tool new'),
        ('cmd_prompt', '/prompt new'),
    ]

    for cmd_name, cmd_display in commands:
        if not hasattr(handler, cmd_name):
            return f"{cmd_display} 命令不存在"
        print(f"  {Style.GREEN}✓ {cmd_display} 已实现{Style.RESET}")

    return True

test_step(5, "/skill new, /tool new, /prompt new", test_step_5)

# ============================================================================
# 步骤 6: /doctor 环境自检
# ============================================================================
def test_step_6():
    """验证 /doctor 命令"""
    if not hasattr(handler, 'cmd_doctor'):
        return "/doctor 命令不存在"

    handler.cmd_doctor("")
    print(f"  {Style.GREEN}✓ /doctor 已执行{Style.RESET}")
    return True

test_step(6, "/doctor 环境自检", test_step_6)

# ============================================================================
# 步骤 7: /run 第一次运行
# ============================================================================
def test_step_7():
    """验证 /run 命令"""
    if not hasattr(handler, 'cmd_run'):
        return "/run 命令不存在"

    # 执行运行
    handler.cmd_run('"竞品研究: Cursor vs Copilot"')

    # 验证 Waterfall 输出
    waterfall_msgs = [msg for msg in ui.messages if msg.msg_type == "waterfall"]
    if len(waterfall_msgs) == 0:
        return "应该有 Waterfall trace 输出"

    print(f"  {Style.GREEN}✓ Waterfall trace: {len(waterfall_msgs)} 条{Style.RESET}")
    return True

test_step(7, "/run 第一次运行（Waterfall）", test_step_7)

# ============================================================================
# 步骤 8: /open 查看 artifacts
# ============================================================================
def test_step_8():
    """验证 /open 命令"""
    if not hasattr(handler, 'cmd_open'):
        return "/open 命令不存在"

    print(f"  {Style.GREEN}✓ /open 命令已实现{Style.RESET}")
    print(f"  {Style.DIM}(需手动测试: 打开文件/目录){Style.RESET}")
    return True

test_step(8, "/open 查看 artifacts", test_step_8)

# ============================================================================
# 步骤 9: /test new 固化测试
# ============================================================================
def test_step_9():
    """验证 /test 命令"""
    if not hasattr(handler, 'cmd_test'):
        return "/test 命令不存在"

    print(f"  {Style.GREEN}✓ /test 命令已实现{Style.RESET}")
    return True

test_step(9, "/test new 固化测试", test_step_9)

# ============================================================================
# 步骤 12: /mcp add 添加 MCP
# ============================================================================
def test_step_12():
    """验证 /mcp add 命令"""
    if not hasattr(handler, 'cmd_mcp'):
        return "/mcp 命令不存在"

    handler.cmd_mcp("add github")

    # 验证 MCP 已添加
    github_mcp = next((m for m in state.mcps if m["name"] == "github"), None)
    if not github_mcp:
        return "GitHub MCP 应该已添加到 state.mcps"

    print(f"  {Style.GREEN}✓ GitHub MCP 已添加{Style.RESET}")
    return True

test_step(12, "/mcp add 添加 MCP", test_step_12)

# ============================================================================
# 步骤 13: /mcp auth 鉴权
# ============================================================================
def test_step_13():
    """验证 /mcp auth 命令"""
    handler.cmd_mcp("auth github")

    # 验证认证状态
    github_mcp = next((m for m in state.mcps if m["name"] == "github"), None)
    if not github_mcp or not github_mcp.get("authenticated"):
        return "GitHub MCP 应该已认证"

    print(f"  {Style.GREEN}✓ GitHub MCP 已认证{Style.RESET}")
    return True

test_step(13, "/mcp auth 鉴权", test_step_13)

# ============================================================================
# 步骤 14: /run 带 Approval 拦截
# ============================================================================
def test_step_14():
    """验证 Approval 拦截系统"""
    if not hasattr(handler, '_request_approval'):
        return "_request_approval 方法不存在"

    print(f"  {Style.GREEN}✓ Approval 拦截系统已实现{Style.RESET}")
    print(f"  {Style.DIM}(需手动测试: /run 包含 'github' 或 'create' 关键词){Style.RESET}")
    return True

test_step(14, "/run 带 Approval 拦截", test_step_14)

# ============================================================================
# 步骤 15: /diff 查看变更
# ============================================================================
def test_step_15():
    """验证 /diff 命令"""
    if not hasattr(handler, 'cmd_diff'):
        return "/diff 命令不存在"

    handler.cmd_diff("")
    print(f"  {Style.GREEN}✓ /diff 已执行{Style.RESET}")
    return True

test_step(15, "/diff 查看变更", test_step_15)

# ============================================================================
# 步骤 16: /submit 提交审核
# ============================================================================
def test_step_16():
    """验证 /submit 命令"""
    if not hasattr(handler, 'cmd_submit'):
        return "/submit 命令不存在"

    handler.cmd_submit("")
    print(f"  {Style.GREEN}✓ /submit 已执行{Style.RESET}")
    return True

test_step(16, "/submit 提交审核", test_step_16)

# ============================================================================
# 步骤 17: /review 查看审核状态
# ============================================================================
def test_step_17():
    """验证 /review 命令"""
    if not hasattr(handler, 'cmd_review'):
        return "/review 命令不存在"

    handler.cmd_review("")
    print(f"  {Style.GREEN}✓ /review 已执行{Style.RESET}")
    return True

test_step(17, "/review 查看审核状态", test_step_17)

# ============================================================================
# 总结
# ============================================================================
print(f"\n{'='*70}")
print(f"{Style.CYAN}{Style.BOLD}J1 旅程验证总结{Style.RESET}")
print(f"{'='*70}\n")

if len(issues) == 0:
    print(f"{Style.GREEN}{Style.BOLD}✓ 所有步骤通过！{Style.RESET}\n")
else:
    print(f"{Style.RED}发现 {len(issues)} 个问题：{Style.RESET}\n")
    for step_num, title, error in issues:
        print(f"  {Style.RED}✗ 步骤 {step_num} ({title}): {error}{Style.RESET}")
    print()

print(f"{Style.CYAN}下一步：手动运行测试{Style.RESET}")
print(f"  {Style.DIM}python3 devkit_v04.py{Style.RESET}")
print()
