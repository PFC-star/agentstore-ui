#!/usr/bin/env python3
"""
DevKit 原型 - 最小化测试版本
用于验证输入框是否能正常工作
"""

from textual.app import App, ComposeResult
from textual.widgets import Static, Input, Header, Footer
from textual.containers import Container
from rich.text import Text

class MinimalDevKit(App):
    """最小化 DevKit 测试"""

    CSS = """
    Screen {
        background: #0a1020;
    }

    #output {
        height: 1fr;
        padding: 1 2;
        background: #0a1020;
        color: #e5eefc;
    }

    Input {
        dock: bottom;
        background: #0f172a;
        color: #e5eefc;
    }
    """

    BINDINGS = [
        ("ctrl+c", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("DevKit 最小化测试\n\n输入任何内容测试...\n", id="output")
        yield Input(placeholder="输入命令...")
        yield Footer()

    def on_mount(self):
        self.query_one(Input).focus()

    def on_input_submitted(self, event: Input.Submitted):
        output = self.query_one("#output", Static)
        value = event.value

        if value:
            # 显示输入的内容
            current = output.renderable
            if isinstance(current, str):
                new_text = current + f"\n> {value}\n"
            else:
                new_text = str(current) + f"\n> {value}\n"

            output.update(new_text)

            # 清空输入框
            event.input.value = ""

            # 处理退出命令
            if value in ["/exit", "/quit", "exit", "quit"]:
                self.exit()

if __name__ == "__main__":
    app = MinimalDevKit()
    app.run()
