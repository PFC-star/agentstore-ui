# devkit 产品交互设计

版本：v0.3  
日期：2026-05-31  
状态：初步交互设计重构版  

> 说明：本文以当前产品讨论结论为准，不强依赖旧版总纲流程。后续如需新增大的功能模块或重排主流程，需要先单独确认后再写入本文档。

---

## 1. 设计边界与原则

### 1.1 当前确认的主流程

DevKit 面向开发者的核心路径调整为：

```text
trismind 启动
  → 在线/离线模式判断
  → 登录或离线进入
  → 欢迎页
  → 新建/打开/删除项目
  → 项目主页
  → configure
  → develop / AI mode / IDE 编辑
  → build
  → run
  → test
  → submit
  → review status
  → update
```

### 1.2 本版明确不做的内容

- 不设置独立打包步骤。
- 不设置独立项目库链接步骤。
- 不提供 `check` 流程。
- 不要求 `submit` 前必须 `test` 通过。
- 不提供 skill 发布能力。
- 不提供 skill 市场能力。
- 不提供 workspace 超时、清理、存储超时提示流程。
- 暂不做多人协作功能。
- 暂不展开身份分层管理。
- 暂不提供反馈复现能力。
- `config` 暂不做页面化配置，仅作为保留命令或保留字段。

### 1.3 命令位置原则

很多命令不是严格属于“欢迎页 / 项目页 / session 页”的某一类，而是根据上下文可用：

- 全局命令：任何时候都可以输入，但部分命令需要在线。
- 项目上下文命令：需要当前已进入某个项目。
- session 上下文命令：需要当前存在或进入某个 session。
- 运行中命令：只在 `run` 执行过程中有特殊语义。

如果命令当前上下文不可用，需要给出清晰提示，而不是静默失败。

### 1.4 命令高亮与可用性提示

终端 UI 需要通过“是否高亮”提前告诉开发者：当前输入是否会被识别为有效命令。

- 当前上下文中存在且可用的命令：高亮显示，并可展示自动补全说明。
- 命令存在但当前上下文不可用：不按可执行命令高亮，可在输入后提示为什么当前不可用。
- 命令不存在：不高亮，按普通文本处理；如果用户回车执行，则提示命令不存在。
- 离线模式下不可用的在线命令：不高亮或弱化显示，并说明需要在线登录。

示例：

```text
> /test
  ↑ 高亮：当前在项目上下文中，命令可用

> /submit
  ↑ 离线模式下不高亮：submit 需要在线登录

> /unknown
  ↑ 不高亮：不是已注册命令

Command not found: /unknown
Reason: this command is not registered in current DevKit command set.
```

这样开发者在输入阶段即可通过视觉反馈判断命令是否有效，不需要等到执行后才知道。

---

## 2. 在线模式与离线模式

### 2.1 模式判断

开发者打开终端输入：

```text
trismind
```

启动后先判断：

1. 是否有本地有效登录态。
2. 当前网络是否可访问开发者中心 SaaS。
3. 用户是否显式选择离线进入。

### 2.2 在线模式

在线模式可以使用：

- 登录 / 注册。
- SaaS 开发者中心页面跳转。
- 云端项目下载。
- review status 查询。
- submit。
- token / quota / usage 查询。
- 需要云端账号、云端权限或远端服务的 MCP 鉴权。
- Agent / DevKit / Core 更新检查。

### 2.3 离线模式

离线模式下可以不登录进入。

离线模式可用：

- 打开本地项目。
- 新建本地项目。
- 本地初始化。
- 本地文件编辑。
- IDE 连接。
- 本地 build。
- 本地 test。
- 本地 run（仅限不依赖在线鉴权和远端服务的能力）。
- 查看本地 session、trace、artifact。
- 使用本地可用的 AI mode 或本地配置的模型能力。

离线模式不可用或受限：

- 登录 / 注册。
- submit。
- review status。
- 云端项目下载。
- token / quota / usage 的实时查询。
- 依赖远端鉴权的 MCP。
- 需要 SaaS 的项目元数据同步。

离线模式提示示例：

```text
TrisMind DevKit is running in Offline Mode.

Available:
  - local project open/create
  - local build/run/test
  - local trace/artifact view

Unavailable:
  - submit
  - review status
  - cloud project download

Type /login when network is available.
```

---

## 3. 登录与注册流程

### 3.1 未登录时启动

开发者输入 `trismind` 后，如果当前没有登录态且网络可用：

