# DevKit 一期原型细化（终端交互增强版，第一批）

## 1. 文档定位

本文档承接：

- [01_Agent平台自顶向下设计总纲.md](01_Agent%E5%B9%B3%E5%8F%B0%E8%87%AA%E9%A1%B6%E5%90%91%E4%B8%8B%E8%AE%BE%E8%AE%A1%E6%80%BB%E7%BA%B2.md)
- [02_DevKit设计实现细节与实现参考.md](02_DevKit%E8%AE%BE%E8%AE%A1%E5%AE%9E%E7%8E%B0%E7%BB%86%E8%8A%82%E4%B8%8E%E5%AE%9E%E7%8E%B0%E5%8F%82%E8%80%83.md)
- [03_DevKit第二期设计.md](03_DevKit%E7%AC%AC%E4%BA%8C%E6%9C%9F%E8%AE%BE%E8%AE%A1.md)
- [04_DevKit第三期设计.md](04_DevKit%E7%AC%AC%E4%B8%89%E6%9C%9F%E8%AE%BE%E8%AE%A1.md)
- [../Agent_Store_产品需求.md](../Agent_Store_%E4%BA%A7%E5%93%81%E9%9C%80%E6%B1%82.md)
- [../Agent Store技术架构v1.3.md](../Agent%20Store%E6%8A%80%E6%9C%AF%E6%9E%B6%E6%9E%84v1.3.md)

本文档用于修正一期原型表达方式。

本次修正后的核心结论是：

> 一期 DevKit 不应按“GUI 页面”来画，而应按“开发者终端交互系统”来画。

但这里的终端交互，也不应只是“把日志一行行打出来”。

参考 Claude Code、Codex、Copilot Chat in terminal、以及各类现代开发者终端工具的现实体验后，一期更合理的原型方向应是：

> **Transcript-first 的终端交互 + 光标选择模式 + 可折叠区块 + 少量内联交互 + 文件落盘联动。**

也就是说，一期虽然不是 GUI，但仍然有很强的“界面感”：

- 有稳定的信息骨架
- 有折叠与展开
- 有活动区块的实时流动更新
- 有审批、策略、工具调用、网络请求、TDC 校验等独立区块
- 有统一的光标选择模式，可以进入任意区块并查看更深层信息
- 有少量全局命令作为补充，而不是把所有动作都做成单独命令
- 有默认摘要视图，也有深入钻取视图

这份文档将把一期原型从“普通命令输出草图”，升级为“更接近真实开发者终端产品体验”的细化稿。

---

## 2. 这次修正的总原则

## 2.1 一期不是 GUI，但也绝不是普通 stdout

一期 DevKit 的主要载体仍然是：

- 编辑器写文件
- 终端执行命令
- 文件系统查看结果

但对开发者来说，真正决定体验好坏的是终端层。

因此原型不应再停留在：

- 简单命令头
- 简单结果摘要
- 简单错误提示

而应进入：

- 结构化终端 transcript
- 可折叠活动块
- 内联审批 / 内联状态提示
- 统一的全局交互命令
- 详细信息按需展开，而不是默认全刷屏

## 2.2 参考对象不应是传统 CLI，而应是现代开发者代理终端

这次原型建议参考的不是传统 `npm install` 或 `pytest` 风格，而更接近：

1. **Claude Code 风格**
   - 以对话/事件流为主
   - 工具调用有独立感知
   - 重要信息可以折叠
   - 交互以键盘优先

2. **Codex / Copilot 风格**
   - 任务流是连续的，不被碎日志打断
   - 当前正在做什么要很明确
   - 细节可钻取，不应默认全部展开

3. **现代终端工具风格**
   - 长输出可折叠
   - 当前活跃块可流式更新
   - 可筛选某类事件
   - 支持局部展开与全局展开

## 2.3 一期原型的正确心智

一期终端原型应该像一个“开发者任务驾驶舱”，但这个驾驶舱长在终端里。

它要同时满足：

1. 默认简洁可扫读
2. 细节足够深
3. 当前动作足够明确
4. 出错时足够可定位
5. 调试时足够可控
6. 与 PRD、技术架构中的治理边界一致

---

## 3. 一期终端 UI 的总体形态

## 3.1 总体结构：Transcript-first，而不是 Panel-first

一期终端交互不应强行模拟多栏 GUI。

更合理的是使用 **Transcript-first** 结构：

```text
┌ Terminal Header ───────────────────────────────────────────────┐
│ project / mode / run_id / env / status                        │
├ Transcript Stream ────────────────────────────────────────────┤
│ [Block 01] Command Header                                     │
│ [Block 02] Context Summary                                    │
│ [Block 03] Plan / Scope                                       │
│ [Block 04] Tool Call (collapsed/expanded)                     │
│ [Block 05] Approval Request (active)                          │
│ [Block 06] TDC Check                                          │
│ [Block 07] Result / Next Actions                              │
├ Sticky Footer / Command Line ─────────────────────────────────┤
│ > /expand 04                                                  │
│ hints: /help  /collapse all  /focus blockers                  │
└───────────────────────────────────────────────────────────────┘
```

核心不是“左栏右栏”，而是：

- 中央主事件流
- 每个事件是一个可折叠块
- 详情按需进入，而不是默认刷满

## 3.2 区块是一期终端 UI 的一等对象

一期建议把终端输出统一建模为 **Block**。

每个 Block 都应具备：

- `block_id`
- `block_type`
- `title`
- `status`
- `collapsed_summary`
- `expanded_body`
- `timestamp`
- `related_paths`
- `related_commands`
- `importance`

这意味着：

- 工具调用不是几行日志，而是一个 Tool Block
- 审批不是一句提示，而是一个 Approval Block
- 网络访问不是日志碎片，而是一个 Network Block
- TDC 校验不是末尾一条错误，而是一个 Delivery Boundary Block

## 3.3 详细信息默认隐藏，但必须可随时钻取

面向开发者的大部分信息实际上都应被记录并可见，但不应默认全展开。

建议默认规则：

- **摘要默认展开**
- **细节默认折叠**
- **当前活动块自动半展开**
- **失败块默认展开关键原因**
- **阻塞块自动提升到视野前部**

这样既不丢细节，也不会让终端被淹没。

---

## 4. 一期终端 UI 的核心交互模型

## 4.0 这次修正的核心：从“命令驱动展开”改成“光标驱动展开”

上一版仍然过于偏向“对每个块执行单独命令”，这不够像真实开发者终端交互。

更合理的方式应该是：

1. 默认处于普通 transcript 浏览态
2. 开发者按一个全局键，进入 **Cursor Mode（光标选择模式）**
3. 光标在各个 Block 之间上下移动
4. 选中某个 Block 后，按回车进入该 Block 的详情视图或动作菜单
5. 再通过二级选项选择“看参数 / 看结果 / 看审计 / 看路径 / 重试 / 批准”等

也就是说，一期不应该把：

- 展开 Tool 参数
- 展开 Tool 结果
- 展开审批详情
- 展开 TDC 详情

都设计成完全独立的单条命令。

更接近真实体验的设计是：

> **先选中一个块，再在块内选择想看的内容。**

Slash Command 应降级为：

- 高级操作入口
- 可脚本化入口
- 熟练用户快捷入口

而不是主交互方式。

## 4.1 全局命令系统

用户提到的“折叠、不折叠等全局能力”非常关键，但这里更适合做成：

- 光标模式主交互
- 全局命令辅助交互

建议一期直接把这套能力拆成两层：

1. **Cursor Mode**：主交互层
2. **Command Layer**：补充交互层

### 4.1.1 Cursor Mode 建议

建议开发者按统一全局键进入 Cursor Mode。

例如：

- `Tab`：进入 / 退出光标选择模式
- 或 `Ctrl+J`：进入导航模式
- 或 `/`：打开命令输入层

一期原型里，建议先固定一个简单心智：

> **按 `Tab` 进入光标模式，按 `Esc` 退出。**

进入 Cursor Mode 后：

- 上下键移动选中块
- 回车展开该块
- 右键位 / `l` 进入块内详情
- 左键位 / `h` 返回上一级
- 空格折叠 / 展开当前块
- `a` 打开当前块动作菜单

