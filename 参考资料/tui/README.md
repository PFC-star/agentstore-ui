## TUI 技术资料库

终端产品（Agent Store CLI / TUI 形态）参考资料汇总。**主选栈：Python + Textual + Rich**，先做虚拟交互原型，等需求收敛再决定是否切换语言。

### 目录

- `选型说明.md` — 为什么选 Textual / Rich，何时该换
- `虚拟交互骨架.md` — 一个可直接跑的 Textual 骨架 + 测试入门
- `textual/` — Textual 官方文档关键页（tutorial / widgets / layout / CSS / testing）
- `rich/` — Rich 官方文档关键页（live / progress / table / layout）
- `alternatives/` — 备选栈：Ratatui (Rust) 与 Bubble Tea (Go) 对比与代表项目
- `examples/` — 后续可放可执行的虚拟交互 demo

### 文档来源

所有 Markdown 节录自官方文档（Textual: textual.textualize.io / Rich: rich.readthedocs.io），按 MIT 许可摘录，仅作内部参考。

### 配套文档

- 选型与阶段建议参见 `选型说明.md`
- 虚拟交互（mock 数据 + 异步 sleep 模拟）骨架在 `虚拟交互骨架.md`
- Textual 测试 / 快照（适合"虚拟交互演示"）见 [`textual/testing.md`](textual/testing.md)
