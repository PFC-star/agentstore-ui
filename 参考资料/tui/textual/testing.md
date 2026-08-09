# Textual 测试

来源：<https://textual.textualize.io/guide/testing/>

## 概述

Textual 推荐用 `pytest` + `pytest-asyncio`，并设 `asyncio_mode = auto` 免去逐用例打 marker。UI 交互通过 `Pilot` 对象驱动。

## `run_test()`

`App.run_test()` 替代 `run()`，进入"无终端输出"的 headless 模式，作为异步上下文返回 `Pilot`。

## 被测应用示例

```python
from textual import on
from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, Footer


class RGBApp(App):
    CSS = """
    Screen { align: center middle; }
    Horizontal { width: auto; height: auto; }
    """

    BINDINGS = [
        ("r", "switch_color('red')", "Go Red"),
        ("g", "switch_color('green')", "Go Green"),
        ("b", "switch_color('blue')", "Go Blue"),
    ]

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Button("Red", id="red")
            yield Button("Green", id="green")
            yield Button("Blue", id="blue")
        yield Footer()

    @on(Button.Pressed)
    def pressed_button(self, event: Button.Pressed) -> None:
        assert event.button.id is not None
        self.action_switch_color(event.button.id)

    def action_switch_color(self, color: str) -> None:
        self.screen.styles.background = color
```

## 测试

```python
from rgb import RGBApp
from textual.color import Color


async def test_keys():
    app = RGBApp()
    async with app.run_test() as pilot:
        await pilot.press("r")
        assert app.screen.styles.background == Color.parse("red")

        await pilot.press("g")
        assert app.screen.styles.background == Color.parse("green")

        await pilot.press("b")
        assert app.screen.styles.background == Color.parse("blue")

        await pilot.press("x")  # 无绑定
        assert app.screen.styles.background == Color.parse("blue")


async def test_buttons():
    app = RGBApp()
    async with app.run_test() as pilot:
        await pilot.click("#red")
        assert app.screen.styles.background == Color.parse("red")

        await pilot.click("#green")
        assert app.screen.styles.background == Color.parse("green")

        await pilot.click("#blue")
        assert app.screen.styles.background == Color.parse("blue")
```

## 模拟按键

```python
await pilot.press("h", "e", "l", "l", "o")
```

每个字符串代表一次按键。非打印键用名字（`"enter"`），修饰键 `"ctrl+"`。运行 `textual keys` 查所有按键名。

## 模拟点击

```python
await pilot.click("#red")            # 选择器
await pilot.click()                  # 屏幕 (0,0)
await pilot.click(offset=(10, 5))    # 偏移
await pilot.click(Button, offset=(0, -1))  # 相对 widget 偏移
await pilot.click(Button, times=2)         # 双击
await pilot.click(Button, times=3)         # 三击
await pilot.click("#slider", control=True) # 修饰键：control / shift / meta
```

## 修改终端尺寸

```python
async with app.run_test(size=(100, 50)) as pilot:
    ...
```

默认 `(80, 24)`。

## 暂停 Pilot

```python
await pilot.pause()
await pilot.pause(delay=0.5)
```

让消息队列处理完再断言。

## 快照测试（snapshot）

```bash
pip install pytest-textual-snapshot
```

```python
def test_calculator(snap_compare):
    assert snap_compare("path/to/calculator.py")
```

首跑必失败（无基线），手动检查生成的 HTML 报告，确认无误后：

```bash
pytest --snapshot-update
```

> 文档警告：仅在人工核对报告后才更新基线，否则当前输出会被定为 ground truth。

带按键 / 自定义尺寸 / 前置驱动：

```python
def test_calculator_pressing_numbers(snap_compare):
    assert snap_compare("path/to/calculator.py", press=["1", "2", "3"])

def test_calculator(snap_compare):
    assert snap_compare("path/to/calculator.py", terminal_size=(50, 100))

def test_calculator_hover_number(snap_compare):
    async def run_before(pilot) -> None:
        await pilot.hover("#number-5")
    assert snap_compare("path/to/calculator.py", run_before=run_before)
```

HTML 报告支持历史快照对比，CI 可上传成 artifact。

## 参考

- `Pilot` API: `textual.pilot.Pilot`
- `App.run_test()`: `textual.app.App.run_test`
- 插件源码：<https://github.com/Textualize/pytest-textual-snapshot>
- Textual 自身测试：<https://github.com/Textualize/textual/tree/main/tests>