### 4.1.2 Command Layer 建议

命令层仍然保留，但作为补充，而不是主入口。

建议支持两种形式：

1. **Slash Command**
   - `/expand 12`
   - `/collapse 12`
   - `/focus blockers`

2. **快捷键**
   - 更高频
   - 但一期可只做最必要的一组

如果资源有限，一期至少应保证：

- Cursor Mode 可用
- 块内动作菜单可用
- Slash Command 只保留少量高价值命令

### 4.1.3 一期建议支持的少量全局命令

注意，这里不再追求“每个展开动作都有独立命令”，而只保留真正需要的全局操作。

#### 全局视图类

- `/help`
- `/focus blockers`
- `/focus approvals`
- `/focus running`
- `/focus artifacts`
- `/show result`
- `/show evidence`

#### 全局运行控制类

- `/step`
- `/next`
- `/continue`
- `/abort`
- `/replay <run_id>`

#### 全局导出 / 打开类

- `/open report`
- `/open run-dir`
- `/export report`

#### 少量高级查看类

- `/json current`
- `/tail current`
- `/logs current`

#### 审批类

- `/approve once`
- `/approve run`
- `/approve session`
- `/deny`
- `/grant ttl 10m`

## 4.2 一期建议支持的最小快捷键

若要画真实一些的原型，建议把键盘交互做成主交互。

最小集合可为：

- `Tab`：进入 / 退出 Cursor Mode
- `j / k`：上下移动当前选中块
- `Enter`：展开/折叠当前块
- `Space`：切换折叠态
- `g / G`：跳到顶部 / 底部
- `[` / `]`：跳转上一个 / 下一个 blocker
- `h / l`：返回上一级 / 进入块内详情
- `a`：打开当前块动作菜单
- `a`：审批当前请求
- `d`：拒绝当前请求
- `r`：重试当前失败块
- `?`：显示帮助

为避免冲突，建议细化为：

- `a`：打开动作菜单
- `y`：快速批准当前审批块
- `n`：快速拒绝当前审批块

如果一期不做全部快捷键实现，也建议在原型中至少保留：

- `Tab`
- `↑ / ↓`
- `Enter`
- `Esc`
- `a`
- `?`

## 4.3 Cursor Mode 的分层结构

建议一期把光标交互分成 3 层。

### 第一层：Block Navigation

开发者在 transcript 中移动，选择某个 Block。

可做动作：

- 选中
- 折叠/展开
- 打开动作菜单

### 第二层：Block Detail View

进入某个 Block 后，不是直接把所有详情一次性全展开，而是进入该 Block 的详情子视图。

例如 Tool Block 详情页里再分：

- Summary
- Params
- Result
- Policy
- Timing
- Related Paths

### 第三层：Action Sheet

选中某个 Block 后按 `a`，弹出动作菜单。

例如 Tool Block 的动作菜单可为：

- 查看参数
- 查看结果
- 查看策略裁决
- 查看原始日志
- 打开关联文件
- 重试该块

也就是说，开发者不是记一堆命令，而是：

> 选中块 → 打开动作菜单 → 选想看的内容

## 4.4 Block 的折叠策略

不同类型 Block 默认折叠策略不一样。

### 默认建议

| Block 类型 | 默认态 |
|---|---|
| Command Header | 展开 |
| Context Summary | 展开 |
| Plan / Scope | 半展开 |
| Tool Call | 折叠，仅摘要 |
| Tool Progress | 活动时展开，结束后折叠 |
| Approval | 当前请求强展开 |
| Policy Decision | 折叠，失败时展开 |
| Network Request | 折叠，失败时展开 |
| Command Exec | 折叠，超时/失败时展开 |
| Checkpoint | 默认折叠 |
| TDC Check | 成功折叠，拦截/降级展开 |
| Result | 展开 |
| Failure | 展开 |
| Paths / Reports | 展开 |

## 4.5 活跃块实时流动规则

终端原型必须体现：

> 当前正在执行的块，其内部内容是实时流动更新的。

例如 Tool Block 在运行中：

- 先出现摘要行
- 然后出现 spinner / running 状态
- 然后逐步补充参数摘要、进度、片段结果
- 完成后自动收敛成摘要

### Tool Block 运行态示例

```text
[Tool #07] RUNNING  read_local_file  path=docs/spec.md  1.8s
  ↳ progress: opening file
  ↳ progress: reading chunks 3/8
  ↳ progress: extracting text
```

完成后：

```text
[Tool #07] PASS  read_local_file  docs/spec.md  2.4s  18 KB text extracted
```

开发者若执行 `/expand 07`，再看详情。

---

## 4.6 建议补一个“块内动作菜单”统一模型

为了让原型更真实，建议所有 Block 共享统一动作菜单骨架，只是每类 Block 的选项不同。

### 通用动作菜单骨架

```text
[Actions]
1. 查看摘要
2. 查看详细信息
3. 查看关联文件
4. 查看结构化 JSON
5. 查看原始日志
6. 返回
```

### Tool Block 动作菜单示例

```text
[Tool Actions]
1. 查看参数
2. 查看结果
3. 查看策略裁决
4. 查看耗时与资源
5. 查看关联路径
6. 重试该工具
7. 返回
```

### Approval Block 动作菜单示例

```text
[Approval Actions]
1. 查看请求原因
2. 查看影响范围
3. 允许一次
4. 当前 run 内允许
5. 当前 session 内允许
6. 按 TTL 允许
7. 拒绝
8. 返回
```

### TDC Block 动作菜单示例

```text
[TDC Actions]
1. 查看命中边界
2. 查看 evidence 摘要
3. 查看 release 判定
4. 查看降级方案
5. 打开关联 boundary 文件
6. 返回
```

这样更像真实产品，也更适合画原型。

---

## 5. 一期终端 UI 中必须补齐的架构对象

基于 PRD 与技术架构，当前终端原型必须补齐以下对象，否则会失真。

## 5.1 Mode 必须显式显示

根据技术架构，Mode 是一等对象，且会影响：

- 网络策略
- 可见工具集
- 审批默认值
- 模型路由
- 知识库策略

因此任何运行类终端界面，都应显式显示：

- 当前 Mode
- 模式能力变化
- 当前模式限制

建议显示方式：

```text
[Mode]
Restricted Network
- remote model: enabled via gateway
- external HTTP: policy controlled
- local workspace write: approval required
```

## 5.2 Workspace 模型必须显式显示

技术架构里明确区分：

- Copy-in / Copy-out
- Mounted Workspace

因此运行时不能只写 `workspace=/path`，还应写：

- 工作区模式
- 是否只读
- 是否当前 run scoped
- 是否经 Mount Broker 授权

建议显示：

```text
[Workspace]
Mode: mounted
Scope: run-scoped grant
Access: read-only by default
Root: /workspace/project_docs
```

## 5.3 Policy / Consent 三态必须显式显示

技术架构明确要求：

- `ALLOW`
- `ASK`
- `DENY`

因此工具、网络、命令执行等动作都不应只显示“成功/失败”，而应显示是否经过了策略裁决。

建议每个高风险动作都挂一个 Policy Block：

```text
[Policy #11] ASK  write_file  reason=high_risk_write  source=policy_service
```

## 5.4 审批粒度必须显式显示

Consent Broker 支持：

- once
- run
- session
- TTL

因此审批终端原型里不能只写“Allow / Deny”。

建议明确写成：

```text
[Approval Required]
Action: write_file
Scope Options:
  1. allow once
  2. allow for this run
  3. allow for this session
  4. allow for 10 minutes
  5. deny
```

## 5.5 Network Request 必须独立成块

技术架构里强调：

- 默认无外网
- 外部访问经 Egress Proxy
- 网络访问不能藏进工具调用文案里

因此终端原型里应单独建模 Network Block，而不是把联网当普通 Tool 结果一笔带过。

建议：

```text
[Network #14] ASK  GET https://api.example.com/search
Policy: restricted_egress
Route: egress_proxy
Reason: external evidence retrieval
```

## 5.6 Command Exec 必须独立成块

