# Textual Tutorial

来源：<https://textual.textualize.io/tutorial/>

构建一个秒表（stopwatch）应用，覆盖 Textual 的核心概念。

## App 类

每个 Textual 应用都继承 `App`：

```python
from textual.app import App, ComposeResult
from textual.widgets import Footer, Header


class StopwatchApp(App):
    """A Textual app to manage stopwatches."""

    BINDINGS = [("d", "toggle_dark", "Toggle dark mode")]

    def compose(self) -> ComposeResult:
        """Create child widgets for the app."""
        yield Header()
        yield Footer()

    def action_toggle_dark(self) -> None:
        """An action to toggle dark mode."""
        self.theme = (
            "textual-dark" if self.theme == "textual-light" else "textual-light"
        )


if __name__ == "__main__":
    app = StopwatchApp()
    app.run()
```

要点：
- **`BINDINGS`**：按键 → 动作映射，格式 `(key, action_name, description)`。
- **`compose()`**：yield 子 widget 构建 UI。
- **`action_*` 方法**：与 BINDINGS 对应的动作。
- **`app.run()`**：进入应用模式直到 Ctrl+Q。

## 自定义 Widget

继承现有 widget 或 container：

```python
from textual.app import App, ComposeResult
from textual.containers import HorizontalGroup, VerticalScroll
from textual.widgets import Button, Digits, Footer, Header


class TimeDisplay(Digits):
    """A widget to display elapsed time."""


class Stopwatch(HorizontalGroup):
    """A stopwatch widget."""

    def compose(self) -> ComposeResult:
        yield Button("Start", id="start", variant="success")
        yield Button("Stop", id="stop", variant="error")
        yield Button("Reset", id="reset")
        yield TimeDisplay("00:00:00.00")


class StopwatchApp(App):
    BINDINGS = [("d", "toggle_dark", "Toggle dark mode")]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Footer()
        yield VerticalScroll(Stopwatch(), Stopwatch(), Stopwatch())
```

`Button` 接受 `id`（用于 CSS / 查询）和 `variant`（`"success"` / `"error"` 等默认样式）。容器 `VerticalScroll` 等接受位置参数。

## Textual CSS

样式通常写在 `.tcss` 文件，用 `CSS_PATH` 引入：

```python
class StopwatchApp(App):
    CSS_PATH = "stopwatch03.tcss"
```

```css
Stopwatch {
    background: $boost;
    height: 5;
    margin: 1;
    min-width: 50;
    padding: 1;
}

TimeDisplay {
    text-align: center;
    color: $foreground-muted;
    height: 3;
}

Button { width: 16; }

#start { dock: left; }
#stop  { dock: left; display: none; }
#reset { dock: right; }
```

选择器：
- 类型选择器（`Stopwatch`）按 widget 类匹配
- `#id` 按 id 匹配
- `.classname` 按 CSS 类匹配
- 空格 = 后代组合（`.started #start`）
- `$` 主题变量（`$boost`、`$foreground-muted` 等）

可用属性：`background` / `color` / `height` / `width` / `min-width` / `margin` / `padding` / `text-align` / `dock`（left/right）/ `display`（none/block）/ `visibility`（hidden）。

### 通过 class 切样式

```css
.started {
    background: $success-muted;
    color: $text;
}
.started TimeDisplay { color: $foreground; }
.started #start { display: none }
.started #stop  { display: block }
.started #reset { visibility: hidden }
```

## 事件处理

事件处理方法名为 `on_<event>`：

```python
def on_button_pressed(self, event: Button.Pressed) -> None:
    if event.button.id == "start":
        self.add_class("started")
    elif event.button.id == "stop":
        self.remove_class("started")
```

`add_class()` / `remove_class()` 会自动重新应用样式。

## 响应式属性 Reactive

