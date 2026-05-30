# Ratatui（Rust）

官方：<https://ratatui.rs/>
仓库：<https://github.com/ratatui-org/ratatui>

## 适用场景

- 需要冷启动 < 100ms 的 CLI
- 需要单二进制零依赖分发
- 团队 Rust 主栈，或与 codex-rs（本仓库 codex-debugging skill 涉及）共生

## 心智模型

- **immediate-mode** 渲染：每帧由 `Frame::render_widget()` 重绘，不维持 widget 树
- 终端后端：默认 `crossterm`（跨平台），可选 `termion` / `termwiz`
- 状态由你自己持有（结构体 + 事件循环）

## 最小骨架

```rust
use std::io;
use crossterm::{
    event::{self, DisableMouseCapture, EnableMouseCapture, Event, KeyCode},
    execute,
    terminal::{disable_raw_mode, enable_raw_mode, EnterAlternateScreen, LeaveAlternateScreen},
};
use ratatui::{
    backend::CrosstermBackend,
    widgets::{Block, Borders, Paragraph},
    Terminal,
};

fn main() -> io::Result<()> {
    enable_raw_mode()?;
    let mut stdout = io::stdout();
    execute!(stdout, EnterAlternateScreen, EnableMouseCapture)?;
    let backend = CrosstermBackend::new(stdout);
    let mut terminal = Terminal::new(backend)?;

    loop {
        terminal.draw(|f| {
            let size = f.size();
            let block = Block::default().title("Hello").borders(Borders::ALL);
            let para = Paragraph::new("press q to quit").block(block);
            f.render_widget(para, size);
        })?;

        if let Event::Key(key) = event::read()? {
            if key.code == KeyCode::Char('q') { break; }
        }
    }

    disable_raw_mode()?;
    execute!(terminal.backend_mut(), LeaveAlternateScreen, DisableMouseCapture)?;
    terminal.show_cursor()?;
    Ok(())
}
```

## 内建 Widget

`Block` / `Paragraph` / `List` / `Table` / `Tabs` / `Gauge` / `Sparkline` / `Chart` / `BarChart` / `Canvas` / `Clear` / `Scrollbar`。

## 代表项目

- **gitui** — Git TUI <https://github.com/extrawurst/gitui>
- **bottom** — 类 htop <https://github.com/ClementTsang/bottom>
- **yazi** — 文件管理 <https://github.com/sxyazi/yazi>
- **codex-rs / Codex CLI** — 与本仓库 codex-debugging skill 关联

## 与 Textual 的关键差异

| | Ratatui | Textual |
|---|---|---|
| 范式 | immediate mode | retained DOM |
| 样式 | 代码内 `Style` 结构 | `.tcss` 文件 + 选择器 |
| 异步 | tokio（自管） | asyncio + Worker（内建） |
| 测试 | 较弱 | Pilot + 快照 |
| 编译/迭代 | 秒级编译 | 即改即跑 |

> 原型期不要选 Ratatui 除非你已经是 Rust 团队。