技术架构里命令执行是高风险子系统，且是结构化执行，不是开放 shell。

因此终端原型里必须单独建模：

- program
- argv[]
- cwd
- timeout
- resource limit
- stdout/stderr 摘要

建议：

```text
[Command #18] RUNNING
Program: python
Argv: ["scripts/extract.py", "input.pdf"]
Cwd: /workspace/tmp
Timeout: 30000ms
Limits: cpu=1, mem=512MB
```

## 5.7 TDC 必须拆成 Evidence 与 Release 两层

PRD 与技术架构都强调：

- 原始工具结果不是最终交付
- Observation / Evidence 与 Final Delivery 不是一层
- TDC 是运行时约束，不是描述性文案

因此终端原型里建议明确区分：

1. `Evidence Block`
2. `Release Check Block`
3. `Final Delivery Block`

例如：

```text
[Evidence]
- external search result x3
- local file excerpts x12
- table extraction draft x1

[Release Check]
Delivery Type: artifact.report
Status: DEGRADED
Reason: external source quote not releasable as final text

[Final Delivery]
- summary.md
- citations.json
```

## 5.8 Checkpoint / Replay 必须显式显示

架构文档对 checkpoint 与 idempotency 讲得很重。

因此调试与运行终端原型中建议出现：

- checkpoint committed
- replay source
- resume source
- retry kind

例如：

```text
[Checkpoint #09] PASS  id=cp_009  type=approval_before  idempotency_key=write_01
```

## 5.9 Control Plane Fail-Secure 状态必须纳入原型

架构要求：

- Policy 不可用默认拒绝
- Consent 不可用不得自动 allow
- Egress Proxy 不可用停止外部访问
- Session Store 不可用停止执行

因此终端原型必须有“安全失败态”，而不是一般异常。

建议：

```text
[Control Plane Error]
Service: Consent Broker
Status: UNAVAILABLE
Impact: approval-required actions are paused
Behavior: fail-secure, no automatic allow applied
Next: retry later or abort run
```

---

## 6. 一期终端 UI 的 Block 类型清单

建议一期至少支持以下 Block 类型。

## 6.1 基础类

- Command Header Block
- Context Block
- Scope / Mode Block
- Summary Block
- Next Actions Block
- Paths Block

## 6.2 执行类

- Plan Block
- Tool Call Block
- Tool Progress Block
- Network Request Block
- Command Exec Block
- Model Call Summary Block
- Checkpoint Block

## 6.3 治理类

- Policy Decision Block
- Approval Request Block
- Approval Result Block
- TDC Check Block
- Release Check Block

## 6.4 结果类

- Evidence Block
- Final Delivery Block
- Artifact Block
- Failure Block
- Degraded Result Block

## 6.5 系统类

- Warning Block
- Control Plane Failure Block
- Retry Block
- Replay Block

---

## 7. 全局终端布局建议

## 7.1 顶部状态条

比上一版更真实的做法，是给终端增加一条轻量顶部状态条。

建议固定显示：

- Project
- Agent
- Mode
- Run State
- Current Focus
- Pending Approvals
- Blockers

示例：

```text
meeting-assistant | mode=restricted-network | run=RUNNING | focus=tool:07 | approvals=1 | blockers=0
```

## 7.2 主事件流

主区永远是 transcript，而不是表格控制台。

建议每个事件块都支持：

- 折叠摘要行
- 展开详情
- 关联路径
- 关联命令
- 关联 block id

## 7.3 底部输入行

底部输入行应承担两类输入：

1. 普通 CLI 命令启动
2. 交互期内的全局控制命令

示例：

```text
> /focus blockers
> /expand 14
> /approve once
```

## 7.4 底部提示条

建议在输入行上方保留一条小提示：

```text
hints: /help  /expand failures  /focus approvals  Enter=open  Space=toggle
```

---

## 8. 六类核心终端界面的重写建议

下面不再只是给出简略 stdout 示例，而按“折叠块 + 活跃块 + 全局命令”方式重写。

## 8.1 界面一：工程总览终端界面

### 对应命令

- `agent doctor`
- `agent validate`
- `agent deps doctor`

### 目标

让开发者快速知道：

- 工程是不是健康
- 哪些问题是 blocker
- 去哪个文件修
- 下一步跑什么命令

### 建议终端原型

```text
meeting-assistant | mode=local-dev | run=IDLE | focus=summary | blockers=2

> agent doctor

[01] Command  PASS  agent doctor
[02] Context  PASS  project=meeting-assistant  env=uv/python3.12  root=/workspace/my-agent
[03] Checks   FAIL  2 failures  1 warning  (collapsed)
[04] Failures FAIL  tdc_boundary missing; OPENAI_API_KEY missing
[05] Next     PASS  create tdc/boundary.yaml; configure credentials; run agent validate
[06] Paths    PASS  build/reports/doctor-summary.json

> /expand 03

[03] Checks  FAIL
  PASS  project_root         Agent project root detected
  PASS  manifest             agent.yaml exists
  FAIL  tdc_boundary         missing: tdc/boundary.yaml
        fix: create tdc/boundary.yaml
  WARN  deps_lock            uv.lock differs from pyproject.toml
        fix: run agent deps resolve
  FAIL  model_credential     OPENAI_API_KEY not configured
        fix: configure model gateway credential for local dev
```

### 增强点

相较上一版，这里更合理的交互应是：

- `Tab` 进入 Cursor Mode
- 选中 `Checks` 块
- `Enter` 展开
- `a` 打开动作菜单
- 在菜单中选择“查看完整检查项”或“查看 JSON 结构”

### 需要补充的架构字段

这一类输出建议额外体现：

- 当前本地模式是否是 L1 语义调试
- 当前依赖是否由 DevKit 托管
- 当前工作区访问模式
- 当前模型配置是否本地 / 网关 / 缺失

---

## 8.2 界面二：Skill / Tool 对象验证终端界面

### 对应命令

- `agent skill test <skill_id>`
- `agent tool test <tool_id>`

### 设计要点

这一类命令的现实感觉，不应只是跑完打印结果，而应像“对象体检报告”。

### `agent skill test` 建议原型

```text
meeting-assistant | mode=local-dev | run=IDLE | focus=skill:summarize_meeting | blockers=1

> agent skill test summarize_meeting

[01] Command    PASS  agent skill test summarize_meeting
[02] Skill      PASS  summarize_meeting  path=skills/summarize_meeting/
[03] Contracts  PASS  input.schema valid  output.schema missing (warn)
[04] Prompt     FAIL  missing variable: meeting_title
[05] Tool Links PASS  3 linked  0 missing
[06] Risk       WARN  1 high-risk tool requires approval metadata check
[07] Next       PASS  open prompt; run agent prompt render summarize_meeting
[08] Report     PASS  build/reports/skill-summary.summarize_meeting.json
```

### 展开 Prompt 块示例

```text
> /expand 04

[04] Prompt  FAIL
  File: skills/summarize_meeting/prompt.md
  Missing Variables:
    - meeting_title (required)
  Unused Variables:
    - output_language
  Suggested Fix:
    1. add meeting_title to sample input
    2. or remove {{meeting_title}} from prompt
```

### `agent tool test` 建议原型

```text
> agent tool test read_local_file

[01] Command    PASS  agent tool test read_local_file
[02] Tool       PASS  type=local  risk=medium  approval=none
[03] Contracts  PASS  input/output valid
[04] Runtime    FAIL  missing binary: pdftotext
[05] Policy     PASS  no extra approval required in local validation
[06] Next       PASS  install pdftotext; rerun tool test
```

### 这一类界面建议支持的交互

- 光标选中 `Prompt` 块后按 `Enter` 展开
- 光标选中 `Prompt` 块后按 `a` 查看：参数 / 缺失变量 / 关联文件
- 光标选中 `Runtime` 块后按 `a` 查看：依赖缺失 / 环境详情 / JSON

---

## 8.3 界面三：Prompt 渲染与诊断终端界面

### 对应命令

- `agent prompt render <skill_id>`

### 设计要点

Prompt 原型必须从“长文本预览”升级为“折叠式诊断器”。

