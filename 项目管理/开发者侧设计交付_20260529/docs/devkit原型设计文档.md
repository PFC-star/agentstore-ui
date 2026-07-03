# DevKit原型设计文档

版本：v0.1  
日期：2026-05-29  
定位：一期终端优先原型（Terminal-first），用于页面级评审与后续 HTML 原型实现对齐。

---

## 1. 文档说明

- 本文档用于统一 DevKit 原型页面结构与关键页面细节。
- 本文档采用“一个页面一个标题”的组织方式。
- 当前重点页为 P05（Run Trace Waterfall，No Plan 模式），已给出完整瀑布流示例和 JSON 字段规范。
- 其他页面先预留结构位，后续逐页补全。

---

## 2. 页面目录（一个页面一个标题）

### P01 启动、登录与离线入口（终端）
> 预留：`trismind` 启动、在线/离线判断、SaaS 登录/注册跳转、离线进入。

### P02 欢迎页与项目入口（终端）
> 预留：Agent Core / DevKit 版本、New/Open/Delete Project、Search、Usage/Quota、Help。

### P03 项目主页与 Configure（终端）
> 预留：项目状态、IDE 连接、`/configure` 打开配置文件、命令可用性提示。

### P04 运行前状态总览（终端）
> 预留：workspace/session 挂靠、append/write 模式、run policy、输入任务摘要。

### P05 Run Trace Waterfall（终端，No Plan）
> 重点页面：本页完整定义见下文第 3、4、5 节。

### P06 Trace 事件详情聚焦（终端）
> 预留：按事件查看完整 payload、错误与修复建议。

### P07 Workspace/Artifact 结果查看（终端）
> 预留：产物路径、体积、规则校验结果、打开入口。

### P08 Test 报告（终端）
> 预留：`/test` 用例矩阵、artifact rules、失败定位、复跑命令。

### P09 Submit 前确认（终端）
> 预留：版本号、`--note`、AI submit 建议、test 状态强提示、是否继续提交。

### P10 Submit 结果（终端）
> 预留：submission id、提交版本、review status 入口、SaaS 审核详情跳转。

### P11 Review Status（终端 / SaaS）
> 预留：审核状态、阶段、更新时间、需要补充的说明。

### P12 Update（终端）
> 预留：基于当前版本差异生成更新版本、note、是否提交新版本；不包含反馈复现。

### P13 异常场景总览（终端）
> 预留：权限、鉴权、连接、配置、规则失败等异常合集。

### P14 快捷键与命令帮助（终端）
> 预留：全局键位、Slash 命令、常用修复命令索引。

---

## 3. P05 页面目标与范围

### 3.1 页面目标

- 在终端单栏中展示完整运行 trace。
- 第一层为 AI 步骤名（Step）。
- 第二层为固定 OP（按时序）。
- 第三层为 OP 详情（可逐层展开）。
- 支持键盘优先交互。

### 3.2 约束

- `plan_mode` = `none`。
- 不展示 identity、view。
- 不单独设置 `tool_result` OP；tool 输出归属 `tool_call` 内部。
- `knowledge_index_update` 不作为开发者可见 OP，归并到 `knowledge_retrieval.detail`。

### 3.3 固定 OP（P05，最小集）

- `session_start`
- `prompt_rendered`
- `knowledge_retrieval`
- `skill_call`
- `tool_call`
- `user_interaction`（如发生）
- `auth_event`（如发生）
- `permission_decision`（如发生）
- `error_observation`（可选，通常合并到失败 OP 内）
- `tdc_decision`（可选）

### 3.4 扩展 OP 覆盖（补齐到文档，不强制在当前 HTML 一次性展示）

> 目标：提升运行可观测性与复现能力。以下为建议补齐的开发者可见 OP 目录。

- 检索类：`builtin.text_search`、`builtin.file_search`
- 代码执行类：`python.run`、`node.run`、`shell.exec`、`notebook.run_cell`
- 质量校验类：`test`、`lint`、`build`
- 文件与产物类：`workspace_file.read`、`workspace_file.patch`、`artifact_emit`、`diff`
- 外部系统类：`http.request`、`mcp.*`（如 GitHub/Jira/Linear）

说明：
- 以上扩展项在渲染时按“工具名事件”呈现，不要求显示 `tool_call` 字样。
- 失败事件仍以该工具事件自身承载 `error` 字段，不新增独立 `tool_result`。
- 现有 `knowledge_index_update` 仍不单独暴露，继续并入 `knowledge_retrieval.detail`。