```text
Welcome to TrisMind DevKit

You are not signed in.

Choose an action:
  1. Login via Developer Center
  2. Register via Developer Center
  3. Continue Offline

> _
```

注意：终端内不直接提供第三方登录选项。终端只负责打开开发者中心 SaaS 页面，具体登录方式由 SaaS 页面提供。

### 3.2 主动登录

开发者可以在任意位置输入：

```text
/login
```

终端行为：

1. 打开开发者中心 SaaS 登录页。
2. 终端显示等待状态。
3. SaaS 完成登录后回到终端。
4. 终端自动刷新账号、权限、额度、项目列表。

示例：

```text
Opening Developer Center login page...

Waiting for browser authentication...

✓ Login successful
Account: dev@example.com
Mode: online
```

### 3.3 主动注册

开发者可以输入：

```text
/register
```

终端行为：

1. 打开开发者中心 SaaS 注册页。
2. 注册完成后页面提示是否立即登录。
3. 终端进入等待登录状态。
4. 如果用户未操作，3 秒后默认跳转登录页。

### 3.4 登录安全注意事项

- 登录 token 不直接暴露在终端输出中。
- Web 登录回到终端时，应采用安全回调机制，避免把 token 明文拼在 URL 中。
- 本地 token 存储应使用系统安全存储能力或加密文件。
- 长时间运行时，如果 token 即将过期，应优先自动刷新；刷新失败再提示用户重新登录。

---

## 4. 欢迎页

登录成功或离线进入后显示欢迎页。

```text
┌──────────────────────────────────────────────────────────────┐
│ TrisMind DevKit                                               │
├──────────────────────────────────────────────────────────────┤
│ Account: dev@example.com                                      │
│ Mode: Online                                                  │
│ Agent Core: v0.8.2                                            │
│ DevKit: v0.5.1                                                │
│ IDE: VS Code connected                                        │
├──────────────────────────────────────────────────────────────┤
│ What would you like to do?                                    │
│                                                              │
│  1. New Project                                               │
│  2. Open Project                                              │
│  3. Delete Project                                            │
│  4. Search                                                    │
│  5. Usage / Quota                                             │
│  6. Help                                                      │
│                                                              │
│ Or type a command: /login /ide /doctor /upgrade /help         │
└──────────────────────────────────────────────────────────────┘
```

### 4.1 欢迎页可用动作

- 新建项目。
- 打开项目。
- 删除项目。
- 搜索项目、agent、session。
- 查看额度与使用情况。
- 查看帮助。
- 登录 / 登出。
- 连接 IDE。
- 检查环境。
- 更新 DevKit / Agent Core。

### 4.2 IDE 连接

IDE 可以在进入 `trismind` 后的任何时候连接，不限定在欢迎页。

命令示例：

```text
/ide
/ide vscode
/ide status
```

行为：

- 如果检测到 VS Code / Cursor / JetBrains 等支持项，列出可连接目标。
- 如果已连接，显示当前 IDE 状态。
- 如果未连接，仍允许继续使用终端能力。

---

## 5. 项目入口流程

### 5.1 新建项目

用户选择 `New Project` 或输入：

```text
/new
```

交互：

```text
Project name: market-research-agent
Project path: /Users/dev/projects/market-research-agent

Directory already exists and is not empty.

Choose:
  1. Use existing directory
  2. Initialize only missing files
  3. Overwrite DevKit files
  4. Cancel
```

注意：

- 不能默认覆盖开发者已有文件。
- 如果只补齐缺失文件，要输出写入清单。
- 空项目创建后默认完成最小初始化。

### 5.2 打开项目

用户选择 `Open Project` 或输入：

```text
/open
/open market-research-agent
```

项目列表建议：

```text
Recent Projects

  ● market-research-agent      local      /Users/dev/projects/market-research-agent
  ● code-review-agent          cloud      not downloaded
  ○ old-demo-agent             missing    /Users/dev/old-demo-agent
  + Enter project name or path
```

状态说明：

- `local`：本地存在，可直接打开。
- `cloud`：云端存在，本地不存在；选择后需要输入下载路径。
- `missing`：历史记录中存在，但本地文件已被手动删除；显示为弱化状态。
- 通过 DevKit 删除的项目不再出现在普通最近列表中。

### 5.3 删除项目

删除项目需要明确范围：