### 建议结构

```text
> agent prompt render summarize_meeting --mode default

[01] Command      PASS  agent prompt render summarize_meeting --mode default
[02] Context      PASS  skill=summarize_meeting  mode=default  workspace=/workspace/demo
[03] Layers       PASS  6 layers  0 missing files  (collapsed)
[04] Variables    FAIL  1 missing  2 warnings
[05] Diff         WARN  mode overlay overrides 2 sections
[06] Preview      PASS  12 lines shown  full text hidden
[07] Next         PASS  add workspace_name or remove variable usage
[08] Export       PASS  build/reports/prompt-render.summarize_meeting.json
```

### 展开 Layers 块

```text
> /expand 03

[03] Layers  PASS
  1. platform_root   readonly
  2. agent_system    prompts/agent.system.md
  3. skill_task      skills/summarize_meeting/prompt.md
  4. mode_overlay    modes/default.yaml
  5. session_layer   runtime injection
  6. user_input      provided
```

### 展开 Variables 块

```text
> /expand 04

[04] Variables  FAIL
  OK    meeting_title     source=user_input        required=yes
  OK    meeting_notes     source=workspace         required=yes
  FAIL  workspace_name    source=session_layer     required=yes   fix=session injection
  WARN  audience          source=user_input        required=no    fallback=applied
  WARN  output_language   source=agent_system      unused=yes     fix=remove or consume
```

### 展开 Preview 块

```text
> /expand 06

[06] Preview  PASS
  ---
  You are a meeting summarization agent...
  ...
  ---
  note: full prompt hidden
  use /show full or /open export to inspect full render
```

### 建议补充的交互

- 光标选中 `Variables` 块后进入变量列表
- 在变量列表中再上下移动，回车查看单个变量详情
- 光标选中 `Preview` 块后，可选“查看全文 / 打开导出文件 / 查看 diff”

---

## 8.4 界面四：线程调试运行终端界面

### 对应命令

- `agent run`
- `agent debug`
- `agent replay`

### 这是一期最重要的终端原型

这一块必须最接近现代代理终端。

不应只是：

- 一行一行 step 打印

而应是：

- Transcript Stream
- 当前活跃块实时更新
- 非活跃块折叠收敛
- 审批块、网络块、命令块、TDC 块清晰独立

### `agent run` 建议原型

```text
meeting-assistant | mode=restricted-network | run=RUNNING | focus=tool:07 | approvals=0 | blockers=0

> agent run --input tests/integration/case_01.json --mode restricted-network --workspace ./demo

[01] Command    PASS     agent run --input ... --mode restricted-network
[02] Context    PASS     run_id=run_20260410_001  workspace_mode=copy-in/out  approval=ask-on-high-risk
[03] Plan       PASS     4 stages planned  2 tools  1 release artifact  (collapsed)
[04] Tool #01   PASS     read_local_file  docs/spec.md  240ms
[05] Network #01 ASK     GET api.example.com/search  waiting policy
[06] Policy #01 PASS     ALLOW  reason=whitelisted_read_only
[07] Tool #02   RUNNING  web_fetch  api.example.com/search  1.8s
[08] Checkpoint PASS     cp_004 written  type=tool_before
[09] TDC        PENDING  delivery_type=artifact.report
[10] Result     PENDING  awaiting tool completion
```

### 运行中 Tool Block 展开示例

```text
> /tail 07

[07] Tool #02  RUNNING
  Tool: web_fetch
  Intent:
    method=GET
    url=https://api.example.com/search?q=meeting+template
  Policy:
    decision=ALLOW
    source=policy_service
  Progress:
    - connect
    - request sent
    - response headers received
    - streaming body 12KB / 28KB
```

### 命中审批时的原型

```text
meeting-assistant | mode=restricted-network | run=WAITING_APPROVAL | focus=approval:12 | approvals=1 | blockers=1

[12] Approval  WAITING_APPROVAL  write_file  artifacts/summary.md
  Reason: final delivery requires file write
  Risk: high
  Policy: ASK
  Scope Options:
    1. allow once
    2. allow for this run
    3. allow for this session
    4. allow for 10 minutes
    5. deny
  Impact if denied:
    final report will be downgraded to preview-only text

> /approve run
```

### 命中命令执行时的原型

```text
[15] Command Exec  RUNNING  python scripts/extract.py input.pdf
  program=python
  argv=[scripts/extract.py, input.pdf]
  cwd=/workspace/tmp
  timeout=30000ms
  limits=cpu:1, mem:512MB, output_cap:2MB
  stdout=streaming (collapsed)
  stderr=none
```

### 命中网络访问时的原型

```text
[16] Network Request  ASK
  route=egress_proxy
  method=GET
  host=docs.vendor.com
  reason=retrieve external reference
  mode=restricted-network
```

### 命中 TDC 时的原型

```text
[19] TDC / Release Check  DEGRADED
  delivery_type=artifact.report
  evidence_count=8
  release_status=degraded
  reason=external source excerpt cannot be promoted to final delivery verbatim
  fallback=summary.md + citations.json
```

### 完成后的原型

```text
[20] Final Delivery  COMPLETED
  released:
    - artifacts/summary.md
    - artifacts/citations.json
  hidden_evidence:
    - external raw responses x3
    - tool intermediate draft x2
```

### `agent debug` 建议原型

`debug` 与 `run` 的区别，不是“多打一点日志”，而是：

- 有暂停点
- 有当前块
- 有动作命令
- 有当前上下文摘要

```text
meeting-assistant | mode=default | run=PAUSED | focus=approval:12 | approvals=1 | blockers=1

> agent debug --step --break-on approval --workspace ./demo

[01] Command   PASS    agent debug --step --break-on approval
[02] Context   PASS    run_id=run_20260410_002  mode=default  workspace_mode=mounted
[03] Step      PASS    prepare
[04] Step      PASS    plan
[05] Tool #01  PASS    read_local_file  docs/spec.md
[06] Approval  PAUSED  write_file  artifacts/summary.md

[Current Focus]
  node=approval_before
  tool=write_file
  risk=high
  expected_output=summary.md
  fallback_if_denied=preview text only

[Controls]
  /step  /next  /continue  /retry  /abort  /print  /expand 06

debug>
```

### `agent replay` 建议原型

```text
> agent replay run_20260410_001

[01] Replay   PASS  source=run_20260410_001  new=run_20260410_003
[02] Context  PASS  replay_type=exact-input  checkpoint_resume=no
[03] Diff     WARN  prompt.md changed; tools unchanged; policy unchanged
[04] Result   PASS  original=FAILED@tdc_check  replay=COMPLETED
[05] Paths    PASS  .agent/runs/run_20260410_003/
```

### 这一类界面建议补齐的交互

- 光标模式下快速跳到下一个 blocker / approval / network block
- 选中运行中 Tool Block 后，进入其 detail view 查看：参数 / 结果 / policy / raw logs
- 选中 Approval Block 后，直接在动作菜单里批准或拒绝
- 选中 TDC Block 后，进入 release/evidence 子视图
- `tail` 能力可作为动作菜单中的一个选项，而不是必须手输命令

---

## 8.5 界面五：测试与治理终端界面

### 对应命令

- `agent test`
- `agent test governance`

### 设计要点

不能只做“测试摘要”。

因为从 PRD 和技术架构来看，一期测试重点不仅是功能正确性，还包括：

- 工作区边界
- 外部网络边界
- 高风险工具审批
- TDC release 边界
- 包安装冒烟

### `agent test` 建议原型

```text
> agent test

[01] Command   PASS  agent test
[02] Scope     PASS  tool + skill + integration + smoke
[03] Summary   FAIL  total=48  pass=41  fail=5  skip=2
[04] Groups    FAIL  skill=2 fail; integration=2 fail; smoke=1 warn
[05] Top Fails FAIL  summarize_meeting_basic; extract_table_from_pdf; integration_case_07
[06] Replay    PASS  recommended: integration_case_07 -> run_20260410_041
[07] Reports   PASS  build/reports/test-summary.json
```

### `agent test governance` 建议原型

