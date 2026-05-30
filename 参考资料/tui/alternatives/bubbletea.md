# Bubble Tea（Go）

官方：<https://github.com/charmbracelet/bubbletea>
配套：
- **Bubbles** 组件库 <https://github.com/charmbracelet/bubbles>
- **Lip Gloss** 样式 DSL <https://github.com/charmbracelet/lipgloss>
- **Glamour** Markdown 渲染 <https://github.com/charmbracelet/glamour>
- **Huh** 表单 <https://github.com/charmbracelet/huh>

## 适用场景

- 团队 Go 主栈
- 想参考 lazygit / gh dash / glow / soft-serve 等成熟 TUI 产品形态
- 需要单二进制分发

## 心智模型

The Elm Architecture（TEA）：

```
            ┌──────────────────────┐
            │      Model (state)   │
            └────────▲─────────────┘
                     │
                     │ Update(msg) → (newModel, Cmd)
                     │
            ┌────────┴─────────────┐
            │   View(model) → str  │
            └──────────────────────┘
```

每个 Bubble Tea 程序实现 `Init() Cmd`、`Update(msg) (Model, Cmd)`、`View() string`。所有 IO 都通过 `Cmd` 异步。

## 最小骨架

```go
package main

import (
    "fmt"
    tea "github.com/charmbracelet/bubbletea"
)

type model struct{ count int }

func (m model) Init() tea.Cmd { return nil }

func (m model) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
    if k, ok := msg.(tea.KeyMsg); ok {
        switch k.String() {
        case "q", "ctrl+c":
            return m, tea.Quit
        case "+":
            m.count++
        case "-":
            m.count--
        }
    }
    return m, nil
}

func (m model) View() string {
    return fmt.Sprintf("count: %d (q to quit)\n", m.count)
}

func main() {
    if _, err := tea.NewProgram(model{}).Run(); err != nil {
        panic(err)
    }
}
```

## 代表项目

- **lazygit** — Git TUI <https://github.com/jesseduffield/lazygit>
- **gh dash** — GitHub PR/Issues TUI <https://github.com/dlvhdr/gh-dash>
- **glow** — Markdown 渲染器 <https://github.com/charmbracelet/glow>
- **soft-serve** — Git server TUI <https://github.com/charmbracelet/soft-serve>

## 与 Textual 的关键差异

| | Bubble Tea | Textual |
|---|---|---|
| 范式 | The Elm Architecture | 事件驱动 + 反应式属性 |
| 样式 | Lip Gloss DSL（Go 代码） | `.tcss` 选择器 |
| 异步 | `tea.Cmd` + goroutine | asyncio Worker |
| 组件 | Bubbles / Huh / Glamour | 内建 30+ widget |
| 学习成本 | 中（要懂 TEA） | 低（接近浏览器开发） |

> 选 Bubble Tea 的常见动机是"用一个语言写完前后端"或被 charmbracelet 的视觉打动。但纯做虚拟交互原型，Textual 仍然更快。