---

## 4. P05 终端瀑布流完整示例

```text
┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
│ Agent DevKit · project: market-research-agent                                                    │
│ capability_mode: advanced · permission_profile: web_research · plan_mode: none                  │
│ run_policy: balanced · workspace: ws_dev_042                                                     │
├──────────────────────────────────────────────────────────────────────────────────────────────────┤
│ Filter: all  Status: all  Search: _                                                              │
│ Keys: ↑/↓ move | Enter expand | Esc collapse | →/← section | / search | n/N next | E error | T trace │
├──────────────────────────────────────────────────────────────────────────────────────────────────┤

[STEP] 初始化会话
  AI_step_title: "建立运行上下文并加载策略"

  └─ [op] ✅ session_start                                                     7ms
      detail
        project: market-research-agent
        capability_mode: advanced
        permission_profile: web_research
        plan_mode: none
        run_policy: balanced
        workspace: ws_dev_042
        quota_hint: 82%

────────────────────────────────────────────────────────────────────────────────────────────────────

[STEP] 渲染 Agent 级 Prompt
  AI_step_title: "融合平台/企业/开发者/用户层约束"

  └─ [op] ✅ prompt_rendered                                                    46ms
      detail
        scope: agent

        layers_applied（按 V2 层级）

        1) 平台根系统提示词
           prompt:
             你是平台托管的开发辅助 Agent。必须遵守安全红线与审计要求。
             禁止伪造引用，禁止未授权高风险动作。

        2) 企业治理提示词
           prompt:
             输出需可追溯证据来源；外部写操作需授权；禁止泄露企业敏感信息。

        3) 开发者Agent定义提示词
           prompt:
             你是竞品研究分析 Agent，目标输出结构化报告（总结/竞品/风险/来源）。

        4) Tool/Skill局部任务提示词
           prompt:
             （当前 agent 级未命中 skill 局部提示词）

        5) 用户全局偏好提示词
           prompt:
             中文输出，先结论后细节，风险单列。

        6) 用户Agent级定制提示词
           prompt:
             必须包含“商业可行性”章节，每条结论后附证据标号。

        7) 本次用户任务提示词
           prompt:
             请基于 workspace/input 与知识库生成 2026 AI IDE 竞品分析报告，
             输出至 workspace/output/report.md。

        variables_injected
          market_segment = "AI IDE"
          output_lang = "zh-CN"
          required_sections = ["Executive Summary","Competitors","Risks","Sources"]
          output_file = "workspace/output/report.md"
          citation_required = true

        effective_prompt_snapshot
          （完整渲染文本，可展开查看全文）

────────────────────────────────────────────────────────────────────────────────────────────────────

[STEP] 知识检索与证据构建
  AI_step_title: "检索索引源并获取可引用证据"

  └─ [op] ✅ knowledge_retrieval                                               189ms
      detail
        query
          "2026 AI IDE 竞品格局、定价、治理能力差异"

        retrieval_config
          top_k=8
          filter={region:["cn","intl"], freshness:"12m"}
          rerank=true

        indexed_sources（参与本次检索的索引源）
          - knowledge/research/market_notes.md
          - knowledge/research/pricing_snapshot_2026q1.md
          - knowledge/research/governance_matrix.md
          - workspace/input/customer_feedback.csv
          - workspace/input/competitor_features.xlsx
          - workspace/input/internal_positioning.md

        hits
          [1] source=market_notes.md chunk=mn_021 score=0.93
              content="企业采购更看重治理与可观测性..."
          [2] source=pricing_snapshot_2026q1.md chunk=ps_004 score=0.91
              content="Competitor-A: Pro $29, Enterprise $79..."
          [3] source=governance_matrix.md chunk=gm_013 score=0.88
              content="高风险动作默认 deny 或 user_confirm..."
          [4] source=customer_feedback.csv row=24 score=0.86
              content="反馈：风险章节缺失，引用不稳定..."

        citations
          - market_notes.md#section-2
          - pricing_snapshot_2026q1.md#table-1
          - governance_matrix.md#R3-R4
          - customer_feedback.csv#line-24

────────────────────────────────────────────────────────────────────────────────────────────────────

[STEP] 触发技能并执行工具链
  AI_step_title: "进入 research_report 路径并完成外部/本地操作"

  ├─ [op] ✅ skill_call                                                         4ms
  │   detail
  │     skill_name: research_report
  │     invoke_note: 按报告模板组织证据、风险与来源
  │
  ├─ [op] ✅ prompt_rendered                                                    33ms
  │   detail
  │     scope: skill:research_report
  │     layers_applied: 同 7 层，且第 4 层命中 research_report/prompt.md
  │     variables_injected:
  │       section_template = ["Executive Summary","Competitors","Risks","Sources","商业可行性"]
  │       citation_format = "[S{n}]"
  │     effective_prompt_snapshot: （完整 skill 级渲染文本）
  │
  ├─ [op] ✅ tool_call:builtin.web_search                                       612ms
  │   detail
  │     tool_name: builtin.web_search
  │     tool_type: builtin
  │     policy: capability=web.read, control=auto_permissions, risk=R1
  │
  │     input（完整）
  │       {
  │         "query": "DevKit terminal trace governance best practices 2026",
  │         "limit": 5,
  │         "domains": ["official", "trusted_docs"],
  │         "lang": "zh-CN"
  │       }
  │
  │     output（完整）
  │       [
  │         {"title":"DevKit Terminal TUI Guidelines","url":"https://.../tui","score":0.92},
  │         {"title":"Permission Profile Design","url":"https://.../policy","score":0.89},
  │         {"title":"Trace Event Conventions","url":"https://.../trace","score":0.87}
  │       ]
  │
  │     side_effects
  │       - none
  │
  ├─ [op] ✅ tool_call:builtin.text_search                                    74ms
  │   detail
  │     tool_name: builtin.text_search
  │     tool_type: builtin
  │     policy: capability=workspace.read, control=auto_permissions, risk=R1
  │
  │     input（完整）
  │       {
  │         "path_glob": "workspace/input/**/*.md",
  │         "query": "(风险|治理|权限)",
  │         "mode": "regex",
  │         "flags": "i",
  │         "max_matches": 20
  │       }
  │
  │     output（完整）
  │       {
  │         "total_matches": 6,
  │         "files": [
  │           {
  │             "path": "workspace/input/internal_positioning.md",
  │             "matches": [
  │               {"line": 42, "text": "...风险治理与权限审批..."},
  │               {"line": 87, "text": "...高风险动作需 user_confirm..."}
  │             ]
  │           }
  │         ]
  │       }
  │
  │     side_effects
  │       - none
  │
  ├─ [op] ❌ tool_call:mcp.github.create_issue                                  58ms
  │   detail
  │     tool_name: mcp.github.create_issue
  │     tool_type: mcp
  │     policy: capability=ticket.create, control=user_confirm, risk=R3
  │     auth: auth_ref=github.default, connection_state=missing
  │
  │     input（完整）
  │       {
  │         "repo":"org/research",
  │         "title":"Sync competitor analysis findings",
  │         "labels":["agent","analysis","sync"]
  │       }
  │
  │     output
  │       null
  │
  │     error
  │       error_code: CONNECTION_REQUIRED
  │       message: github.default is not bound
  │       retryable: true
  │       fix_hint: /mcp auth github
  │
  ├─ [op] ✅ auth_event                                                         15ms
  │   detail
  │     provider: GitHub
  │     auth_ref: github.default
  │     state: required
  │     required_scopes: ["issues:read","issues:write"]
  │     current_scopes: []
  │     auth_url: https://auth.example.com/connect/github.default
  │
  ├─ [op] ✅ user_interaction                                                   26ms
  │   detail
  │     interaction_type: confirm_action
  │     question_or_action: 是否打开浏览器完成 GitHub 授权？
  │     options: ["Allow once","Deny"]
  │     user_choice: "Allow once"
  │     decision_scope: "current session"
  │
  ├─ [op] ✅ permission_decision                                                 6ms
  │   detail
  │     target_tool: mcp.github.create_issue
  │     capability: ticket.create
  │     control: user_confirm
  │     decision: allow_once
  │     reason: user confirmed authorization flow
  │
  ├─ [op] ✅ auth_event                                                        334ms
  │   detail
  │     provider: GitHub
  │     auth_ref: github.default
  │     state: bound
  │     required_scopes: ["issues:read","issues:write"]
  │     current_scopes: ["issues:read","issues:write"]
  │
  ├─ [op] ✅ tool_call:mcp.github.create_issue                                 291ms
  │   detail
  │     input（完整）
  │       {
  │         "repo":"org/research",
  │         "title":"Sync competitor analysis findings",
  │         "labels":["agent","analysis","sync"]
  │       }
  │     output（完整）
  │       {
  │         "issue_id": 1423,
  │         "url": "https://github.com/org/research/issues/1423",
  │         "state": "open"
  │       }
  │     side_effects
  │       - external_write: github.issue.create#1423
  │
  └─ [op] ✅ tool_call:builtin.workspace_file.write                            148ms
      detail
        tool_name: builtin.workspace_file.write
        tool_type: builtin
        policy: capability=workspace.write, control=auto_permissions, risk=R2

        input（完整）
          {
            "path":"workspace/output/report.md",
            "content":"# 2026 AI IDE 竞品分析报告\n\n## Executive Summary\n...",
            "overwrite": false
          }

        output（完整）
          {
            "written": true,
            "path": "workspace/output/report.md",
            "bytes": 18642,
            "encoding": "utf-8",
            "overwrite": false
          }

        side_effects
          - file_write: workspace/output/report.md

────────────────────────────────────────────────────────────────────────────────────────────────────

[STEP] 可选治理决策
  AI_step_title: "交付前约束检查"

  └─ [op] ✅ tdc_decision                                                       18ms
      detail
        constraint: factual_consistency
        decision: pass
        reason: all major claims linked to citations
        action: none

────────────────────────────────────────────────────────────────────────────────────────────────────

Footer
  trace_source: .trismind/runs/<run_id>/trace.jsonl
  next: /test -> /submit
```