```text
Delete Project: market-research-agent

Choose delete scope:
  1. Remove from recent list only
  2. Delete local files
  3. Delete cloud project
  4. Cancel
```

注意：

- 删除本地文件需要二次确认路径。
- 删除云端项目需要更强确认，例如输入项目名。
- 删除最近记录不影响真实文件。

---

## 6. 项目主页

选择项目后进入项目主页。

```text
┌──────────────────────────────────────────────────────────────┐
│ TrisMind Project: market-research-agent                       │
├──────────────────────────────────────────────────────────────┤
│ Path: /Users/dev/projects/market-research-agent               │
│ Mode: Online                                                  │
│ IDE: VS Code connected                                        │
│ Current Session: none                                         │
│ Current Workspace: none                                       │
├──────────────────────────────────────────────────────────────┤
│ Common actions                                                │
│                                                              │
│  /init        Initialize or repair DevKit structure           │
│  /configure   Validate and edit config files manually         │
│  /ide         Connect or open IDE                             │
│  /ai          Enter AI mode                                   │
│  /build       Build current agent                             │
│  /run         Run agent                                       │
│  /test        Run tests from test folder                      │
│  /submit      Submit current project                          │
│  /status      Show project/session/account status             │
│  /search      Search project, session, trace, artifact         │
│  /help        Show commands                                   │
└──────────────────────────────────────────────────────────────┘
```

### 6.1 configure

`configure` 不是页面化配置中心，当前仅表示：

- 检查并提示 `agent.yaml`、工具声明、skill 声明、test 目录等是否存在。
- 允许开发者用 IDE 或系统编辑器打开配置文件。
- `config` 页面化能力保留，不作为当前交互重点。

命令示例：

```text
/configure
/configure open agent.yaml
```

---

## 7. 开发流程

### 7.1 手动编辑

开发者可以直接用 IDE 或任意编辑器编辑项目文件。

```text
/ide vscode
/open-file agent.yaml
/open-folder
```

### 7.2 AI mode

AI mode 是 DevKit 提供的一个 CLI 工具能力，可以在多个位置随时调用，不要设计成复杂的大流程内部步骤。

入口：

```text
/ai
/ai "帮我补一个 skill，用于整理竞品来源"
trismind ai
```

AI mode 能力：

- 辅助写 skill。
- 辅助写 tool。
- 辅助写 prompt。
- 辅助生成 test 样例。
- 辅助解释错误。
- 辅助修改项目文件。

注意：

- AI 修改文件前应展示 diff 或变更摘要。
- 高风险写操作应确认。
- `@` 可以引用文件路径。
- `!` 可以进入 bash mode，例如 `! pwd`。
- AI mode 可以在欢迎页、项目页、session 中调用，但具体能力取决于当前上下文。

### 7.3 Skill / Tool / Prompt 本地管理

当前只做本地开发与导入，不做发布与市场。

建议命令：

```text
/skill list
/skill new
/skill import <path>
/skill validate

/tool list
/tool new
/tool validate

/prompt open
/prompt render-preview
```

本地导入冲突处理：

```text
Skill "source_cleaner" already exists.

Choose:
  1. Rename imported skill
  2. Replace local skill
  3. Keep both with suffix
  4. Cancel
```

---

## 8. Build / Run / Session / Workspace

### 8.1 build

开发过程中可手动 build。

```text
/build
/build --verbose
```

run 前会自动触发必要 build。

### 8.2 run

```text
/run
/run --session new --workspace new
/run --session sess_042 --workspace ws_008 --workspace-mode append
/run --session new --workspace ws_008 --workspace-mode write
```

run 需要明确挂靠：

- workspace。
- session。
- run 参数。

### 8.3 workspace 挂靠

workspace 模式：

- `append`：追加内容或生成新版本，保留历史版本。
- `write`：覆盖写入，视为重新生成当前 workspace 内容。

选择示例：

```text
Select workspace:

  1. New workspace
  2. ws_008  last used 2h ago  artifacts: 12
  3. ws_003  last used yesterday artifacts: 4

Workspace mode:
  1. append
  2. write
```

注意：

- 本版不做 workspace 超时逻辑。
- 本版不做 workspace 自动清理逻辑。
- 如果 `write` 会覆盖当前产物，需要明确提示。

### 8.4 session 挂靠

session 可新建，也可复用旧 session。

```text
Select session:

  1. New session
  2. sess_042  context: 41%  workspace: ws_008
  3. sess_017  context: 78%  workspace: missing
```

