# Rich Progress

来源：<https://rich.readthedocs.io/en/stable/progress.html>

## 基本用法

`Progress` 作为上下文管理器自动启停。`add_task()` 加任务，`update()` 改：

```python
import time
from rich.progress import Progress

with Progress() as progress:
    task1 = progress.add_task("[red]Downloading...", total=1000)
    task2 = progress.add_task("[green]Processing...", total=1000)
    task3 = progress.add_task("[cyan]Cooking...", total=1000)

    while not progress.finished:
        progress.update(task1, advance=0.5)
        progress.update(task2, advance=0.3)
        progress.update(task3, advance=0.9)
        time.sleep(0.02)
```

`total` 是 100% 对应的步数（字节、文件、图片…）。不用 with 就 `start()` / `stop()` + try/finally。

## 更新

`update(task, completed=N)` 直接设值，或 `advance=N` 增量。多余 kwargs 落进 `task.fields`，column 里能引用。`visible` 控制单任务显隐。

## 不确定进度

`add_task(..., start=False)` 或 `total=None` 显示脉冲动画，等知道总数后 `start_task()`。

## 其他参数

- `transient=True` 退出清除
- `auto_refresh=False` 关自动刷新（默认 10 Hz）
- `refresh_per_second=N`
- `expand=True` 撑满终端宽度
- `redirect_stdout` / `redirect_stderr`

## 列

列是位置参数，可格式串可 `ProgressColumn`。默认等价于：

```python
progress = Progress(
    TextColumn("[progress.description]{task.description}"),
    BarColumn(),
    TaskProgressColumn(),
    TimeRemainingColumn(),
)
```

扩展默认：

```python
progress = Progress(
    SpinnerColumn(),
    *Progress.get_default_columns(),
    TimeElapsedColumn(),
)
```

内建列：`BarColumn` / `TextColumn` / `TimeElapsedColumn` / `TimeRemainingColumn` / `MofNCompleteColumn` / `FileSizeColumn` / `TotalFileSizeColumn` / `DownloadColumn` / `TransferSpeedColumn` / `SpinnerColumn` / `RenderableColumn`。继承 `ProgressColumn` 写自定义。

引用自定义字段：`"extra info: {task.fields[extra]}"`。

### Table Column

```python
from time import sleep
from rich.table import Column
from rich.progress import Progress, BarColumn, TextColumn

text_column = TextColumn("{task.description}", table_column=Column(ratio=1))
bar_column = BarColumn(bar_width=None, table_column=Column(ratio=2))
progress = Progress(text_column, bar_column, expand=True)

with progress:
    for n in progress.track(range(100)):
        progress.print(n)
        sleep(0.1)
```

## 多任务

一个 `Progress` 多任务但共享列。每任务独立列就用多个 `Progress` 套在 `Live` 里。

### 嵌套

```python
from rich.progress import track
from time import sleep

for count in track(range(10)):
    for letter in track("ABCDEF", transient=True):
        print(f"Stage {count}{letter}")
        sleep(0.1)
    sleep(0.1)
```

## 上方打印

```python
with Progress() as progress:
    task = progress.add_task("twiddling thumbs", total=10)
    for job in range(10):
        progress.console.print(f"Working on job #{job}")
        run_job(job)
        progress.advance(task)
```

## 自定义渲染

```python
from rich.panel import Panel
from rich.progress import Progress

class MyProgress(Progress):
    def get_renderables(self):
        yield Panel(self.make_tasks_table(self.tasks))
```

## 文件读取

```python
import json
import rich.progress

with rich.progress.open("data.json", "rb") as file:
    data = json.load(file)
```

```python
from time import sleep
from urllib.request import urlopen
from rich.progress import wrap_file

response = urlopen("https://www.textualize.io")
size = int(response.headers["Content-Length"])

with wrap_file(response, size) as file:
    for line in file:
        print(line.decode("utf-8"), end="")
        sleep(0.1)
```

`Progress.open()` / `Progress.wrap_file()` 把单文件进度并入既有 Progress。

## Live 集成

任意多 `Progress` 都能塞到一个 `Live` 里 —— 不同列的多任务推荐这条路。仓库示例 `live_progress.py` / `dynamic_progress.py`。