---

## 5. P05 对应 JSON 字段规范与样例

### 5.1 JSON 顶层结构

```json
{
  "page_id": "P05",
  "page_name": "run_trace_waterfall_no_plan",
  "run_context": {
    "project": "market-research-agent",
    "capability_mode": "advanced",
    "permission_profile": "web_research",
    "plan_mode": "none",
    "run_policy": "balanced",
    "workspace": "ws_dev_042"
  },
  "steps": []
}
```

### 5.2 Step 结构

```json
{
  "step_title": "渲染 Agent 级 Prompt（任务主上下文）",
  "ops": []
}
```

### 5.3 OP 通用字段

```json
{
  "op_name": "prompt_rendered",
  "status": "ok",
  "duration_ms": 46,
  "summary_line": "scope=agent, layers=7",
  "trace_ref": ".trismind/runs/run_20260529_001/trace.jsonl#event_01",
  "detail": {}
}
```

### 5.4 各 OP detail 字段

#### A) session_start.detail

```json
{
  "project": "market-research-agent",
  "capability_mode": "advanced",
  "permission_profile": "web_research",
  "plan_mode": "none",
  "run_policy": "balanced",
  "workspace": "ws_dev_042",
  "quota_hint": "82%"
}
```

#### B) prompt_rendered.detail

