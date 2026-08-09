# Rich Tables

来源：<https://rich.readthedocs.io/en/stable/tables.html>

## 核心流程

`Table` → `add_column()` → `add_row()` → `Console.print()`：

```python
from rich.console import Console
from rich.table import Table

table = Table(title="Star Wars Movies")

table.add_column("Released", justify="right", style="cyan", no_wrap=True)
table.add_column("Title", style="magenta")
table.add_column("Box Office", justify="right", style="green")

table.add_row("Dec 20, 2019", "Star Wars: The Rise of Skywalker", "$952,110,690")
table.add_row("May 25, 2018", "Solo: A Star Wars Story", "$393,151,347")
table.add_row("Dec 15, 2017", "Star Wars Ep. V111: The Last Jedi", "$1,332,539,889")
table.add_row("Dec 16, 2016", "Rogue One: A Star Wars Story", "$1,332,439,889")

console = Console()
console.print(table)
```

列宽自动算，终端窄时换行。单元格可放任意 Rich renderable，包括嵌套表。

## 构造选项

- `title` / `caption` —— 标题/说明；`title_style` / `caption_style` / `title_justify` / `caption_justify`
- `width` / `min_width` —— 设 `width` 关闭自动
- `box` —— `rich.box` 预设，或 `None` 去边框
- `safe_box` —— 强制 ASCII 边框
- `padding` / `collapse_padding` / `pad_edge` —— 单元格间距
- `expand` —— 撑满
- `show_header` / `show_footer` / `show_edge` / `show_lines` / `leading`
- `style` / `row_styles` / `header_style` / `footer_style` / `border_style` —— `row_styles=["dim", ""]` 出斑马纹
- `highlight` —— 自动高亮单元内容

## 位置传列

```python
from rich.table import Column, Table
table = Table(
    "Released",
    "Title",
    Column(header="Box Office", justify="right"),
    title="Star Wars Movies"
)
```

## 列选项

- `header_style` / `footer_style` / `style` —— 例：`"on green"` 背景
- `justify` —— `"left"` / `"center"` / `"right"` / `"full"`
- `vertical` —— `"top"` / `"middle"` / `"bottom"`
- `width` / `min_width` / `max_width`
- `ratio` —— 比例尺寸
- `no_wrap` / `highlight`

按单元格垂直对齐：

```python
table.add_row(Align("Title", vertical="middle"))
```

## 边框

```python
from rich import box
table = Table(title="Star Wars Movies", box=box.MINIMAL_DOUBLE_HEAD)
```

`box=None` 完全去边框。默认表头下有一条线。`show_lines=True` 全部行间加线；`add_section()` 或 `add_row(end_section=True)` 单独加分隔。

## Expand 与 Grid

`expand=True` 拉满宽度。`Table.grid()` 做无边框无表头的纯布局表：

```python
from rich import print
from rich.table import Table

grid = Table.grid(expand=True)
grid.add_column()
grid.add_column(justify="right")
grid.add_row("Raising shields", "[bold magenta]COMPLETED [green]:heavy_check_mark:")

print(grid)
```

## 空表

无列时打印一行空。动态构建注意守护：

```python
if table.columns:
    print(table)
else:
    print("[i]No data...[/i]")
```
