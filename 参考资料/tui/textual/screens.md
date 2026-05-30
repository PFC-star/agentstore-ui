# Textual Screens（精简）

来源：<https://textual.textualize.io/guide/screens/>（自动抓取失败，本文件按文档主流用法手写整理，使用前以官方为准）

## 基本概念

一个 `Screen` 是一组 widget 的容器，应用同一时刻只显示栈顶的 screen。新建一个就 `class MyScreen(Screen)`。

```python
from textual.app import App, ComposeResult
from textual.screen import Screen
from textual.widgets import Header, Footer, Label


class HomeScreen(Screen):
    BINDINGS = [("s", "app.push_screen('settings')", "Settings")]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Label("Home")
        yield Footer()


class SettingsScreen(Screen):
    BINDINGS = [("escape", "app.pop_screen", "Back")]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Label("Settings")
        yield Footer()


class MyApp(App):
    SCREENS = {"settings": SettingsScreen}

    def on_mount(self) -> None:
        self.push_screen(HomeScreen())
```

## 栈管理 API

| 方法 | 作用 |
|---|---|
| `push_screen(screen)` | 入栈，新 screen 显示在最上层 |
| `pop_screen()` | 出栈，回到上一个 |
| `switch_screen(screen)` | 替换栈顶 |
| `install_screen(screen, name=...)` | 注册命名 screen，可在 `BINDINGS` 里用 `app.push_screen('name')` |
| `SCREENS = {"name": ScreenClass}` | 类级声明，等价于批量 install |

## ModalScreen（模态对话框）

继承 `ModalScreen[T]`，泛型参数是 `dismiss(value)` 返回的值类型。父级用 `await push_screen(modal)` 拿返回值，或传 callback。

```python
from textual.screen import ModalScreen
from textual.containers import Grid
from textual.widgets import Button, Label


class ConfirmScreen(ModalScreen[bool]):
    DEFAULT_CSS = """
    ConfirmScreen { align: center middle; }
    #dialog {
        grid-size: 2;
        grid-gutter: 1 2;
        padding: 1 2;
        width: 60;
        height: 11;
        border: thick $accent;
        background: $surface;
    }
    """

    def compose(self) -> ComposeResult:
        yield Grid(
            Label("Are you sure?", id="question"),
            Button("Yes", variant="primary", id="yes"),
            Button("No", variant="error", id="no"),
            id="dialog",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")


# 调用方
async def action_quit(self) -> None:
    confirmed = await self.push_screen_wait(ConfirmScreen())
    if confirmed:
        self.exit()
```

或用回调：

```python
self.push_screen(ConfirmScreen(), callback=self.on_confirm)

def on_confirm(self, value: bool) -> None: ...
```

## Screen 级 BINDINGS

`BINDINGS` 写在 `Screen` 上时，只在该 screen 处于栈顶时生效 —— 比把所有键塞到 App 上更整洁。

## 常见用法（Agent Store 场景）

- `HomeScreen` —— Agent 列表 + 入口
- `SessionScreen` —— 单一 Session 的对话/工具调用
- `WorkspaceSwitchScreen` —— 切换 Workspace 的 ModalScreen
- `TDCInspectorScreen` —— 查看四维约束的 ModalScreen，关闭后回到原界面
- `ConfirmScreen` —— 高风险动作（删除 Session / 切换权限）的二次确认
