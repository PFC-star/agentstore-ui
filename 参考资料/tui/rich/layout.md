# Rich Layout

来源：<https://rich.readthedocs.io/en/stable/layout.html>

`Layout` 把终端分成独立区域。和 `Live` 搭配做全屏 TUI，单独用也行。

## 构造

```python
from rich import print
from rich.layout import Layout

layout = Layout()
print(layout)
```

## 切分

`split_column()` 上下，`split_row()` 左右。`name` 用于后续 `layout["name"]` 取回：

```python
layout.split_column(
    Layout(name="upper"),
    Layout(name="lower")
)
print(layout)
```

```python
layout["lower"].split_row(
    Layout(name="left"),
    Layout(name="right"),
)
print(layout)
```

任意嵌套。

## 内容

构造首参或 `update()`：

```python
from rich.panel import Panel

layout["right"].split(
    Layout(Panel("Hello")),
    Layout(Panel("World!"))
)

layout["left"].update(
    "The mystery of life isn't a problem to solve, but a reality to experience."
)
print(layout)
```

## 尺寸

固定大小：

```python
layout["upper"].size = 10
```

比例（默认 1）：

```python
layout["upper"].size = None
layout["upper"].ratio = 2
```

最小：

```python
layout["lower"].minimum_size = 10
```

## 显隐

```python
layout["upper"].visible = False
layout["upper"].visible = True
```

## 调试

```python
print(layout.tree)
```

## Live 集成

全屏 TUI 完整示例：<https://github.com/willmcgugan/rich/blob/master/examples/fullscreen.py>
