# Rich 简介与核心 API

来源：<https://rich.readthedocs.io/en/stable/introduction.html>

## 概览

Rich 是一个产生终端富文本输出的 Python 库：表格、Markdown、语法高亮代码、美化打印 Python 对象等。也可作调试辅助。

## 环境

- macOS / Linux / Windows（cmd.exe + Windows Terminal 都支持）
- Python ≥ 3.8.0
- PyCharm 用户需在 run/debug 配置勾"emulate terminal"

## 安装

```bash
pip install rich
pip install -U rich
pip install "rich[jupyter]"   # Jupyter 支持
```

验证 + demo：

```bash
python -m rich
```

## 替换 print

Rich 的 `print` 与内建签名兼容：

```python
from rich import print
```

字符串 / 对象会被自动语法高亮 + 结构化排版。字符串支持内联 markup tag。

```python
>>> print("[italic red]Hello[/italic red] World!", locals())
```

不想覆盖内建：

```python
from rich import print as rprint
```

## REPL 友好

```python
>>> from rich import pretty
>>> pretty.install()
>>> ["Rich and pretty", True]
```

REPL 直接渲染 renderable：

```python
>>> from rich.panel import Panel
>>> Panel.fit("[bold yellow]Hi, I'm a Panel", border_style="red")
```

### IPython 扩展

```
In [1]: %load_ext rich
```

或 IPython 配置加 `c.InteractiveShellApp.extension = ["rich"]`。

## inspect

```python
>>> from rich import inspect
>>> from rich.color import Color
>>> color = Color.parse("red")
>>> inspect(color, methods=True)
```

> 完整 Console 与 Style 参考见官方文档的 Console / Markup / Highlighting 三页。
