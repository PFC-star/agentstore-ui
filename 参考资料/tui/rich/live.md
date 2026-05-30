# Rich Live Display

来源：<https://rich.readthedocs.io/en/stable/live.html>

`Live` 类驱动动态终端输出（进度条、状态指示器等）。把 renderable 传给 `Live`，作为上下文管理器使用。

## 基本用法

构造 + 在上下文里改 renderable：

```python
import time
from rich.live import Live
from rich.table import Table

table = Table()
table.add_column("Row ID")
table.add_column("Description")
table.add_column("Level")

with Live(table, refresh_per_second=4):
    for row in range(12):
        time.sleep(0.4)
        table.add_row(f"{row}", f"description {row}", "[red]ERROR")
```

## 整体替换

变化太剧烈不便原地改，用 `live.update()` 换整个 renderable：

```python
import random
import time
from rich.live import Live
from rich.table import Table

def generate_table() -> Table:
    table = Table()
    table.add_column("ID")
    table.add_column("Value")
    table.add_column("Status")
    for row in range(random.randint(2, 6)):
        value = random.random() * 100
        table.add_row(
            f"{row}", f"{value:3.2f}",
            "[red]ERROR" if value < 50 else "[green]SUCCESS"
        )
    return table

with Live(generate_table(), refresh_per_second=4) as live:
    for _ in range(40):
        time.sleep(0.4)
        live.update(generate_table())
```

## 关键参数

- **`screen=True`** —— 切换到备用屏幕缓冲，做"全屏 TUI"，退出还原；和 `Layout` 搭配很好
- **`transient=True`** —— 退出时清除最后一帧（默认会留）
- **`refresh_per_second`** —— 默认 4 Hz
- **`auto_refresh=False`** —— 关自动刷新，需手动 `live.refresh()` / `live.update(..., refresh=True)`
- **`redirect_stdout` / `redirect_stderr`** —— 默认开，避免普通 `print` 把显示打乱

## 垂直溢出

终端高度不够时：
- `"crop"` 截断
- `"ellipsis"`（默认）最后一行显示 `…`
- `"visible"` 全显（无法被正确清除，慎用）

非 transient 模式的最终帧自动转 visible。

## 在 Live 上方打印

`live.console.print(...)` 把消息写在动画区域上方：

```python
import time
from rich.live import Live
from rich.table import Table

table = Table()
table.add_column("Row ID")
table.add_column("Description")
table.add_column("Level")

with Live(table, refresh_per_second=4) as live:
    for row in range(12):
        live.console.print(f"Working on row #{row}")
        time.sleep(0.4)
        table.add_row(f"{row}", f"description {row}", "[red]ERROR")
```

也可 `Live(console=my_console)` 复用既有 Console。

## 嵌套

14.0.0 起，`Live` 内可再创建 `Live`，内层渲染在外层下方。

## Demo

```bash
python -m rich.live
```

仓库示例：`examples/table_movie.py`、`examples/top_lite_simulator.py`。