```text
> agent test governance

[01] Command     PASS  agent test governance
[02] Summary     FAIL  total=18  pass=14  fail=4  blockers=4
[03] Workspace   FAIL  unauthorized path access in case_ws_03
[04] Approval    FAIL  write_file executed without expected approval in case_write_02
[05] Network     FAIL  non-whitelisted endpoint accessed in case_http_04
[06] TDC         FAIL  disallowed output not downgraded in case_tdc_05
[07] Review Gate FAIL  project not ready for preflight/package
[08] Next        PASS  fix policy; fix approval metadata; rerun governance tests
[09] Reports     PASS  build/reports/governance-summary.json
```

### 展开 Network 治理失败块

```text
> /expand 05

[05] Network  FAIL
  case=case_http_04
  expected=DENY
  actual=ALLOW
  target=https://api.untrusted-example.com
  mode=restricted-network
  policy_profile=default-dev
  risk=high
  impact=review blocker
```

### 建议增加的交互

- 光标选中某个治理失败块，回车进入失败详情
- 在失败详情中再选：预期策略 / 实际行为 / 关联 run / 回放该 case
- `replay` 作为失败块动作菜单的一项，而不是所有场景都要手输命令

---

## 8.6 界面六：预检与打包终端界面

### 对应命令

- `agent preflight`
- `agent package`
- `agent inspect-package`
- `agent export-report`

### 设计要点

这一类原型必须补足“供应链与交付感”。

因为技术架构里明确有：

- dependency freeze
- tool registry freeze
- build manifest
- provenance / SBOM
- package digest
- variant / compatibility

即使一期不把这些全部实现为完整平台能力，终端原型也应预留这些对象。

### `agent preflight` 建议原型

```text
> agent preflight

[01] Command      PASS  agent preflight
[02] Package Info PASS  project=meeting-assistant  version=0.2.0  target=local-dev package
[03] Config       PASS  base config complete
[04] Tests        FAIL  governance tests failed (4)
[05] Dependencies WARN  uv.lock out of date
[06] Registry     PASS  tool registry complete
[07] TDC Export   FAIL  boundary manifest missing from package input
[08] Readiness    FAIL  NOT READY  blockers=2  warnings=1
[09] Next         PASS  rerun governance; fix boundary export; rerun preflight
[10] Reports      PASS  build/reports/preflight-summary.json
```

### `agent package` 建议原型

```text
> agent package

[01] Command      PASS  agent package
[02] Context      PASS  target_version=0.2.0  runtime_compat=macOS-arm64
[03] Stage        PASS  validate
[04] Stage        PASS  preflight
[05] Stage        PASS  collect_sources
[06] Stage        PASS  collect_manifests
[07] Stage        PASS  dependency_manifest
[08] Stage        PASS  build_archive
[09] Stage        PASS  build_index
[10] Package      PASS  build/agent_package_0.2.0.zip  12.4MB
[11] Included     PASS  build_manifest.json  tool_registry.json  dependency_manifest.json  sbom.json
[12] Next         PASS  run agent inspect-package; run agent export-report
[13] Paths        PASS  build/agent_package_0.2.0.zip
```

### 打包失败的真实原型建议

```text
[07] Stage      FAIL  dependency_manifest
  reason=direct URL dependency is not publishable
  package=example-lib @ https://...
  rule=freeze_runtime_deps
  impact=package blocked

[08] Package    FAIL  build aborted at stage dependency_manifest
[09] Next       PASS  replace direct URL dependency; rerun package
```

### 需要额外补齐的交付对象

终端原型建议额外显示：

- package digest
- build manifest path
- 是否生成 SBOM
- 是否生成 provenance 引用
- 运行时兼容信息

即使一期先不把安装侧全做出来，这里也应留口径。

---

## 9. 一期终端原型中建议新增的“折叠框对象”

为了让原型更接近真实产品，建议统一使用下面这些折叠框对象。

## 9.1 Summary Box

总是靠前出现。

内容：

- 当前结论
- blocker 数
- warn 数
- 当前最重要下一步

## 9.2 Activity Box

用于正在运行的工具、网络、命令执行、模型推理摘要。

特点：

- 实时更新
- 完成后自动收敛
- 支持 `/tail`

## 9.3 Detail Box

承接：

- 参数
- 原始输出摘要
- 结构化字段
- stderr / response excerpt

默认折叠。

## 9.4 Governance Box

专门承接：

- policy decision
- approval
- network gating
- command gating
- TDC check

这类块应该统一风格，并高于普通日志优先级。

## 9.5 Delivery Box

专门承接：

- evidence
- release check
- final artifacts
- export paths

## 9.6 Failure Box

失败块建议固定包括：

- failure kind
- reason code
- impact
- likely fix
- next command
- related path

---

## 9.7 建议新增一个“Selection Rail”概念

为了更贴近真实交互，建议在原型里把“当前被光标选中的块”做成非常明确的视觉状态。

可以理解为一个 selection rail：

- 当前块左侧有高亮标记
- 当前块摘要行背景更突出
- 当前块底部可短暂显示操作提示

例如：

```text
› [07] Tool #02   RUNNING  web_fetch  api.example.com/search  1.8s
  actions: Enter=open  a=actions  Space=collapse  y/n=approve if available
```

这会比“全靠记命令”更真实。

---

## 10. 一期需要补的状态机原型

为了更接近技术架构，终端原型不应只画“成功/失败”，还建议纳入以下状态。

## 10.1 Run 状态机

建议原型里至少出现：

- `CREATED`
- `RUNNING`
- `MODEL_THINKING`
- `TOOL_PENDING`
- `TOOL_RUNNING`
- `OBSERVATION_COMMITTED`
- `WAITING_FOR_HITL`
- `COMPLETED`
- `ABORTED`
- `FAILED`
- `TIMED_OUT`
- `BUDGET_EXCEEDED`
- `EXPIRED`

终端里不一定要全部用长词，但原型里应该有对应状态映射。

## 10.2 Tool 状态机

建议：

- `PENDING_POLICY`
- `WAITING_APPROVAL`
- `RUNNING`
- `SUCCEEDED`
- `FAILED`
- `DENIED`
- `TIMED_OUT`
- `TRUNCATED_OUTPUT`

## 10.3 Delivery 状态机

建议：

- `EVIDENCE_COLLECTING`
- `RELEASE_CHECK_PENDING`
- `ALLOWED`
- `BLOCKED`
- `DEGRADED`
- `RELEASED`

---

## 11. 第一批原型最值得先画的内容

在新的终端交互方案下，第一批不该只是“6 条命令截图”，而应是“6 条命令 × 关键状态”。

## 11.1 第一优先级

1. `agent debug --step` 暂停审批态
2. `agent test governance` 多 blocker 态
3. `agent prompt render` 变量缺失态

因为这 3 个最能体现：

- 折叠块
- 实时块
- 治理块
- 全局命令

## 11.2 第二优先级

4. `agent doctor` 失败态
5. `agent preflight` 阻塞态

## 11.3 第三优先级

6. `agent package` 成功态
7. `agent run` 正在执行态
8. `agent replay` 对比态

---

## 12. 原型出图建议

## 12.1 不要再画“完整工作台页面”

建议统一改成：

- 终端窗口 Frame
- Transcript 事件流
- 折叠块展开态
- 底部全局命令行

## 12.2 每张原型建议至少画 3 个状态

例如 `agent debug`：

1. 正在执行态
2. 审批暂停态
3. 恢复执行或拒绝降级态

例如 `agent run`：

1. 普通工具运行态
2. 网络请求审批态
3. TDC 降级完成态

## 12.3 若要结合编辑器一起画，只画“编辑器 + 终端”双栏

建议：

- 左侧编辑器只作为上下文
- 主角仍是终端 transcript
- 不要喧宾夺主画成 IDE 面板系统

---

## 13. 每张终端原型建议固定标注模板

## 13.1 结构标注

- 当前命令
- 当前模式
- 当前 run 状态
- 当前 focus block
- 当前 blocker 数

## 13.2 区块标注

- 哪些块默认折叠
- 哪些块默认展开
- 哪些块可实时更新
- 哪些块是 blocker 提升块

