# DevKit 缺失功能完整清单

> 历史快照：本文件记录的是早期原型缺口，已不代表当前 `原型/devkit/`
> 的实现状态。当前交互实现差异与进度以
> `项目管理/DevKit交互实现差异清单_20260615.md` 和
> `.plans/devkit-interaction-implementation-260615/` 为准。
>
> 特别注意：v0.4 后不再使用顶层 `/mcp` 作为当前命令族，MCP 统一归入
> `/tool mcp ...`；独立 `/plan` 也已合入 `/run plan-*`。

## 对照交互设计文档 § 20 命令清单

### 20.1 全局命令

| 命令 | 状态 | 优先级 |
|------|------|--------|
| /login | ✅ 已实现 | - |
| /register | ❌ 缺失 | P1 |
| /logout | ✅ 已实现 | - |
| /status | ✅ 已实现 | - |
| /usage | ❌ 缺失 | P2 |
| /quota | ❌ 缺失 | P2 |
| /cost | ❌ 缺失 | P2 |
| /doctor | ✅ 已实现 | - |
| /upgrade | ❌ 缺失 | P3 |
| /ide | ❌ 缺失 | P1 |
| /ide <name> | ❌ 缺失 | P1 |
| /ide status | ❌ 缺失 | P1 |
| /search | ❌ 缺失 | P2 |
| /help | ✅ 已实现 | - |
| ? | ❌ 缺失 | P2 |
| /theme | ❌ 缺失 | P3 |
| /config | ❌ 缺失 | P2 |
| /exit | ✅ 已实现 | - |
| /quit | ❌ 缺失 | P3 |

### 20.2 项目上下文命令

| 命令 | 状态 | 优先级 |
|------|------|--------|
| /new | ✅ 已实现 | - |
| /open | ✅ 已实现 | - |
| /delete | ❌ 缺失 | P2 |
| /init | ❌ 缺失 | P2 |
| /edit | ✅ 已实现 | - |
| /build | ❌ 缺失 | P1 |
| /run | ✅ 已实现 | - |
| /test | ✅ 已实现 | - |
| /submit | ✅ 已实现 | - |
| /submit --bump | ❌ 缺失 | P1 |
| /submit --version | ❌ 缺失 | P1 |
| /submit --note | ❌ 缺失 | P1 |
| /review | ✅ 已实现 | - |
| /review <id> | ❌ 缺失 | P2 |
| /review --watch | ❌ 缺失 | P2 |
| /version | ❌ 缺失 | P2 |
| /agent page | ❌ 缺失 | P3 |

### 20.3 开发辅助

| 命令 | 状态 | 优先级 |
|------|------|--------|
| /skill list | ✅ 已实现 | - |
| /skill new | ✅ 已实现 | - |
| /skill import | ❌ 缺失 | P2 |
| /skill validate | ❌ 缺失 | P1 |
| /skill remove | ❌ 缺失 | P2 |
| /tool list | ✅ 已实现 | - |
| /tool new | ✅ 已实现 | - |
| /tool validate | ❌ 缺失 | P1 |
| /tool remove | ❌ 缺失 | P2 |
| /prompt list | ✅ 已实现 | - |
| /prompt edit | ❌ 缺失 | P2 |
| /prompt render-preview | ❌ 缺失 | P2 |
| /mcp list | ✅ 已实现 | - |
| /mcp status | ✅ 已实现 | - |
| /mcp add | ✅ 已实现 | - |
| /mcp remove | ❌ 缺失 | P2 |
| /mcp enable | ❌ 缺失 | P1 |
| /mcp disable | ❌ 缺失 | P1 |
| /mcp auth | ✅ 已实现 | - |
| /mcp test | ❌ 缺失 | P1 |
| /mcp tools | ❌ 缺失 | P2 |
| /mcp schema | ❌ 缺失 | P2 |
| /mcp logs | ❌ 缺失 | P2 |

### 20.4 Session / Run 命令

| 命令 | 状态 | 优先级 |
|------|------|--------|
| /resume | ❌ 缺失 | P0 |
| /resume <id> | ❌ 缺失 | P0 |
| /resume --list | ❌ 缺失 | P0 |
| /rewind | ❌ 缺失 | P1 |
| /rewind --files | ❌ 缺失 | P1 |
| /clear | ✅ 已实现 | - |
| /compact | ❌ 缺失 | P2 |
| /context | ❌ 缺失 | P1 |
| /copy | ❌ 缺失 | P2 |
| /diff | ✅ 已实现 | - |
| /export | ❌ 缺失 | P2 |
| /fork | ❌ 缺失 | P3 |
| /artifacts | ❌ 缺失 | P1 |
| /error | ❌ 缺失 | P1 |

### 20.5 NORMAL 模式 ex 命令

| 命令 | 状态 | 优先级 |
|------|------|--------|
| :write <path> | ❌ 缺失 | P2 |
| :diff | ❌ 缺失 | P2 |
| :open-trace | ❌ 缺失 | P2 |
| :next-error | ❌ 缺失 | P1 |
| :q | ❌ 缺失 | P1 |

---

## 统计

- **已实现**: 20 个命令
- **缺失**: 58 个命令
- **完成度**: 26%

---

## 优先级说明

- **P0**: 核心功能，必须实现（如 /resume）
- **P1**: 重要功能，影响使用体验
- **P2**: 增强功能，可后续补充
- **P3**: 可选功能

---

## 关键缺失功能

### P0（阻塞）
1. **/resume** - 恢复中断的 session（设计文档强调）
2. **/resume <id>** - 恢复指定 session
3. **/resume --list** - 列出可恢复的 session

### P1（重要）
1. **/register** - 注册账号
2. **/ide** - IDE 连接
3. **/build** - 构建项目
4. **/submit --bump/--version/--note** - 提交参数
5. **/skill validate**, **/tool validate** - 校验资源
6. **/mcp enable/disable/test** - MCP 管理增强
7. **/rewind** - 回滚操作
8. **/context** - 显示上下文
9. **/artifacts** - 列出产物
10. **/error** - 跳转到错误
11. **:next-error**, **:q** - NORMAL 模式 ex 命令

---

## 下一步执行计划

### 阶段 1: 补全 P0 命令（1-2 小时）
- [ ] 实现 /resume 系列命令
- [ ] 测试 session 恢复功能

### 阶段 2: 补全 P1 命令（3-4 小时）
- [ ] /register
- [ ] /ide 连接
- [ ] /build
- [ ] /submit 参数支持
- [ ] /skill validate, /tool validate
- [ ] /mcp enable/disable/test
- [ ] /rewind
- [ ] /context
- [ ] /artifacts
- [ ] /error
- [ ] NORMAL 模式 ex 命令

### 阶段 3: 补全 P2/P3 命令（按需）
- [ ] 其余命令

---

## 立即开始

我现在立即开始实现缺失的命令，从 P0 开始。