注意：

- 复用旧 session 时，需要显示 context 使用量。
- 如果旧 session 关联的 workspace 不存在，仍可保留上下文，但产物不可用。
- 如果 context 占用过高，需要提示 `/compact`。

### 8.5 运行中断

终止方式：

- `Ctrl+C`
- `/exit`
- 命令模式下输入 `exit`

终止后如果存在部分写入，需要显示：

```text
Run interrupted.

Workspace state: partial writes detected
Trace saved: .trismind/runs/run_20260531_001/trace.jsonl

Choose:
  1. Keep partial outputs
  2. Revert files touched in this run
  3. Open diff
```

---

## 9. Session 内交互与 Waterfall

### 9.1 输入模式

session 中存在两类输入状态：

- 编辑模式：直接输入 prompt。
- 命令模式：输入 `/command` 或通过 `Esc` 切换后进行导航。

编辑模式：

- 直接输入文字即为 prompt。
- 上下箭头切换历史 prompt 或历史命令。
- `@` 引用文件路径。
- `!` 执行 bash mode。

命令模式：

- 上下箭头移动当前焦点。
- `Enter` 进入下一层或展开。
- `/` 输入命令。

界面需要明确显示当前模式：

```text
Mode: EDIT  | Type prompt, @file, !bash, Esc for command navigation
Mode: NAV   | ↑/↓ move, Enter expand, T open trace, Esc back to edit
```

### 9.2 Waterfall 页面

运行时进入 Waterfall trace 流。

Waterfall 操作：

- 按照运行流实时输出。
- 错误发生时在对应块内提示。
- `/error` 直接定位到错误块。
- 按 `E` 也可以定位到当前 trace 中的下一个错误块。
- `Esc` 从编辑模式切换到命令导航模式。
- 命令导航模式下，方向键切换模块。
- `Enter` 展开当前模块。
- `T` 打开当前焦点的 trace 文件。
- 折叠 / 展开快捷键需要避开系统冲突，最终键位后续在原型中确认。
- `Ctrl+C` 或 `/exit` 终止运行。

### 9.3 T 键打开 trace

按 `T` 时：

1. 如果已连接 IDE，优先使用当前 IDE 打开 trace 文件并跳到对应事件。
2. 如果未连接 IDE，使用系统默认编辑器打开 trace 文件。
3. 如果系统默认编辑器无法打开，则在终端中显示 trace 路径和事件编号。

示例：

```text
Opening trace event #47...

IDE connected: VS Code
File: .trismind/runs/run_20260531_001/trace.jsonl#event_47
```

---

## 10. Test 流程

### 10.1 规则来源

测试规则写在项目的 `test/` 目录下。本节可以参考产品设计总纲 V2 中测试资产的结构思路，但仅作为参考，不直接继承其中的 `check`、提交前打包、反馈复现等流程。

示例结构：

```text
test/
  cases/                  # 任务级测试用例
  fixtures/               # 输入文件、workspace 样例、第三方服务 mock
  artifact_rules/         # 产物结构、路径、引用、敏感字段等规则
  permission_cases/       # 工具权限、越权、用户确认策略测试
  tdc_cases/              # TDC / Trust / Safety 相关测试
  reports/                # 本地测试报告输出，可选
```

说明：

- 测试用例建议采用任务级描述，而不是只测试单个函数。
- 一个 case 至少应说明输入、workspace fixture、期望使用或禁止使用的工具、期望产物规则、权限行为和 TDC 结果。
- 产物规则用于验证结构化约束，例如文件是否存在、路径是否正确、必要章节、引用来源、敏感字段过滤等。
- AI 可以辅助生成 test case，但生成后需要开发者确认，不默认直接作为权威测试规则。

测试用例示例：

```toml
[case]
id = "research_report_basic"
input = "请基于输入资料生成竞品分析报告。"
workspace_fixture = "test/fixtures/workspaces/research_basic"
permission_profile = "web_research"
run_policy = "balanced"

[expect]
tools_used = ["builtin.web_search", "builtin.web_read", "skill.research_report"]
tools_forbidden = ["builtin.send_message"]
artifact_rules = ["test/artifact_rules/research_report.toml"]
tdc = "pass"
```

### 10.2 命令

```text
/test
/test --all
/test --case competitor_report_basic
/test --tag permission
/test --artifact-rules
/test --failed
/test --update-snapshot
/test --ci --report json
```

### 10.3 交互展示