```json
{
  "scope": "agent",
  "layers_applied": [
    {"name": "平台根系统提示词", "prompt": "...完整文本..."},
    {"name": "企业治理提示词", "prompt": "...完整文本..."},
    {"name": "开发者Agent定义提示词", "prompt": "...完整文本..."},
    {"name": "Tool/Skill局部任务提示词", "prompt": "...完整文本或未命中说明..."},
    {"name": "用户全局偏好提示词", "prompt": "...完整文本..."},
    {"name": "用户Agent级定制提示词", "prompt": "...完整文本..."},
    {"name": "本次用户任务提示词", "prompt": "...完整文本..."}
  ],
  "variables_injected": [
    {"name": "market_segment", "value": "AI IDE"},
    {"name": "output_lang", "value": "zh-CN"},
    {"name": "output_file", "value": "workspace/output/report.md"}
  ],
  "effective_prompt_snapshot": "...完整渲染文本..."
}
```

#### C) knowledge_retrieval.detail

```json
{
  "query": "2026 AI IDE 竞品格局、定价、治理能力差异",
  "retrieval_config": {
    "top_k": 8,
    "filter": {"region": ["cn", "intl"], "freshness": "12m"},
    "rerank": true
  },
  "indexed_sources": [
    "knowledge/research/market_notes.md",
    "knowledge/research/pricing_snapshot_2026q1.md",
    "workspace/input/customer_feedback.csv"
  ],
  "hits": [
    {"source": "market_notes.md", "chunk": "mn_021", "score": 0.93, "content": "..."},
    {"source": "pricing_snapshot_2026q1.md", "chunk": "ps_004", "score": 0.91, "content": "..."}
  ],
  "citations": [
    "market_notes.md#section-2",
    "pricing_snapshot_2026q1.md#table-1"
  ]
}
```

