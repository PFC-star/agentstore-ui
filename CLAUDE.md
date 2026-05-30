# CLAUDE.md

本文件定义 Claude Code 在本仓库执行任务时的**最高优先级工作约束**。

## 1) 仓库定位

本仓库为 Agent Store 的**文档型仓库**（以 PRD/架构/实施方案为主），不是业务源码仓库。

## 2) 核心参考文档与优先级（已切换到 PRD2）

出现冲突时，按以下顺序决策（越靠前优先级越高）：

1. **P0（最高）**：`项目管理/agent-store-overall-pdr(2).md`（PRD2）
2. **P1**：`项目管理/devkit产品设计文档总纲V2.md`、`项目管理/09_DevKit总纲修订策略.md`
3. **P2**：`Agent Store 系统组件规格说明（Component Spec） V1.2.md`、`Agent Store技术架构v1.3.md`、`Agent 核心组件架构.md`
4. **P3（历史参考）**：`Agent_Store_产品需求.md`、其他早期草案

### 冲突处理规则

- 若 PRD2 与旧 PRD 或旧总纲冲突：**以 PRD2 为准**。
- 若同层文档冲突：优先采用**更新时间更晚**且与 PRD2 一致者。
- 若缺少明确约束：采用最小可行实现（MVP），并在产出中显式写明假设。

## 3) Agent Store 核心语义（执行时必须保持一致）

- 双运行环境统一语义：Web（云端）+ Desktop（本地）。
- 核心对象：Agent / Session / Thread / Mode / Workspace / TDC。
- 权限治理：工作区、网络、HTTP、系统调用、文件读写、高风险工具均需治理。
- TDC 四维约束：DoD、角色约束、事实一致性、红线语义约束。

## 4) 长任务默认执行协议（重点）

当用户给出“长任务 / 复杂任务 / 端到端交付”时，默认进入以下流程，不做一次性浅尝辄止：

1. **Plan 阶段**（先收敛范围）
	- 使用 `plan-with-files` 建立任务目录与计划文档。
	- 必须拆成可验证子目标，包含输入、输出、验收标准。

2. **Execute 阶段**（持续推进）
	- 使用 `executing-plans` 按计划顺序执行并逐项打勾。
	- 每完成一个子目标即更新进度与证据。

3. **Autonomous Loop 阶段**（防中途停机）
	- 对多轮依赖任务使用 `ralph-wiggum` 持续循环，直到满足 DoD。
	- 未完成前不以“分析建议”结束，优先给可落地结果。

4. **Review 阶段**（质量收口）
	- 设计相关任务调用 `frontend-design` / `product-designer` 做质量校正。
	- 文档重构、格式转换等调用 `markdown-converter`。
	- 复杂代码或方案变更可调用 `github-deep-review`（如适用）。

## 5) 已安装 Skills（项目级）

位于 `.claude/skills/`：

- `plan-with-files`
- `writing-plans`
- `executing-plans`
- `ralph-wiggum`
- `frontend-design`
- `product-designer`
- `browser-use`
- `codex-debugging`
- `github-deep-review`
- `markdown-converter`

## 6) 产出要求（面向长任务）

- 结果必须可追溯到文档依据（优先引用 PRD2 语义）。
- 每阶段产出需包含：完成项、未完成项、风险与下一步。
- 若因权限/环境受限无法完成，给出可直接执行的替代步骤与命令。

## 7) 禁止事项

- 不得将过时文档当作最终规范覆盖 PRD2。
- 不得跳过权限治理与高风险操作确认。
- 不得在未达到 DoD 的情况下提前宣告“已完成”。
