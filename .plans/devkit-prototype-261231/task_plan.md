# Task Plan: DevKit Interactive Prototype Rewrite (Revised 2026-05-31)

**Goal**: Mac 终端可演示的 DevKit 交互原型，覆盖 J1/J2 旅程全部交互（除 `/run` 内核 mock）。

**Date**: 2026-12-31 created, 2026-05-31 revised
**Status**: in_progress

---

## 重大修订（2026-05-31）

**取消 AI mode 四档**（plan / review / auto-edit / full）。

影响：
- 设计文档：J1 旅程步骤 4/7、J2 旅程步骤 5、§10.2、§10.4、§13、§22 等需清理
- 原型代码：移除 `ai_mode` 字段、Topbar 的 `AI:xxx` 显示、`/ai mode` 路由
- 旅程脚本：所有"切到 plan 模式"/"切到 auto-edit"等表述删除
- approval 触发：从"基于 ai.mode"改为"基于动作风险等级"
- Vim 风格的 PLAN 模式（Shift+Tab 切只读浏览）**保留**，但不再与 AI 档位耦合

---

## 重新分批

### 批次 A — 核心提案/应用流 + 真实 /run（**当前**，先交付给用户验证）

**目标**：让用户在终端能体验到「输入自然语言 → AI 提案 → /apply 应用 → /run 看结果 → 看产物」这条 J1 主链路，且每步都真正可交互。

**任务清单**：
- [x] 更新 task_plan.md
- [ ] 原型代码移除 AI mode 全部痕迹（`ai_mode`、Topbar `AI:xxx`、Statusbar mode hint、PLAN 模式 toggle 中的 ai 关联）
- [ ] AppState 新增 `pending_proposal` 字段，承载"待 apply"的提案
- [ ] 命令路由器重构为 `CommandRegistry`，支持子命令（如 `/skill list` `/mcp add github`）
- [ ] `?` 前缀路由：`?<text>` 等同 `/ai <text>`；INSERT 模式下非 `/`/`@`/`!`/`#` 开头的纯文本也送给 AI（参考设计文档 §10.3）
- [ ] `/apply` `/apply --review` 命令：消费 pending_proposal，输出 ✓ applied 或逐 hunk y/n/s/a/q
- [ ] `/ai` 改写：根据 prompt 关键词产出**结构化提案**（不再直接 success），等待 `/apply`；支持 `?design / ?generate all / ?fix` 等典型示例
- [ ] `/run "<prompt>"` 接受参数 prompt
- [ ] `/run` 改为动态时序输出（textual `set_interval` / `call_later`，每步 200~600ms 间隔）
- [ ] approval 拦截框架：`pending_approval` + `[y]/[a]/[n]/[d]` 子状态机，触发条件由 handler 自定义（不依赖 ai mode）
- [ ] 基础展示命令：`/help` `/status` `/context` `/clear` `/version`
- [ ] 错误模板统一 `error()`：三段式（错误简述 / 根因 / Suggested:）
- [ ] 设计文档清理：J1 步骤 4/7、J2 步骤 5、§10.2、§10.4、§13.1 mode 相关行
- [ ] 启动验证 + 产出验证清单（验证步骤 / 期望输出 / 截屏命令）

**Acceptance**：
- App 正常启动，Topbar 不再显示 `AI:xxx`
- `/login` → `/new` → `?设计一个竞品研究 Agent` → `/apply` → `/run "industry=X keywords=Y"` 可一气呵成跑完
- `/run` 期间 Waterfall 一步步出现而非一次性输出
- `?fix` / `?generate all` 能进入 AI 提案分支
- 状态在重启后保留
- `/help` 输出完整命令清单
- 命令乱序也能跑（`/run` 在 `/login` 前给出 Suggested 引导）

---

### 批次 B — Skill / Tool / Prompt / Env / Test 完整 CRUD（待批次 A 验收后启动）
- `/skill list/new/import/validate/remove`
- `/tool list/new/validate/remove`
- `/prompt list/edit/render-preview`
- `/env set KEY=VAL`、`.trismind/.env` mock
- `/test`、`/test new <name>`、`/test --failed`、`/test --case`
- `/diff`、`/diff --since=submit`

---

### 批次 C — MCP + 完整 Submit + Review
- `/mcp add/remove/list/status/auth/test/tools/schema/logs`
- approval 拦截在 MCP 调用时弹出
- `/submit` 向导式表单（目标/版本/note/$EDITOR mock）
- `/submit --bump patch/minor/major` `--version` `--note` `--ai`
- `/review` `/review <id>` `/review --watch` Bell

---

### 批次 D — J2 离线 / 恢复 / IDE / 反馈修复
- `/offline status`、网络 toggle 命令、Topbar 离线灰
- `/ide`、`/ide <name>`、`/ide status`
- `/resume` `/resume <id>` `/resume --list`
- `/rewind` `/rewind --files`
- `/review fix <N>` `/review fix all-blockers`

---

### 批次 E — 命令补全下拉 + NORMAL 模式 + 前缀符号
- `/` 触发命令补全下拉（fzf 风格）
- `@file` 文件补全
- `!bash` 命令历史
- `#memo` 备忘
- NORMAL 模式 `jk Enter o E T / ? :` 全键位
- ex 命令 `:write :diff :open-trace :next-error :q`
- `Esc Esc` 倒回、`Ctrl+C` 二次退出、`Ctrl+D` 空退出
- Bell 通知 + Topbar badge 闪烁

---

## 当前焦点

**批次 A** 实施中。

## 设计参考文件

- 交互规范：[项目管理/devkit产品交互设计.md](项目管理/devkit产品交互设计.md)
- 当前原型：[原型/devkit_prototype.py](原型/devkit_prototype.py)
- 备份：[原型/devkit_prototype.py.backup](原型/devkit_prototype.py.backup)

## Decisions

| Decision | Rationale | Date |
|----------|-----------|------|
| 取消 AI mode 四档 | 用户决策；简化产品概念 | 2026-05-31 |
| 保留 Vim PLAN 模式但不耦合 AI | 与 AI mode 是不同概念；保留浏览态 | 2026-05-31 |
| 提案/应用流改为 `/apply` 显式确认 | 与设计文档 §10.4 对齐，去 mode 后用 apply 表达批准语义 | 2026-05-31 |
| 分 5 批次，每批可独立验收 | 降低反馈周期，配合 ralph-wiggum 循环 | 2026-05-31 |
| approval 触发从 ai.mode 改为动作风险等级 | 取消 mode 后必须有新的触发依据 | 2026-05-31 |