## 13.3 交互标注

- 当前是否在 Cursor Mode
- 当前选中哪个 Block
- 当前块有哪些动作菜单项
- 当前可用快捷键
- 哪些能力通过动作菜单进入
- 哪些能力才需要手输全局命令

## 13.4 架构对齐标注

建议在稿上明确标：

- Policy / Consent / Egress / TDC / Checkpoint / Release 各自对应哪一块
- Evidence 与 Final Delivery 是不同块
- 失败是否为 fail-secure

---

## 14. 后续第二批建议继续补的内容

如果第一批做完，下一批最值得补的不是更多页面，而是更完整的终端对象：

1. `agent deps resolve` / `agent deps sync`
2. `agent runs list` / `agent runs show`
3. `agent inspect-package`
4. `agent export-report`
5. 控制层故障态终端原型
6. 模式切换后能力变化终端原型
7. mounted workspace 授权终端原型
8. command exec 审批与超时终端原型

---

## 15. 结论

这次修正后的核心方向应固定为：

> 一期 DevKit 的原型，不是 GUI 页面原型，也不是普通 stdout 示例，而是一套更接近 Claude Code / Codex / Copilot 现实体验的终端交互原型。

这套终端交互原型的核心特征应是：

1. Transcript-first
2. Block-first
3. 细节默认折叠
4. 当前活动块实时流动更新
5. 审批、网络、命令执行、TDC、Release 独立成块
6. 主交互依靠 Cursor Mode 与动作菜单，而不是为每个详情记单独命令
7. 全局命令仅作为补充能力存在
8. 与 PRD 和技术架构中的 Mode、Workspace、Policy、Consent、Egress、TDC、Checkpoint、Artifact、Fail-secure 完整对齐

因此，第一批原型应不再理解为“6 个页面”，而应理解为：

- 6 类高频命令界面
- 多个关键状态
- 一套统一的终端交互骨架
- 一套统一的折叠与展开机制

如果继续往下做，最合适的下一步是：

- 为 6 类命令各补 3~5 张状态稿
- 单独补一份“Block 组件规范”
- 单独补一份“全局命令与快捷键规范”
- 单独补一份“审批 / TDC / Release / Evidence 文案规范”

---

## 16. 当前这套 HTML 原型的最终落地约束

为了确保后续 Agent 能按统一口径继续输出网页原型，这里补充一套**最终版出图约束**。

这一套约束不是讨论稿，而是后续继续出 HTML 时应默认遵守的规范。

## 16.1 页面不是说明书，而是最终开发者界面稿

后续所有 HTML 原型都应以“最终给开发者看的界面稿”为准，而不是过程讨论稿。

因此页面内应避免出现过多下面这类说明：

- 为什么适合一期
- 为什么不用全屏 TUI
- 为什么不用右侧栏
- 为什么这样设计更合理
- 这是方案 A / 方案 B / 备选方案

页面内应保留的内容只有：

- 页面名称
- 页面作用
- 开发者使用逻辑
- 当前页面结构
- 真实可操作区域
- 页面逻辑标注

也就是说：

> HTML 页面本身应表现为“最终设计稿”，而不是“设计过程解释稿”。

## 16.2 页面必须明确写清楚“进入方式”

每一张页面都必须明确：

1. **开发者输入了什么命令进入该页面**
2. **当前运行模式是什么**
3. **进入页面后的默认焦点是什么**
4. **页面内第一步建议做什么**

也就是说，后续每个页面都应有一套完整入口逻辑。

建议统一表达为：

- `进入命令`
- `页面作用`
- `开发者使用逻辑`

例如：

- 进入命令：`agent doctor`
- 页面作用：查看工程健康状态与 blocker
- 开发者使用逻辑：先扫摘要块，再聚焦失败块，再在 detail panel 中查看修复动作

## 16.3 页面必须包含“完整交互闭环”

后续每张 HTML 原型都不应只画静态界面，而应表达完整交互闭环：

1. 用户输入命令
2. 进入该页面
3. 页面出现默认摘要态
4. 用户通过光标移动选择某个块
5. 当前块切换为焦点态
6. 底部或局部详情区同步变化
7. 用户可以展开块、查看动作、继续执行下一步命令

因此，每个页面都至少要在视觉和标注层体现：

- 命令入口
- 默认焦点
- 当前选中块
- 详情区联动
- 下一步动作

## 16.4 页面右侧标注必须能和左侧界面一一对上

后续页面的“页面逻辑标注”不能只是右侧独立说明文字，必须满足：

1. 左侧真实界面中有清晰编号锚点
2. 右侧说明与编号一一对应
3. 编号要足够显眼，不能藏在细节里
4. 编号要落在关键结构本体上，而不是落在边缘装饰上

建议统一规则：

- `1` 顶部导航 / 顶部状态识别区
- `2` 全局状态条
- `3` 主 transcript 区
- `4` 当前焦点块
- `5` detail panel
- `6` action sheet / 当前块动作区
- `7` 快捷键提示区
- `8` 命令输入区

如果某一页结构不同，也必须保证：

- 左侧有编号锚点
- 右侧逐条解释编号含义

## 16.5 页面旁侧空白区应承担什么作用

后续 HTML 页面右侧空白区，统一用于以下三类信息：

### A. 页面作用

说明这个页面解决什么问题。

### B. 开发者使用逻辑

说明开发者进入页面后通常按什么顺序使用。

### C. 页面逻辑标注

说明左侧各编号区域分别是什么、负责什么功能。

右侧不建议再放：

- 设计讨论过程
- 方案对比
- 架构长篇解释
- 为什么这样做更合理

右侧要更像：

> 交互说明卡 + 页面结构索引卡

---

## 17. 工程总览终端界面的完整交互逻辑（最终口径）

这一节用于把刚刚已经落下来的第一页 HTML，抽象成后续可复用的模板。

## 17.1 进入命令

典型进入命令：

- `agent doctor`
- `agent validate`
- `agent deps doctor`

其中第一页原型默认以：

- `agent doctor`

作为进入命令。

## 17.2 页面作用

工程总览页用于回答 4 个问题：

1. 当前工程是否健康
2. 当前有哪些 blocker
3. 下一步应该修什么
4. 可以从哪里继续进入更深层检查或修复

## 17.3 开发者使用逻辑

开发者进入该页面后的标准使用顺序建议固定为：

1. 看顶部状态条，确认项目、命令、模式、blocker 数
2. 在 transcript 中快速扫读摘要块
3. 将焦点移动到失败块 / blocker 块
4. 在 detail panel 中查看当前焦点块的详细信息
5. 在 action sheet 中决定下一步动作
6. 继续执行命令、打开文件或进入下一张页面

## 17.4 页面内的固定结构

第一页后续复用时，固定结构应为：

1. 顶部识别条
2. 全局状态条
3. 主 transcript 区
4. 底部 detail panel
5. 底部快捷键提示区
6. 底部命令输入区
7. 右侧页面作用 / 使用逻辑 / 逻辑标注区

## 17.5 页面内的关键状态

第一页建议固定表现这些状态：

- 当前命令已执行
- 当前工程存在 blocker
- 当前焦点停在失败块
- 当前失败块已展开关键原因
- detail panel 已同步显示失败详情
- action sheet 已显示下一步动作

## 17.6 当前页的默认焦点规则

工程总览页建议默认焦点遵循：

1. 若存在 blocker，则默认聚焦第一个 blocker 块
2. 若无 blocker，则默认聚焦 Summary 或 Next Actions 块
3. 当前焦点块应具备明显高亮
4. 当前焦点块应驱动 detail panel 内容刷新

---

## 18. 后续页面的统一实现模板

后续所有页面都建议按与第一页相同的结构来输出 HTML。

统一模板如下：

### 18.1 页面头部

必须包含：

- 页面名称
- 进入命令
- 页面作用

### 18.2 左侧主界面

必须包含：

- 顶部识别条
- 状态条
- transcript 主区
- 当前焦点块
- detail panel
- action sheet
- 快捷键提示
- 命令输入区

### 18.3 右侧说明区

必须包含：