```text
Running tests from test/

✓ input schema validation                 12ms
✓ expected artifact path exists           18ms
✗ citation coverage                       41ms
  reason: output/report.md has 2 claims without citation
  rule: test/artifact_rules/research_report.toml#citation_coverage

Summary: 2 passed, 1 failed

Next:
  /test --failed
  /ai "帮我修复 citation coverage 失败"
```

### 10.4 submit 与 test 的关系

- `submit` 不强制要求 `test` 全部通过。
- 如果 test 未运行或失败，提交前需要明显提示。
- 用户可以选择继续提交，但要记录提交时的测试状态。

提示示例：

```text
Tests are not fully passing.

Status:
  passed: 12
  failed: 2
  not run since last change: yes

Submit anyway?
  1. Continue submit
  2. Run tests first
  3. Cancel
```

---

## 11. Submit / Review Status / Update

### 11.1 submit

```text
/submit
/submit --note "first beta submission"
/submit --version 0.1.0 --note "first beta submission"
/submit --bump patch --note "fix citation coverage"
/ai submit
ai submit
```

submit 需要提供版本与说明能力：

- `--version <version>`：显式指定本次提交版本。
- `--bump patch|minor|major`：基于当前版本自动递增。
- `--note <text>`：提交说明。
- `/ai submit` 或 `ai submit`：让 AI 根据当前 diff、test 结果、trace 摘要生成建议版本号与 note，开发者确认后再提交。

AI 辅助提交示例：

```text
> /ai submit

AI suggested submit metadata:

Version: 0.1.1
Bump: patch
Note:
  修复竞品报告引用覆盖率不足问题，补充 report.md 中 2 条缺失来源，更新 artifact rule 测试样例。

Evidence:
  - Changed files: 4
  - Tests: 14 passed, 0 failed
  - Last run trace: .trismind/runs/run_20260531_001/trace.jsonl

Choose:
  1. Use suggested version and note
  2. Edit note
  3. Edit version
  4. Cancel
```

提交前展示摘要：

```text
Submit Summary

Project: market-research-agent
Current Version: 0.1.0
Submit Version: 0.1.1
Version Source: AI suggested, developer confirmed
Note: 修复竞品报告引用覆盖率不足问题，补充 report.md 中 2 条缺失来源。
Mode: Online
Tests: 12 passed, 2 failed
Changed files: 18
Artifacts: 4

Warnings:
  - Tests are not fully passing

Choose:
  1. Continue submit
  2. Run /test
  3. Cancel
```

提交成功：

```text
✓ Submitted

Submission ID: sub_20260531_001
Version: 0.1.1
Review status: queued

Next:
  /review status
  /agent page
```

### 11.2 review status

```text
/review status
/review status sub_20260531_001
```

展示：

```text
Review Status

Submission: sub_20260531_001
Status: in_review
Current stage: automated validation
Updated: 2026-05-31 14:22

Notes:
  - waiting for reviewer
```

### 11.3 update

当 Agent 源码或配置修改后，可以执行更新提交。

```text
/update
/update --submit
/update --version 0.1.2 --note "update prompt and tests"
/ai submit
```

update 关注：

- 当前版本与上次提交版本差异。
- 本次更新的目标版本号。
- 本次更新说明 note。
- 是否需要 AI 根据 diff、test、trace 生成版本号与 note 草稿。
- 是否需要重新运行 test。
- 是否继续提交一个新版本。
- 不设计反馈复现流程。

---

## 12. MCP 集成设计

### 12.1 设计原则

不同 MCP 的配置、鉴权、能力模型差异很大，因此 DevKit 只统一“可统一的部分”，不强行抽象所有细节。

统一部分包括：

- MCP server 列表。
- 启用 / 禁用状态。
- 连接健康检查。
- 工具列表读取。
- schema 展示。
- 权限提示。
- 鉴权入口跳转。
- 错误日志查看。
- 当前项目是否允许使用该 MCP。

不统一部分：

- 每个 MCP 的专有配置字段。
- 每个 MCP 的专有 OAuth 细节。
- 每个 MCP 的业务资源模型。
- 每个 MCP 的自定义工具语义。

### 12.2 命令

```text
/mcp list
/mcp status
/mcp add
/mcp remove <name>
/mcp enable <name>
/mcp disable <name>
/mcp auth <name>
/mcp test <name>
/mcp tools <name>
/mcp schema <name> <tool>
/mcp logs <name>
```

