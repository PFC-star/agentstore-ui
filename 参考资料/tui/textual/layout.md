# Textual Layout

来源：<https://textual.textualize.io/guide/layout/>

布局定义子 widget 在容器内的排列方式，可通过 `styles` 对象或 CSS 设置。

## Vertical（默认）

`Screen` 默认用 vertical，子 widget 自上而下：

```python
from textual.app import App, ComposeResult
from textual.widgets import Static


class VerticalLayoutExample(App):
    CSS_PATH = "vertical_layout.tcss"

    def compose(self) -> ComposeResult:
        yield Static("One", classes="box")
        yield Static("Two", classes="box")
        yield Static("Three", classes="box")
```

```css
Screen { layout: vertical; }
.box { height: 1fr; border: solid green; }
```

`1fr` 平均分配剩余高度。`Screen` 自带 `overflow-y: auto`，溢出自动出滚动条。

运行时切换：`widget.styles.layout = "vertical"`。

## Horizontal

子 widget 不会自动撑满高度，必须显式 `height: 100%`。横向溢出**不**自动出滚动条，需要 `overflow-x: auto`。

```css
Screen { layout: horizontal; }
.box { height: 100%; width: 1fr; border: solid green; }
```

## 工具容器

Textual 自带 `Vertical` / `Horizontal` / `Grid` 容器：

```python
from textual.containers import Horizontal, Vertical
from textual.widgets import Static


class UtilityContainersExample(App):
    CSS_PATH = "utility_containers.tcss"

    def compose(self) -> ComposeResult:
        yield Horizontal(
            Vertical(Static("One"), Static("Two"), classes="column"),
            Vertical(Static("Three"), Static("Four"), classes="column"),
        )
```

```css
Static {
    content-align: center middle;
    background: crimson;
    border: solid darkred;
    height: 1fr;
}
.column { width: 1fr; }
```

容器嵌套深了不好读，复杂结构推荐 grid。

## with 上下文管理器组合

容器可用作 `with` 块，更整洁：

```python
def compose(self) -> ComposeResult:
    with Horizontal():
        with Vertical(classes="column"):
            yield Static("One")
            yield Static("Two")
        with Vertical(classes="column"):
            yield Static("Three")
            yield Static("Four")
```

## Grid

把空间分成行列，`grid-size` 定义行列数：

```css
Screen {
    layout: grid;
    grid-size: 3 2;
}
.box { height: 100%; border: solid green; }
```

只给一个数则按需补行。

### 行列尺寸

```css
Screen {
    layout: grid;
    grid-size: 3;
    grid-columns: 2fr 1fr 1fr;
    grid-rows: 25% 75%;
}
```

`auto` 按内容尺寸：

```css
grid-columns: auto 1fr 1fr;
```

### 跨格

```css
#two {
    column-span: 2;
    row-span: 2;
    tint: magenta 40%;
}
```

### 间距

`grid-gutter: 1 2` —— 终端字符宽高比导致水平 gutter 通常翻倍更协调：

```css
Screen {
    layout: grid;
    grid-size: 3;
    grid-gutter: 1 2;
    background: lightgreen;
}
```

## Dock

把 widget 钉到屏幕某条边（top/right/bottom/left），脱离普通流：

```css
Header { dock: top; }
Footer { dock: bottom; }
```

常见用法：`Header` 顶 / `Footer` 底 / 侧边栏左或右。
