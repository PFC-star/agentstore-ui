#!/usr/bin/env python3
"""
DevKit Interactive Prototype v0.4.2 — 兼容入口
============================================

实现已重构为模块化包 `devkit/`（见 devkit/app.py）。
本文件保留为入口 + 向后兼容 shim：

    python devkit_v04.py        # 启动 TUI（等价 python -m devkit.app）

旧版单文件实现保存在 devkit_v04_legacy.py。

对照规范：项目管理/devkit产品交互设计.md v0.4.2
当前主路径：
  - /run --plan 与 /run plan-* 负责计划控制；/plan 仅保留迁移提示
  - /tool mcp ... 负责 MCP 管理；/mcp 仅保留迁移提示
  - Waterfall 使用 tool_call / approval.required / approval.resolved / run_end
  - Workspace 使用 versioned/direct/readonly

兼容说明（相对 legacy）：
  - Waterfall 改为 ├─ │ └─ 树状渲染（§13.1）
  - INSERT 模式改为 readchar 逐字符行编辑器（支持实时补全 / 前缀检测）
  - 新增 @file / !bash / #memo 前缀（§3.3）
  - 新增 fzf 风命令补全下拉 + 模糊匹配 + Levenshtein 纠错（§5）
  - 新增 /run plan 控制 + Kiro 三阶段 editable plan + /approve /reject
  - 补全 NORMAL 模式键位（jk/gg/G/Enter/o/c/E/W/?）
"""

import os
import sys

# 确保能 import devkit 包（无论从哪个目录运行）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from devkit.app import DevKitApp, main          # noqa: E402
from devkit.state import AppState               # noqa: E402
from devkit.style import Style                  # noqa: E402
from devkit.commands.handlers import Handler    # noqa: E402
from devkit.ui.stream import Stream             # noqa: E402

# ---- 向后兼容别名（旧 test_*.py 用）----
# 旧测试: from devkit_v04 import DevKitApp, AppState, UI, CommandHandler, Style
CommandHandler = Handler


class UI:
    """兼容 shim：旧 UI(state) → 包装 Stream。

    旧测试调用 ui.render_topbar() / ui.add_message() / ui.messages。
    """
    def __init__(self, state):
        self.state = state
        self._stream = Stream()

    @property
    def messages(self):
        return self._stream.messages

    def add_message(self, text, msg_type="normal", is_navigable=True, **kw):
        self._stream.add(text, msg_type=msg_type, navigable=is_navigable)

    def render_topbar(self):
        from devkit.ui.topbar import render_topbar
        return render_topbar(self.state)

    def render_statusbar(self):
        from devkit.ui.statusbar import render_statusbar
        return render_statusbar(self.state)

    def clear_screen(self):
        sys.stdout.write(Style.CLEAR_SCREEN)


if __name__ == "__main__":
    main()