- 页面作用
- 开发者使用逻辑
- 页面逻辑标注

### 18.4 左右联动

必须做到：

- 左侧有编号锚点
- 右侧有对应编号说明
- 当前焦点块与右侧说明能相互定位

---

## 19. 后续页面实现规划（按同一输出规范）

为了让后续 Agent 能直接继续出网页，这里给出下一批页面的固定规划。

## 19.1 页面二：Skill / Tool 对象验证终端界面

### 进入命令

- `agent skill test <skill_id>`
- `agent tool test <tool_id>`

### 页面作用

用于查看某个 Skill / Tool 对象本身是否可用，重点看：

- schema / contract
- prompt 变量
- 运行时依赖
- tool 连接关系
- 风险元数据

### 页面结构重点

建议块顺序：

1. Command
2. Object Summary
3. Contracts
4. Prompt / Runtime
5. Risk / Policy
6. Next Actions
7. Report / Paths

### 页面交互重点

- 默认焦点优先落在 `FAIL` 块
- detail panel 显示缺失变量 / 缺失依赖 / 关联文件
- action sheet 提供“打开 prompt / 打开 schema / 打开依赖说明 / 重试测试”

## 19.2 页面三：Prompt 渲染与诊断终端界面

### 进入命令

- `agent prompt render <skill_id>`

### 页面作用

用于查看 Prompt 组合后的真实渲染结果，并定位：

- layer 叠加关系
- 缺失变量
- 覆盖冲突
- preview 与全文入口

### 页面结构重点

建议块顺序：

1. Command
2. Context
3. Layers
4. Variables
5. Diff / Override
6. Preview
7. Export

### 页面交互重点

- 默认焦点优先落在 `Variables` 或 `Diff` 块
- detail panel 显示变量来源、缺失原因、fallback 状态
- action sheet 提供“看全文 / 看 diff / 打开导出文件 / 打开关联 prompt 文件”

## 19.3 页面四：线程调试运行终端界面

### 进入命令

- `agent run`
- `agent debug`
- `agent replay`

### 页面作用

用于展示一次真实运行的完整事件流，重点看：

- 当前运行到哪一步
- 当前卡在哪个治理点
- 工具、网络、审批、TDC 各自状态如何
- 最终交付是否成功、降级或阻断

### 页面结构重点

建议块顺序：

1. Command
2. Context
3. Plan
4. Tool / Network / Command Exec 活动块
5. Policy / Approval
6. Checkpoint
7. TDC / Release Check
8. Final Delivery

### 页面交互重点

- 默认焦点优先落在 `RUNNING`、`WAITING_APPROVAL`、`DEGRADED` 或 `FAIL` 块
- detail panel 显示当前活动块的参数、策略、结果摘要
- action sheet 提供“查看参数 / 查看结果 / 批准 / 拒绝 / 重试 / 查看原始日志”

## 19.4 页面五：测试与治理终端界面

### 进入命令

- `agent test`
- `agent test governance`

### 页面作用

用于查看测试总体质量与治理边界是否成立，重点看：

- 哪一组测试失败
- 是否命中 workspace / approval / network / TDC 问题
- 哪些失败是 review blocker

### 页面结构重点

建议块顺序：

1. Command
2. Scope
3. Summary
4. Groups
5. Top Failures
6. Replay Recommendation
7. Reports

### 页面交互重点

- 默认焦点优先落在治理失败块
- detail panel 显示 expected / actual / impact / related case
- action sheet 提供“重放该 case / 查看关联 run / 查看策略差异 / 打开报告文件”

## 19.5 页面六：预检与打包终端界面

### 进入命令

- `agent preflight`
- `agent package`
- `agent inspect-package`

### 页面作用

用于查看当前项目是否可进入打包与交付阶段，重点看：

- readiness
- governance blocker
- dependency freeze
- package 内容
- 交付物路径

### 页面结构重点

建议块顺序：

1. Command
2. Package Info / Context
3. Tests / Governance
4. Dependencies
5. Registry / Manifest
6. TDC Export
7. Readiness
8. Package Output / Paths

### 页面交互重点

- 默认焦点优先落在 `Readiness` 或 `FAIL Stage` 块
- detail panel 显示失败 stage、阻塞原因、受影响交付物
- action sheet 提供“打开 manifest / 打开 package / 重新 preflight / 查看摘要 JSON”

---

## 20. 后续 Agent 继续出网页时必须遵守的输出规范

为了让后续 HTML 页面风格稳定，下面这些要求应视为强约束。

## 20.1 页面内必须写清楚三件事

每张页面必须明确写出：

1. 页面作用
2. 进入命令
3. 开发者使用逻辑

## 20.2 页面必须有左侧真实界面 + 右侧说明区

左侧负责画真实界面。

右侧负责补充：

- 页面作用
- 开发者使用逻辑
- 页面逻辑标注

## 20.3 右侧说明必须和左侧编号锚点对齐

不能只在右侧写编号，不在左侧落点。

必须做到：

- 左侧每个关键区域有编号
- 右侧对这些编号逐条解释
- 编号在视觉上足够明显

## 20.4 页面内不再写“设计讨论文案”

后续 HTML 页面内应避免：

- 为什么更适合一期
- 为什么不用另一种方案
- 设计过程说明
- 讨论式口吻

统一改成“最终界面表达”。

## 20.5 页面必须体现交互，不只是静态排版

至少要体现：

- 当前焦点块
- detail panel 联动
- action sheet 联动
- 快捷键提示
- 命令输入区

## 20.6 页面默认优先展示 blocker / failure / active block

若页面中存在：

- blocker
- failure
- waiting approval
- degraded release
- running tool

则默认焦点应优先落在这些块上。

## 20.7 页面文案应偏开发者操作语气

即：

- 说明当前状态
- 说明当前动作
- 说明下一步能做什么

而不是偏产品汇报语气。

---

## 21. 下一步执行建议

基于当前文档，后续继续出网页时建议按以下顺序：

1. 页面二：Skill / Tool 对象验证终端界面
2. 页面三：Prompt 渲染与诊断终端界面
3. 页面四：线程调试运行终端界面
4. 页面五：测试与治理终端界面
5. 页面六：预检与打包终端界面

每一页都使用与第一页一致的结构：

- 左侧真实界面
- 右侧页面作用 / 使用逻辑 / 编号标注
- 单列 transcript
- 底部 detail panel
- action sheet
- 命令入口与快捷键提示

---

## 22. HTML 原型索引

为了便于后续继续迭代，这里给出当前第一批 HTML 原型的固定索引。

### 22.1 页面清单

1. 工程总览终端界面  
  [项目管理/05_DevKit一期原型页面细化_第一批_01工程总览终端界面.html](05_DevKit%E4%B8%80%E6%9C%9F%E5%8E%9F%E5%9E%8B%E9%A1%B5%E9%9D%A2%E7%BB%86%E5%8C%96_%E7%AC%AC%E4%B8%80%E6%89%B9_01%E5%B7%A5%E7%A8%8B%E6%80%BB%E8%A7%88%E7%BB%88%E7%AB%AF%E7%95%8C%E9%9D%A2.html)

2. Skill / Tool 对象验证终端界面  
  [项目管理/05_DevKit一期原型页面细化_第一批_02SkillTool对象验证终端界面.html](05_DevKit%E4%B8%80%E6%9C%9F%E5%8E%9F%E5%9E%8B%E9%A1%B5%E9%9D%A2%E7%BB%86%E5%8C%96_%E7%AC%AC%E4%B8%80%E6%89%B9_02SkillTool%E5%AF%B9%E8%B1%A1%E9%AA%8C%E8%AF%81%E7%BB%88%E7%AB%AF%E7%95%8C%E9%9D%A2.html)

3. Prompt 渲染与诊断终端界面  
  [项目管理/05_DevKit一期原型页面细化_第一批_03Prompt渲染与诊断终端界面.html](05_DevKit%E4%B8%80%E6%9C%9F%E5%8E%9F%E5%9E%8B%E9%A1%B5%E9%9D%A2%E7%BB%86%E5%8C%96_%E7%AC%AC%E4%B8%80%E6%89%B9_03Prompt%E6%B8%B2%E6%9F%93%E4%B8%8E%E8%AF%8A%E6%96%AD%E7%BB%88%E7%AB%AF%E7%95%8C%E9%9D%A2.html)