```python
from time import monotonic

from textual.reactive import reactive
from textual.widgets import Digits


class TimeDisplay(Digits):
    start_time = reactive(monotonic)
    time = reactive(0.0)

    def on_mount(self) -> None:
        self.set_interval(1 / 60, self.update_time)

    def update_time(self) -> None:
        self.time = monotonic() - self.start_time

    def watch_time(self, time: float) -> None:
        minutes, seconds = divmod(time, 60)
        hours, minutes = divmod(minutes, 60)
        self.update(f"{hours:02,.0f}:{minutes:02.0f}:{seconds:05.2f}")
```

- `reactive(default)`：值或可调用对象作为默认
- `on_mount()`：widget 挂载时调用
- `set_interval(interval, callback)`：定时回调
- `watch_<attr>`：属性变化时触发

## 完整 Stopwatch（按钮联动定时器）

```python
class TimeDisplay(Digits):
    start_time = reactive(monotonic)
    time = reactive(0.0)
    total = reactive(0.0)

    def on_mount(self) -> None:
        self.update_timer = self.set_interval(1 / 60, self.update_time, pause=True)

    def update_time(self) -> None:
        self.time = self.total + (monotonic() - self.start_time)

    def watch_time(self, time: float) -> None:
        minutes, seconds = divmod(time, 60)
        hours, minutes = divmod(minutes, 60)
        self.update(f"{hours:02,.0f}:{minutes:02.0f}:{seconds:05.2f}")

    def start(self) -> None:
        self.start_time = monotonic()
        self.update_timer.resume()

    def stop(self) -> None:
        self.update_timer.pause()
        self.total += monotonic() - self.start_time
        self.time = self.total

    def reset(self) -> None:
        self.total = 0
        self.time = 0


class Stopwatch(HorizontalGroup):
    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id
        time_display = self.query_one(TimeDisplay)
        if button_id == "start":
            time_display.start()
            self.add_class("started")
        elif button_id == "stop":
            time_display.stop()
            self.remove_class("started")
        elif button_id == "reset":
            time_display.reset()

    def compose(self) -> ComposeResult:
        yield Button("Start", id="start", variant="success")
        yield Button("Stop", id="stop", variant="error")
        yield Button("Reset", id="reset")
        yield TimeDisplay()
```

## 动态挂载/移除

```python
class StopwatchApp(App):
    CSS_PATH = "stopwatch.tcss"
    BINDINGS = [
        ("d", "toggle_dark", "Toggle dark mode"),
        ("a", "add_stopwatch", "Add"),
        ("r", "remove_stopwatch", "Remove"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Footer()
        yield VerticalScroll(Stopwatch(), Stopwatch(), Stopwatch(), id="timers")

    def action_add_stopwatch(self) -> None:
        new_stopwatch = Stopwatch()
        self.query_one("#timers").mount(new_stopwatch)
        new_stopwatch.scroll_visible()

    def action_remove_stopwatch(self) -> None:
        timers = self.query("Stopwatch")
        if timers:
            timers.last().remove()
```

DOM 查询：
- `query_one(selector)` 单个匹配
- `query(selector)` 返回 `DOMQuery`，可链式 `.last()` / `.remove()`
- `scroll_visible()` 滚动到可见

## 关键概念汇总

- **App 架构**：继承 `App`，定义 `compose()`、`BINDINGS`、`action_*`
- **Widget**：继承 `Digits` 等内建 widget，或继承 `HorizontalGroup` / `VerticalScroll` 等容器
- **CSS**：`.tcss` + `CSS_PATH`；类型 / `#id` / `.class` / 后代 选择器；`$` 主题变量
- **事件**：`on_button_pressed` / `on_mount` 等
- **绑定**：`BINDINGS` 把按键映射到 action
- **响应式**：`reactive(default)` + `watch_<attr>`
- **定时**：`set_interval()` 返回 `Timer`，可 `pause()` / `resume()`
- **动态 UI**：`mount()` / `remove()` + `query_one()` / `query()`