### 12.3 添加 MCP

```text
/mcp add

Choose MCP setup method:
  1. Add from local config file
  2. Add by command
  3. Add by endpoint URL
  4. Cancel
```

添加后统一展示：

```text
MCP: github

Status: connected
Auth: required, not bound
Tools: 18 discovered
Project permission: allowed

Next:
  /mcp auth github
  /mcp tools github
```

### 12.4 MCP 鉴权

```text
/mcp auth github
```

行为：

1. 如果 MCP 声明需要 OAuth 或 token，DevKit 打开对应鉴权入口或提示填入本地 secret。
2. 鉴权完成后只保存必要凭证引用，不在终端打印敏感内容。
3. 如果当前离线，提示该 MCP 鉴权不可用。

### 12.5 MCP 权限与运行期提示

run 中如果调用 MCP 工具，需要在 Waterfall 中记录：

- MCP 名称。
- 工具名。
- 输入摘要。
- 权限检查结果。
- 输出摘要。
- 错误信息。
- trace event id。

---

## 13. 搜索

### 13.1 入口

搜索可以在欢迎页、项目页、session 中使用。

```text
/search <keyword>
/search agent:market
/search session:sess_042
/search trace:error
/search artifact:report.md
```

### 13.2 展示

```text
Search: market

Agents
  1. market-research-agent        local      updated 2h ago
  2. market-summary-agent         cloud      not downloaded

Sessions
  3. sess_042                     market-research-agent   context 41%

Artifacts
  4. output/report.md             ws_008                  28.4 KB

Actions:
  Enter open
  Space expand detail
  /open <id>
```

搜索结果可以：

- 展开查看详情。
- 进入项目。
- 进入 session。
- 打开 artifact。
- 打开 trace。

---

## 14. 常用命令清单

### 14.1 全局命令

```text
/login
/register
/logout
/status
/usage
/quota
/doctor
/upgrade
/ide
/search
/help
/theme
```

### 14.2 项目相关命令

```text
/new
/open
/delete
/init
/configure
/build
/run
/test
/submit
/submit --version
/submit --bump
/submit --note
/review status
/update
/update --version
/update --note
/version
/agent page
```

### 14.3 开发辅助命令

```text
/ai
/ai submit
/skill list
/skill new
/skill import
/skill validate
/tool list
/tool new
/tool validate
/prompt open
/prompt render-preview
/mcp list
/mcp status
/mcp auth
/mcp test
```

### 14.4 session / run 命令

```text
/exit
/rewind
/clear
/compact
/context
/copy
/cost
/diff
/export
/fork
/artifacts
/tasks
/error
```

---

## 15. 关键注意事项

### 15.1 不要把命令绑定死到某个页面

很多命令在不同上下文都可能有意义。例如：

- `/ide` 可以任何时候连接。
- `/help` 可以任何时候查看。
- `/status` 在欢迎页展示账号，在项目页展示项目，在 session 中展示运行态。
- `/search` 在不同上下文下搜索范围不同。

因此命令设计应采用“上下文解释”，而不是“页面独占”。

命令提示也要跟随上下文变化：只有当前上下文真实可执行的命令才高亮；不存在或不在有效范围的命令不高亮，输入后按普通文本报错并解释原因。

### 15.2 在线与离线要持续可见

界面顶部或状态区应始终显示：

```text
Mode: Online / Offline
Account: signed in / not signed in
IDE: connected / not connected
```

当用户执行在线命令但处于离线模式，应给出明确替代建议。

### 15.3 Submit 不强制 test 通过，但要强提示

提交自由度保留给开发者，但平台要记录提交时的 test 状态，避免审核侧无法判断质量风险。

### 15.4 AI mode 要轻量

AI mode 是 CLI 工具能力，不应变成单独大工作流。它可以辅助很多事情，但不应替代核心命令结构。

### 15.5 MCP 只统一外壳，不统一内部差异

MCP 的统一目标是降低接入、查看、鉴权、诊断成本，而不是抹平所有 MCP 的差异。

### 15.6 Trace 打开要有降级策略

优先级：

```text
已连接 IDE → 系统默认编辑器 → 终端打印路径与 event id
```

### 15.7 大模块新增规则

后续如需新增以下类型内容，需要先单独确认：

- 新主流程阶段。
- 新页面级模块。
- 新云端协作能力。
- 新发布或分发能力。
- 新存储生命周期能力。
- 新身份分层策略。