#### D) skill_call.detail

```json
{
  "skill_name": "research_report",
  "invoke_note": "按报告模板组织证据、风险与来源"
}
```

#### E) tool_call.detail

```json
{
  "tool_name": "builtin.web_search",
  "tool_type": "builtin",
  "policy": {
    "capability": "web.read",
    "control": "auto_permissions",
    "risk": "R1"
  },
  "auth": {
    "auth_ref": null,
    "connection_state": null
  },
  "input": {
    "query": "DevKit terminal trace governance best practices 2026",
    "limit": 5
  },
  "output": [
    {"title": "DevKit Terminal TUI Guidelines", "url": "https://...", "score": 0.92}
  ],
  "side_effects": ["none"]
}
```

正则/文本搜索示例：

```json
{
  "tool_name": "builtin.text_search",
  "tool_type": "builtin",
  "policy": {
    "capability": "workspace.read",
    "control": "auto_permissions",
    "risk": "R1"
  },
  "auth": {
    "auth_ref": null,
    "connection_state": null
  },
  "input": {
    "path_glob": "workspace/input/**/*.md",
    "query": "(风险|治理|权限)",
    "mode": "regex",
    "flags": "i",
    "max_matches": 20
  },
  "output": {
    "total_matches": 6,
    "files": [
      {
        "path": "workspace/input/internal_positioning.md",
        "matches": [
          {"line": 42, "text": "...风险治理与权限审批..."}
        ]
      }
    ]
  },
  "side_effects": ["none"]
}
```

失败场景：

```json
{
  "tool_name": "mcp.github.create_issue",
  "tool_type": "mcp",
  "policy": {
    "capability": "ticket.create",
    "control": "user_confirm",
    "risk": "R3"
  },
  "auth": {
    "auth_ref": "github.default",
    "connection_state": "missing"
  },
  "input": {
    "repo": "org/research",
    "title": "Sync competitor analysis findings"
  },
  "output": null,
  "error": {
    "error_code": "CONNECTION_REQUIRED",
    "message": "github.default is not bound",
    "retryable": true,
    "fix_hint": "/mcp auth github"
  }
}
```

#### F) user_interaction.detail

```json
{
  "interaction_type": "confirm_action",
  "question_or_action": "是否打开浏览器完成 GitHub 授权？",
  "options": ["Allow once", "Deny"],
  "input_mode": "short_token",
  "accepted_inputs": ["y", "n", "1", "2"],
  "input_mapping": {
    "y": "Allow once",
    "n": "Deny",
    "1": "Allow once",
    "2": "Deny"
  },
  "user_choice": "Allow once",
  "user_input": "y",
  "decision_scope": "current session"
}
```

可选 `interaction_type` 建议值：
- `confirm_action`（二选一，典型输入：`y/n` 或 `1/2`）
- `choose_option`（多选一，典型输入：`1,2,3...`）
- `provide_input`（自由文本，输入后回车提交）

#### G) auth_event.detail

```json
{
  "provider": "GitHub",
  "auth_ref": "github.default",
  "state": "required",
  "required_scopes": ["issues:read", "issues:write"],
  "current_scopes": [],
  "auth_url": "https://auth.example.com/connect/github.default"
}
```

#### H) permission_decision.detail

```json
{
  "target_tool": "mcp.github.create_issue",
  "capability": "ticket.create",
  "control": "user_confirm",
  "decision": "allow_once",
  "reason": "user confirmed authorization flow"
}
```

#### I) tdc_decision.detail（可选）

```json
{
  "constraint": "factual_consistency",
  "decision": "pass",
  "reason": "all major claims linked to citations",
  "action": "none"
}
```

---

## 6. 后续页面补全规则（统一约束）

- 每个页面必须采用终端单栏风格。
- 每个页面必须提供：页面目标、主视图、关键字段、快捷键、异常态。
- 每个页面必须支持 trace/source 定位或命令跳转。
- 页面间通过“下一步动作”串联（如：P05 -> P08 -> P09 -> P10 -> P11）。

---

## 7. 关联文件

- P05 原型页面：`prototype/p05_run_trace_waterfall.html`
- 相关规划文档：`phase4_高保真原型方案.md`
