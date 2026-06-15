# market-research-agent-demo

这是 DevKit v0.4.2 的预置演示项目，用于展示一个市场研究 Agent 如何从行业与竞品输入生成带来源约束的 Markdown 对照表。

## 配置边界

这个 demo 按“谁编辑、怎么编辑、逻辑职责”拆分配置。

- `metadata.yaml`：开发者主要编辑入口，只放最小产品描述和 Agent 装配入口。每个字段都带注释。
- `trismind/agent.yaml`：Agent 组件和运行装配，包含 `prompts`、`knowledge`、`skills`、`tools`、`run`、`policy` 引用、`mcp`、`tests`。它本质上仍属于 Agent，但应由 DevKit CLI/UI 修改或自动生成。
- `trismind/policy.yaml`：开发者可手动编辑的权限策略。只控制能力权限和网络策略，不控制具体工具启用，也不控制 workspace 挂载路径。
- `tools/mcp/mcp.yaml`：MCP Server 和外部工具暴露策略。
- `trismind/config.toml`：本地项目索引和 UI 默认配置。

`version` 不放在 `metadata.yaml`，提交/发布时通过版本选项生成或 bump。
`repository`、`tags`、`categories` 不放在 `metadata` 中，来源和分类/标签由平台或 SaaS 上架流程维护。
`inputs`、`outputs` 不放入 Agent 装配，因为用户输入和产物路径都可能随运行方式变化。
`tdc.yaml` 不单独保留；本 demo 只保留能力权限和网络策略。

## 推荐阅读顺序

1. 先看 `metadata.yaml`，理解开发者需要维护的最小产品信息。
2. 再看 `trismind/agent.yaml`，理解 CLI/UI 管理的 Agent 组件和运行默认值。
3. 然后看 `trismind/policy.yaml` 和 `tools/mcp/mcp.yaml`，理解能力权限、网络策略和 MCP 外部工具暴露边界。
4. 最后看 `skills/`、`tools/`、`test/cases/` 和 `workspace/output/`，分别对应能力实现、工具契约、测试用例和示例产物。

## Demo Flow

```bash
/open market-research-agent-demo
/prompt list
/prompt render-preview system
/doctor
/run --plan editable "做一份 AI 编程助手竞品分析"
行业=AI编程助手 竞品=Cursor,Copilot,Claude Code 输出=Markdown表格 维度=定位,功能,定价,亮点,官网链接
/approve design
/run step 1
/run from 2
```

## Structure

- `metadata.yaml` defines the developer-editable Agent metadata.
- `trismind/agent.yaml` groups CLI-managed Agent assembly.
- `trismind/policy.yaml` defines capability permissions and network policy.
- `tools/mcp/mcp.yaml` defines MCP server/export governance.
- `skills/` contains mature `SKILL.md` skill definitions. The editing reference is https://agentskills.io/specification.
- `skills/full-market-research-workflow/` is a complete skill example with `SKILL.md`, `agents/`, `references/`, `scripts/`, `templates/`, and `assets/`.
- `tools/` contains tool definitions and custom tool source.
- `tools/market_research_exporter/` is a complete Custom Tool example with a readable `tool.yaml`, generated schema metadata, interpreter metadata, `@tool` code-as-schema Python code, examples, tests, and developer notes.
- `prompts/` contains runtime system and user prompt templates.
- `knowledge/` contains demo-static facts used by the market research flow.
- `test/cases/` contains repeatable DevKit test cases.
- `workspace/` contains input/output/shared sample artifacts.
- `docs/config-field-reference.md` explains the current configuration shape.
