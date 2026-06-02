#!/usr/bin/env python3
"""
超级简单的输入测试
"""

from textual.app import App
from textual.widgets import Input

class SimpleTest(App):
    def compose(self):
        yield Input(placeholder="输入任何内容然后按 Enter...")

    def on_mount(self):
        self.query_one(Input).focus()

    def on_input_submitted(self, event):
        self.exit(message=f"你输入了: {event.value}")

if __name__ == "__main__":
    result = SimpleTest().run()
    print(result)