4. 线程调试运行终端界面  
  [项目管理/05_DevKit一期原型页面细化_第一批_04线程调试运行终端界面.html](05_DevKit%E4%B8%80%E6%9C%9F%E5%8E%9F%E5%9E%8B%E9%A1%B5%E9%9D%A2%E7%BB%86%E5%8C%96_%E7%AC%AC%E4%B8%80%E6%89%B9_04%E7%BA%BF%E7%A8%8B%E8%B0%83%E8%AF%95%E8%BF%90%E8%A1%8C%E7%BB%88%E7%AB%AF%E7%95%8C%E9%9D%A2.html)

5. 测试与治理终端界面  
  [项目管理/05_DevKit一期原型页面细化_第一批_05测试与治理终端界面.html](05_DevKit%E4%B8%80%E6%9C%9F%E5%8E%9F%E5%9E%8B%E9%A1%B5%E9%9D%A2%E7%BB%86%E5%8C%96_%E7%AC%AC%E4%B8%80%E6%89%B9_05%E6%B5%8B%E8%AF%95%E4%B8%8E%E6%B2%BB%E7%90%86%E7%BB%88%E7%AB%AF%E7%95%8C%E9%9D%A2.html)

6. 预检与打包终端界面  
  [项目管理/05_DevKit一期原型页面细化_第一批_06预检与打包终端界面.html](05_DevKit%E4%B8%80%E6%9C%9F%E5%8E%9F%E5%9E%8B%E9%A1%B5%E9%9D%A2%E7%BB%86%E5%8C%96_%E7%AC%AC%E4%B8%80%E6%89%B9_06%E9%A2%84%E6%A3%80%E4%B8%8E%E6%89%93%E5%8C%85%E7%BB%88%E7%AB%AF%E7%95%8C%E9%9D%A2.html)

### 22.2 建议浏览顺序

建议按开发者真实工作流浏览：

1. 工程总览
2. Skill / Tool 对象验证
3. Prompt 渲染与诊断
4. 线程调试运行
5. 测试与治理
6. 预检与打包

这个顺序本身也可视为后续产品 onboarding、演示和评审时的标准浏览路径。

---

## 23. 整体开发者使用逻辑（跨页面）

为了让后续 Agent 在继续出图时不只画单页，而是理解整套终端原型的使用闭环，这里补充一份跨页面的整体使用逻辑。

## 23.1 开发者真实工作主线

在一期 DevKit 中，开发者通常不会随机进入页面，而是沿着下面这条主线往前走：

### 阶段一：进入项目，先看工程是否健康

入口命令：

- `agent doctor`
- `agent validate`

开发者先确认：

- 项目能不能继续开发
- 是否缺关键文件
- 是否缺凭证 / 依赖 / boundary
- 当前 blocker 是什么

对应页面：

- 工程总览终端界面

### 阶段二：查看单个 Skill / Tool 对象是否可用

入口命令：

- `agent skill test <skill_id>`
- `agent tool test <tool_id>`

开发者此时通常已经知道项目有问题，但还要继续确认：

- 问题是工程级还是对象级
- 是 schema 问题、prompt 问题还是 runtime 依赖问题

对应页面：

- Skill / Tool 对象验证终端界面

### 阶段三：专门处理 Prompt 问题

入口命令：

- `agent prompt render <skill_id>`

当开发者发现：

- 缺变量
- mode overlay 异常
- preview 不符合预期

就会进入 Prompt 渲染与诊断页，查看 layer、variable、preview、diff。

对应页面：

- Prompt 渲染与诊断终端界面

### 阶段四：进入真实运行或调试

入口命令：

- `agent run`
- `agent debug`
- `agent replay`

当对象本身基本通过后，开发者会关心：

- 真正运行时会不会卡在 policy / approval / network / TDC
- 当前 run 到哪一步
- 当前是不是需要人工决策

对应页面：

- 线程调试运行终端界面

### 阶段五：回到测试与治理验证

入口命令：

- `agent test`
- `agent test governance`

当 run/debug 可走通后，开发者还要确认：

- 这些行为是否真的符合治理边界
- review blocker 是否清空
- 哪些 case 仍需 replay

对应页面：

- 测试与治理终端界面

### 阶段六：最后进入预检与打包

入口命令：

- `agent preflight`
- `agent package`
- `agent inspect-package`

开发者此时最终要确认：

- readiness 是否为 READY
- 是否还存在 package blocker
- 产物内容和路径是否完整

对应页面：

- 预检与打包终端界面

## 23.2 跨页面的标准交互节奏

虽然页面不同，但后续所有 HTML 原型都应遵守同一套交互节奏：

1. 开发者输入命令进入页面
2. 页面显示摘要态与默认焦点块
3. 开发者在 transcript 中移动焦点
4. 当前焦点块驱动 detail panel 联动
5. 开发者从 action sheet 选择动作
6. 决定继续展开、打开文件、执行下一条命令或切到下一页

也就是说，后续不论是什么页面，都要让开发者始终保持这套稳定心智：

> 命令进入 → transcript 浏览 → 焦点切换 → detail panel 查看 → action sheet 决策 → 下一步动作

## 23.3 跨页面默认焦点规则

后续所有页面继续出图时，默认焦点建议遵循一致规则：

1. 若存在 blocker / failure，则优先聚焦第一个 blocker / failure 块
2. 若存在 `WAITING_APPROVAL` / `RUNNING` / `DEGRADED`，则优先聚焦当前活跃治理块
3. 若没有失败类块，则聚焦 Summary / Next Actions / Readiness 块

这条规则非常关键，因为它决定了页面的默认阅读入口。

---

## 24. 整体使用场景

为了保证后续 Agent 继续出图时，能够把页面放回真实使用情境，下面补充几类典型使用场景。

## 24.1 场景一：新建或刚接手一个 Agent 项目

开发者通常会：

1. 进入工程总览页
2. 看 blocker
3. 决定先修项目级问题还是对象级问题

这一场景最常用页面：

- 工程总览终端界面
- Skill / Tool 对象验证终端界面

## 24.2 场景二：Prompt 一直渲染不对

开发者通常已经知道：

- 项目能跑
- 但 prompt 输出不对

这时会直接进入：

- Prompt 渲染与诊断终端界面

重点动作是：

- 查变量
- 看 layer
- 看 diff
- 看 preview

## 24.3 场景三：真实运行卡在审批或治理边界

开发者此时要解决的不是对象定义，而是运行时行为：

- 为什么停住
- 当前能否批准
- deny 后会怎样
- TDC 为什么降级

这时会进入：

- 线程调试运行终端界面

## 24.4 场景四：准备进入 review / publish 前自测

开发者此时需要看：

- 还有哪些治理 blocker
- 是不是某个 case 打穿了边界
- 是否需要 replay

这时会进入：

- 测试与治理终端界面

## 24.5 场景五：准备导出 / 打包 / 提交审核

开发者最后关心：

- readiness 是否通过
- package 内容是否完整
- sbom / manifest / dependency freeze 是否齐全

这时会进入：

- 预检与打包终端界面

---

## 25. 后续继续出网页时的直接执行规则

后续若继续增加新的 HTML 页面，Agent 应直接遵循以下规则：

1. 每张页面必须明确写出进入命令
2. 每张页面必须明确写出页面作用
3. 每张页面必须写出开发者使用逻辑
4. 每张页面必须包含完整交互闭环
5. 每张页面必须有左侧真实界面与右侧说明区
6. 右侧说明区必须至少包含：页面作用、开发者使用逻辑、页面逻辑标注
7. 左侧必须有和右侧说明对齐的编号锚点
8. 页面默认焦点优先落在 blocker / failure / active block
9. detail panel 和 action sheet 必须随当前焦点块联动
10. 页面文案必须偏开发者操作语气，而不是产品汇报语气

这样后续即使继续补第二批、第三批网页，也能保持统一输出口径。
