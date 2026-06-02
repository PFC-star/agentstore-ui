"""交互式组件：Selector（方向键选择）/ PathSelector / Wizard。

§22 约束 5：所有 Choose 数字菜单改用方向键 / jk + Enter，数字键作快捷。
这些组件需要 TTY（readchar），运行时用；headless 测试不覆盖交互循环。
"""

from typing import List, Tuple, Optional, Any
from pathlib import Path
from ..style import Style, Color


class Selector:
    """方向键选择器。options: [(label, value, desc), ...]"""

    def __init__(self, options: List[Tuple], title: str = ""):
        self.options = options
        self.title = title
        self.selected = 0

    def render(self) -> str:
        lines = []
        if self.title:
            lines.append(f"\n{Color.cyan()}{Style.BOLD}{self.title}{Style.RESET}\n")
        for i, opt in enumerate(self.options):
            label, value, desc = (opt + ("",))[:3]
            if i == self.selected:
                lines.append(f"  {Color.green()}▸ ●{Style.RESET} {Color.green()}{Style.BOLD}{label}{Style.RESET}")
            else:
                lines.append(f"    ○ {Style.DIM}{label}{Style.RESET}")
            if desc:
                lines.append(f"      {Style.DIM}{desc}{Style.RESET}")
        lines.append(f"\n{Style.DIM}↑↓/jk move    Enter confirm    Esc cancel    1-{len(self.options)} quick{Style.RESET}")
        return "\n".join(lines)

    def run(self) -> Optional[Any]:
        import readchar
        print(Style.HIDE_CURSOR, end="")
        try:
            while True:
                print(Style.CLEAR_SCREEN, end="")
                print(self.render())
                key = readchar.readkey()
                if key in (readchar.key.UP, "k"):
                    self.selected = (self.selected - 1) % len(self.options)
                elif key in (readchar.key.DOWN, "j"):
                    self.selected = (self.selected + 1) % len(self.options)
                elif key in (readchar.key.ENTER, "\r", "\n"):
                    return self.options[self.selected][1]
                elif key.isdigit() and 1 <= int(key) <= len(self.options):
                    return self.options[int(key) - 1][1]
                elif key in (readchar.key.ESC, "\x1b"):
                    return None
        finally:
            print(Style.SHOW_CURSOR, end="")


class Wizard:
    """多步表单向导。"""

    def __init__(self, title: str):
        self.title = title
        self.steps: List[dict] = []
        self.results: dict = {}

    def add(self, name: str, prompt: str, kind: str, **kw):
        self.steps.append({"name": name, "prompt": prompt, "kind": kind, **kw})
        return self

    def run(self) -> Optional[dict]:
        print(Style.CLEAR_SCREEN, end="")
        print(f"{Color.cyan()}{Style.BOLD}{self.title}{Style.RESET}\n")
        for i, step in enumerate(self.steps):
            print(f"{Style.DIM}Step {i+1}/{len(self.steps)}{Style.RESET}")
            print(f"{Style.BOLD}{step['prompt']}{Style.RESET}\n")
            kind = step["kind"]
            if kind == "select":
                sel = Selector(step["options"], "")
                r = sel.run()
                if r is None:
                    return None
                self.results[step["name"]] = r
            elif kind == "input":
                default = step.get("default", "")
                hint = f" [{default}]" if default else ""
                try:
                    val = input(f"{Color.green()}▸{Style.RESET}{hint} ").strip()
                except EOFError:
                    return None
                if not val and default:
                    val = default
                if not val and step.get("required", True):
                    print(f"{Color.red()}✗ Required field{Style.RESET}")
                    return None
                self.results[step["name"]] = val
            print()
        return self.results
