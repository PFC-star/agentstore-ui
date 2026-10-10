## 7. 构建与交付（`/sync` · `/build` · `/submit` · `/review`）

> 本章读者：**开发者 + 平台架构**。前六章讲清了 Agent Package 的"源"是什么（`metadata.yaml` + `trismind/config.yaml` + `trismind/policy.yaml` + `prompts/knowledge/skills/tools/tools/mcp/nodes/workflows/test/`），本章讲清"源"如何被编译成**只读装配**、如何被打包成**审核提交物（submission bundle）**、如何上传到平台、如何按反馈迭代。这条链路是 DevKit 在 Agent Store 生产链路里"本地前段"的**唯一出口**。
>
> 文档状态：**当前方案（PRD）· 以现状为准**。`/sync`（`handlers.py:7126`）与 `/build`（`handlers.py:6995`）是完整实现；`/submit`（`handlers.py:7702`）与 `/review`（`handlers.py:7820`）当前为**框架 + mock 上传**，真实上传由平台侧后续实现（PRD2 R7，`overall-pdr:421`）。

---

### 7.1 构建交付一句话

**DevKit 的构建交付 = 源 → 生成 → 打包 → 上传，四步链条。**

| 步 | 命令 | 输入 | 产出 | 事实源 |
|---|---|---|---|---|
| 1 源 | 开发者编辑 | `metadata.yaml` / `trismind/config.yaml` / `trismind/policy.yaml` / `prompts/` / `knowledge/` / `skills/` / `tools/` / `tools/mcp/` / `nodes/` / `workflows/` / `test/` | 项目源目录 | 第 1-6 章 |
| 2 生成 | `/sync [target]` | 上述源目录 | `trismind/generated/**` 只读装配（`agent.yaml`、`effective_policy.yaml`、`knowledge/index.yaml`、`mcp/*.yaml`、`tools/*/tool.yaml`、`nodes/*.yaml`、`workflows/*.yaml`） | `handlers.py:7126` `cmd_sync` |
| 3 打包 | `/build` | 项目源 + 生成物 | `.trismind/builds/<project>.zip` + `manifest.yaml`（**submission bundle**）| `handlers.py:6995` `cmd_build` |
| 4 上传 | `/submit --bump patch\|minor\|major` | submission bundle + 版本/说明 | `sub_NNN` 审核单 + `review_status=pending_review` | `handlers.py:7702` `cmd_submit` |

**边界一句话**：DevKit 本地 build 的边界**止于 submission bundle**，正式 Agent Package 的 `build/sign/scan/publish` 由平台 pipeline 完成（PRD2 R7）。生成物只读、手改会被下次 `/sync` 或 `/build` 覆盖——这条边界是全部构建语义的基石。

---

### 7.2 `/sync` 编译：从源到生成物

`/sync` 是**源 → 生成物**的唯一合法转换。命令签名：

```
/sync [all | agent | tool <name> | mcp <name> | policy | knowledge]
```

事实源 `handlers.py:7126-7161`：`cmd_sync` 首先解析 `target`，若 target=`all` 则先对全部 `nodes/*` 和 `workflows/*` 做**源验证**（`_validate_node` / `_validate_workflow`，`handlers.py:7137-7151`），任一 Node/Workflow 源不通过即触发 `sync.blocked` 并终止——**校验先于生成，保证不会写脏 generated**。随后调用 `_sync_generated(target)` 生成主装配物；若 target=`all`，再对每个 Node 调 `_sync_node_assembly`（`handlers.py:11424`）、每个 Workflow 调 `_sync_workflow_assembly`（`handlers.py:11576`），最后 `_prune_generated_objects`（`handlers.py:7163`）清理已被删除对象残留的 stale generated。

#### 7.2.1 sync target × 输入源 × 生成物

按 `_sync_generated`（`handlers.py:7180-7410`）各分支：

| target | 输入源（读） | 生成物（写到 `trismind/generated/`） | 代码位置 |
|---|---|---|---|
| `agent` | `metadata.yaml`、`prompts/system.md`、`skills/*/SKILL.md`、`tools/*/tool.py`、`tools/mcp/*.yaml`、`knowledge/**`、`test/*.test.yaml`、`nodes/*`、`workflows/*` | `agent.yaml`（主装配汇总：name/system_prompt/knowledge.sources/skills[]/tools[{generated,source}]/mcp[{generated,source}]/tests[]/subagents[]/workflows[]/policy 指针） | `handlers.py:7194-7223` |
| `tool <name>` 或 `tool` | `tools/<name>/tool.py`（`@tool` 装饰器 + 函数签名 + `params={...}` 修饰器 + docstring）| `tools/<name>/tool.yaml`（id/kind/entry/name/description/version/capabilities/schema.input/schema.output/timeout/audit_level/retryable） | `handlers.py:7367-7409` |
| `mcp <name>` 或 `mcp` | `tools/mcp/<server>.yaml`（type/url/tools{enabled/capabilities/control/methods}/auth/permissions） | `mcp/<server>.yaml`（server/type/status/scope/source/auth.connection_ref/enabled_tools[]/permissions/url，**只暴露 `enabled: true` 的 tool**） | `handlers.py:7225-7309` |
| `policy` | `trismind/policy.yaml`（network.default/allow_hosts 按 host→method 映射/deny_hosts） | `effective_policy.yaml`（capability_permissions 段当前为硬编码模板 ⚠️ + network 段真实合成 + mcp_sources 索引 + workspace_mode） | `handlers.py:7311-7356` |
| `knowledge` | `knowledge/**`（全部文件） | `knowledge/index.yaml`（version + sources[] 全量文件清单） | `handlers.py:7358-7365` |
| `all` | 上述全部 + `nodes/*/node.yaml` + `workflows/*.yaml` | 上述全部 + `nodes/<id>.yaml`（definition 原文 + resolved 解析后的 prompt/requirements/dod/model 三档/skills/tools/knowledge 引用）+ `workflows/<id>.yaml`（`source` 头 + 原文透传） | `handlers.py:7135-7160`；node/workflow 装配见 `handlers.py:11424` 与 `11576` |

**关键实现细节**：

- **Node 三档模型解析**：`_resolve_node_model`（`handlers.py:11410`）读 `nodes/<id>/node.yaml` 里的 `model.capability`（fast/normal/advanced），到 `trismind/config.yaml` 的 `model_tiers` 里解析成具体 `{provider, id, max_output_tokens}` 写入 `resolved.model`。
- **Node 资源引用**：`nodes/<id>/node.yaml` 里 `skills[]/tools[]/knowledge[]` 每项要么 `ref: <shared-path>`（复用项目级资源）要么 `source: <node-local-path>`（Node 私有），二选一。`_validate_node`（`handlers.py:11255-11408`）强制 `source` 不越出 Node 目录，`ref` 必须解析到项目级 `skills/<name>/SKILL.md` / `tools/<name>/tool.py` / `knowledge/<name>`。
- **Workflow 线性合约**：`_validate_workflow`（`handlers.py:11481-11574`）强制 `steps[]` 只含 `name` + `node_ref`（外加可选描述性字段 description/expected_duration/outputs/inputs/icon/human_in_loop 等），显式禁止 `workflow_ref/branches/parallel/join/loop/when/depends_on`（`handlers.py:11554`），且 `input_description/outputs` 是已移除字段（`handlers.py:11550`），出现即阻断。
- **Workflow 前置校验**：`_sync_workflow_assembly`（`handlers.py:11583-11596`）在生成前检查所有 `node_ref` 引用的 Node 装配是否 up-to-date，若任一 stale 即 `workflow.sync blocked`，强制"先 Node sync 再 Workflow sync"。
- **stale 清理**：`_prune_generated_objects`（`handlers.py:7163-7178`）扫描 `trismind/generated/nodes/` 与 `trismind/generated/workflows/`，删除源里已不存在的对象残留。

#### 7.2.2 生成物只读约束

每个生成物文件**顶部必须带**如下头（`_generated_header`）：

```yaml
# GENERATED BY DevKit. DO NOT EDIT BY HAND.
# Source: developer-editable project files under metadata.yaml, trismind/config.yaml,
# trismind/policy.yaml, prompts/, agents/, workflows/, knowledge/, skills/, tools/, tools/mcp/.
# Update: run /sync or /build.
# Target: <target>
# Generated at: <timestamp>
```

手改这些文件会被下次 `/sync`/`/build` 覆盖。运行时（`/run`）、打包（`/build`）、审核（`/submit`）只信任 `trismind/generated/**`，不再读源。

#### 7.2.3 源 → 生成流水线（图）

```mermaid
flowchart LR
    subgraph SRC["开发者可编辑源（写）"]
        direction TB
        S1["metadata.yaml"]
        S2["trismind/config.yaml"]
        S3["trismind/policy.yaml"]
        S4["prompts/system.md"]
        S5["knowledge/**"]
        S6["skills/*/SKILL.md"]
        S7["tools/*/tool.py"]
        S8["tools/mcp/*.yaml"]
        S9["nodes/*/node.yaml"]
        S10["workflows/*.yaml"]
        S11["test/*.test.yaml"]
    end

    SYNC{{"/sync [target]<br/>handlers.py:7126"}}

    subgraph GEN["trismind/generated/ 只读装配（读）"]
        direction TB
        G1["agent.yaml<br/>（主装配汇总）"]
        G2["effective_policy.yaml<br/>（capability 模板 + network 合成）"]
        G3["knowledge/index.yaml"]
        G4["mcp/&lt;server&gt;.yaml<br/>（仅 enabled tool）"]
        G5["tools/&lt;name&gt;/tool.yaml<br/>（code-as-schema）"]
        G6["nodes/&lt;id&gt;.yaml<br/>（definition + resolved）"]
        G7["workflows/&lt;id&gt;.yaml<br/>（source + 原文）"]
    end

    S1 & S4 & S5 & S6 & S7 & S8 & S9 & S10 & S11 --> SYNC
    S3 --> SYNC
    SYNC -->|target=agent| G1
    SYNC -->|target=policy| G2
    SYNC -->|target=knowledge| G3
    SYNC -->|target=mcp| G4
    SYNC -->|target=tool| G5
    SYNC -->|target=all + nodes/*| G6
    SYNC -->|target=all + workflows/*| G7

    BUILD{{"/build 五阶段<br/>handlers.py:6995"}}
    G1 & G2 & G3 & G4 & G5 & G6 & G7 --> BUILD
    SRC -.-> BUILD
    BUILD --> BUNDLE[[".trismind/builds/&lt;project&gt;.zip<br/>+ manifest.yaml<br/>submission bundle"]]

    classDef src fill:#e3f2fd,stroke:#1565c0;
    classDef gen fill:#fff3e0,stroke:#e65100;
    classDef bundle fill:#e8f5e9,stroke:#2e7d32;
    class S1,S2,S3,S4,S5,S6,S7,S8,S9,S10,S11 src;
    class G1,G2,G3,G4,G5,G6,G7 gen;
    class BUNDLE bundle;
```

---

### 7.3 装配产物清单（以 `travel-ppt-agent` 为例）

`trismind/generated/**` 目录一览（以 travel-ppt-agent 实证，源 `demo_projects/travel-ppt-agent/trismind/generated/`）：

| 生成物 | 作用 | 关键字段 |
|---|---|---|
| `agent.yaml` | 主装配清单，运行/打包/审核唯一入口 | version/managed_by=devkit/source.{metadata,config,policy,prompts,knowledge,skills,tools,mcp,tests}/name/system_prompt/knowledge.sources[]/skills[]/tools[{generated,source}]/mcp[{generated,source}]/tests[]/subagents[]/workflows[]/policy 指向 effective_policy.yaml |
| `effective_policy.yaml` | 权限合成结果，运行时执行的唯一策略 | version/source=trismind/policy.yaml/capability_permissions（当前硬编码 workspace.read=auto_permissions / workspace.write=user_confirm / web.read=auto_permissions / ticket.create=user_confirm ⚠️）/network.{default,deny_hosts,allow_hosts=host→method map,method_defaults}/mcp_sources/workspace_mode |
| `knowledge/index.yaml` | 知识源全量清单，检索器入口 | version/sources[] 相对路径列表 |
| `mcp/<server>.yaml` | 每 MCP server 的运行契约 | version/server/type/status=configured/scope=project/source/auth.{connection_ref,token_env}/enabled_tools[]（**只列 `enabled: true`**）/permissions/url |
| `tools/<name>/tool.yaml` | 每 custom tool 的 code-as-schema 契约 | id/kind=custom/entry=tools/&lt;name&gt;/tool.py/name/description/version/capabilities[]/schema.input/schema.output/timeout=30s/audit_level=standard/retryable |
| `nodes/<id>.yaml` | 每 Node（Subagent）装配 | source/definition（原文块）/resolved.{prompt,requirements,dod,model=解析后三档,skills,tools,knowledge} |
| `workflows/<id>.yaml` | 每 Workflow 装配 | source 头 + workflow 原文透传（id/name/description/budget/steps[{name,node_ref,...}]/specialized.enabled） |

**travel-ppt-agent 实证**（`demo_projects/travel-ppt-agent/trismind/generated/agent.yaml`）：

```yaml
version: 1
managed_by: devkit
source:
  metadata: metadata.yaml
  config: trismind/config.yaml
  policy: trismind/policy.yaml
  prompts: prompts/system.md
  knowledge: knowledge/
  skills: skills/
  tools: tools/
  mcp: tools/mcp/*.yaml
  tests: test/
name: travel-ppt-agent
system_prompt: prompts/system.md
knowledge:
  sources:
    - knowledge/brand_usage_rules.md
    - knowledge/budget_reference.csv
    - knowledge/destinations/kyoto.md
    - knowledge/destinations/tokyo.md
    - knowledge/travel_proposal_method.md
skills: [ppt_information_design, research_planner, source_aware_writing, visual_consistency_check]
tools: [image_search, market_research_exporter, research_planner, web_search]
mcp: [github, local_docs]
subagents:  # 5 个 Node，全部生成到 trismind/generated/nodes/*.yaml
  - build_and_review_deck
  - create_deck_proposal
  - deliver_deck
  - optimize_target_slides
  - prepare_trip_context
workflows:  # 3 个 Workflow，全部生成到 trismind/generated/workflows/*.yaml
  - deck_production        # 4 步
  - material_prepare       # 1 步
  - single_slide_optimize  # 3 步
policy: trismind/generated/effective_policy.yaml
```

对照 `effective_policy.yaml`：`network.allow_hosts` 里 `github.com: {POST: user_confirm}`、`api.github.com: {POST: deny}` 展示了 host → method → control 三层裁决，与旁边 `pixabay.com: {}`（默认 GET/HEAD allow、写方法 deny）形成对比。这就是"只声明需要收紧的方法"的默认惯例。

---

### 7.4 `/build` 打包：五阶段与产物

`/build`（`handlers.py:6995-7063`）按固定 5 个 stage 串行执行；任一 stage 失败即 `build.failed` 终止：

| # | Stage | 做什么 | 阻断条件 |
|---|---|---|---|
| 1 | **validate source files** | `_build_blockers`（`handlers.py:7065-7097`）扫描：必需源文件（metadata.yaml/trismind/config.yaml/trismind/policy.yaml/prompts/system.md）是否存在；每个 `tools/*/tool.py` 是否含 `@tool` 且至少一个可运行 `def`（`run` 或 `export_report` 等，见 §7 变更记录 224 行放宽）；每个 `test/*.test.yaml` 有无 `name`/`prompt`/`variables`；每个 `tools/mcp/*.yaml` 有无 `tools:` 块 | 任一缺失即报错 + fix 提示 |
| 2 | **sync generated configs** | 调 `_sync_generated("all", quiet=True)`，随后断言 `agent.yaml`、`effective_policy.yaml`、`knowledge/index.yaml` **必须**存在（`handlers.py:7015-7027`） | generated 缺失即报"generated artifact missing after sync" |
| 3 | **test discovery** | `len(_project_test_paths(root))` 只**计数不运行**（当前 `/test` 结果为 mock，测试运行引擎是后续能力） | 无阻断，0 tests 允许 |
| 4 | **package** | `_write_build_package`（`handlers.py:7099-7124`）把 `metadata.yaml/trismind/config.yaml/trismind/policy.yaml/trismind/generated/prompts/knowledge/skills/tools/nodes/workflows/test` 打成 zip；**排除 `.trismind/builds` 自身** | zip 写失败即报错 |
| 5 | **manifest** | 写 `.trismind/builds/manifest.yaml`：`version:1` + `project` + `inputs[]`（源清单）+ `generated[]`（本次实际写盘的生成文件清单）+ `tests_discovered: <n>`（`handlers.py:7034-7049`） | — |

**产物落盘**：

```
.trismind/builds/
├── manifest.yaml            # 构建清单（inputs + generated 逐项列出 + tests_discovered）
└── <project>.zip            # 源 + generated 全打包（不含 .trismind/builds 自身）
```

**签名（sign）状态**：一期 `/build` **不做签名**——签名与 scan 都由平台 pipeline 在 rebuild 时完成（PRD2 R7）。因此本地 build 严格意义上是"submission bundle 制作"，不是"正式 Agent Package build"。

**market-research-agent-demo 实证**（`.trismind/builds/manifest.yaml`）列出 10 个 generated（1 agent.yaml + 4 mcp/*.yaml + 1 effective_policy.yaml + 1 knowledge/index.yaml + 3 tools/*/tool.yaml），`tests_discovered: 11`——与 `test/` 目录下 11 个 `.test.yaml` 计数一致。

---

### 7.5 自检链路：`/doctor` · `/validate` · `/test` · `/build blockers`

在 `/submit` 前，DevKit 提供多层自检，构成从"环境健康"到"源合约"到"打包阻断"的**四道闸**：

| 闸 | 命令 | 覆盖范围 | 事实源 |
|---|---|---|---|
| 1 环境 | `/doctor` | Python 版本、DevKit 版本、项目结构必需文件、resources 计数、Node/Workflow 有效性、generated 是否 stale、测试用例计数 | `handlers.py:1141` `cmd_doctor` → `_render_project_validation("doctor")` |
| 2 源合约 | `/validate [--all\|--knowledge\|<file>]` | 与 `/doctor` 同一检查表；`--knowledge` 单独走 `_render_knowledge_validation`（markdown_sources / retrieval_config / generated_index / local_index sqlite / 每 `retrieval.yaml` 的 top_k 存在性） | `handlers.py:1147` `cmd_validate`；`1158` `_render_knowledge_validation` |
| 3 单文件 | Editor 保存后自动 | `_validate_editor_file`（`handlers.py:1952-2015`）按扩展分派：`trismind/config.yaml` 校验 `run.default_plan_control` 等三键；`trismind/policy.yaml` 必含 network + default/capability_permissions；`tools/mcp/*.yaml` type 必须 local/remote、tools 必存、control 必在 auto_permissions/user_confirm/deny 三值内、remote 必须 url/registry；`skills/*/SKILL.md` frontmatter 必含 name/description；`tools/*/tool.py` 必含 `@tool` + 可调用函数；`prompts/system.md` 必须非空；`test/*.test.yaml` 必含 name/prompt/variables；任何 YAML 不得含 tab | `handlers.py:1952` |
| 4 打包 | `/build` stage 1 | `_build_blockers`（同 §7.4）——**上述闸的收口版**：如果 `/doctor`/`/validate` 漏检了 tool 的 `@tool` 或 test 的 schema，`/build` 一定拦得住 | `handlers.py:7065` |
| 5 提交 | `/submit` 预检 | `_submit_preflight_blockers`（`handlers.py:7786-7808`）检查 `trismind/generated/tools/*/tool.yaml` 中 kind=http 的工具：`allowed_hosts: []` 空数组即阻断（"empty allowed_hosts for enabled HTTP tool"）、kind=http 缺 `rate_limit` 即阻断 | `handlers.py:7786` |

**/test 运行**（`handlers.py:6751-6831`）：读 `test/*.test.yaml`，当前**结果为 UI mock**（永远 `✓ 1.2s`，`passed = total`，`failed = 0`）。子命令：

- `/test list` — 列出 test/ 下全部 case + 文件路径
- `/test --case <id>` — 跑单个 case（同样 mock，1.1s）
- `/test --failed` — 用 `_test_failed_candidates` 预设的失败集（框架为后续真实测试引擎预留）
- `/test new [name]` — 从 `_create_test_case` 模板脚手架 `test/<name>.test.yaml` 并进 Editor

`test/*.test.yaml` schema：`name` + `prompt`（含 `{{variables.X}}` 模板）+ `variables{}` + 可选 `expect`。断言由后续接入的 runner + generated contract 解析，**不是**手写在 test.yaml 里的 hard-coded assertions。

---

### 7.6 `/submit` 提交：预检 + 打包 + 上传

`/submit` 是**提交审核唯一入口**（`handlers.py:7702-7784`）。一期把 check、bundle、upload 三步并入这一个命令；`/update` 已在 v0.4 合并进 `/submit`（`handlers.py:7810-7818` 只留兼容提示，转发到 `cmd_submit`）。

#### 7.6.1 命令签名

```
/submit [--bump patch|minor|major] [--version MAJOR.MINOR.PATCH] [--note <text>]
```

版本解析（`handlers.py:7721-7734`）：

- 无 `--bump` 无 `--version` → 默认等价 `--bump patch`
- `--bump patch` → `X.Y.(Z+1)`
- `--bump minor` → `X.(Y+1).0`
- `--bump major` → `(X+1).0.0`
- `--version 1.2.3` → 显式使用（必须符合 `^\d+\.\d+\.\d+$`，否则 `submit.version invalid`）
- `--note "..."` → 提交说明（默认 `"Update"`）

#### 7.6.2 执行序列

1. **前置检查**（`handlers.py:7703-7708`）：`need_project` + `need_login` + `need_online`——离线态 / 未登录 / 非项目内均阻断。
2. **预检**（`_submit_preflight_blockers`，`handlers.py:7786-7808`）：扫描 `trismind/generated/tools/*/tool.yaml` 里被 `agent.yaml` 引用的 kind=http 工具，`allowed_hosts` 为空 / 缺 `rate_limit` 即报 `submit.preflight failed` 并给出 fix 建议链（打开对应 tool.yaml 编辑 + 重新 `/tool validate` + `/submit --bump patch` 重试）。
3. **预检展示**（`handlers.py:7753-7764`）：预检通过后逐项渲染绿色勾（`doctor pass` / `schema agent/skill/tool valid` / `secrets no plaintext leaked` / `effective_policy composed` / `registry Tool/Skill/MCP refs resolved` / `tdc DoD/role/facts/redlines pass` / `tests 2/2 passed`）。
4. **摘要**（`handlers.py:7765-7768`）：`Version <cur> → <new>` + `Note <note>`。
5. **上传**（`handlers.py:7769-7776`）：当前为 **mock 进度条**"progress ████████████████████ 100%"；真实上传 endpoint 由平台侧后续接入。
6. **落状态**：追加 `state.submissions` 一条 `{id: sub_NNN, version, note, timestamp}`；`state.review_status = "pending_review"`；持久化到 `~/.devkit_v04_state.json`。
7. **完成提示**：`Submitted for review` + `sub_NNN` + `Status pending_review`；banner flash `SUBMITTED · v<new>`。

---

### 7.7 `/review` 审核与迭代

`/review`（`handlers.py:7820-7866`）是审核状态查看与反馈定位入口。命令签名：

```
/review [<submission_id>] [--history] [--watch]
```

**行为分支**：

- 无 submissions → `No submissions yet. Use /submit first.`
- `--history` → 列全部 `sub_NNN` + version + timestamp + note（`handlers.py:7827-7833`）
- 显式 `<sub_id>` → 定位到该 submission；找不到即 `review.not_found`（`handlers.py:7835-7842`）
- 默认（无参数）→ 展示最近一次 submission
- `--watch` → 轮询间隔提示 `interval 30s (mock)`；真实轮询由后续接入平台状态 API

**反馈渲染**（当前为 mock 结构化反馈，`handlers.py:7853-7865`）：

```
review.status   sub_003
            project   market-research-agent-demo v0.1.3
            status    CHANGES_REQUESTED

  blocker  trismind/generated/tools/web_search/tool.yaml
           Missing rate_limit policy for external HTTP calls
  blocker  tools/market_research_exporter/tool.py
           export artifacts need stable reports/data/evidence contract
  minor    agent.yaml
           add examples

Suggested:
  /tool edit web_search
  /tool edit market_research_exporter
  /test --failed
  /diff --since=submit
```

**结构化反馈契约**：每条反馈由 `severity`（blocker / minor / info）+ `file_path` + `reason` + 建议 fix 命令组成。运行时**只让开发者看到 blocker 严重度以上的必须处理项**，minor 可选。**迭代闭环**：`/edit <path>` 改源 → `/sync` → `/build` → `/submit --bump patch` → 下一版本 `sub_NNN+1`。

---

### 7.8 平台侧 pipeline：DevKit 交付止于 submission bundle

DevKit 与平台 pipeline 的**分工边界**：DevKit 只负责本地"源 → generated → bundle"，正式 `build/sign/scan/publish` 由平台完成（PRD2 R7，`overall-pdr:421`）。

#### 7.8.1 DevKit → 平台 Pipeline 分工图

```mermaid
flowchart TB
    subgraph LOCAL["DevKit 本地（开发者机）"]
        direction TB
        E["/edit 源"] --> SYNC["/sync 编译<br/>trismind/generated/**"]
        SYNC --> V["/validate · /doctor · /test<br/>四道自检闸"]
        V --> BUILD["/build 五阶段<br/>validate → sync → discover → package → manifest"]
        BUILD --> BUNDLE[[".trismind/builds/&lt;project&gt;.zip<br/>+ manifest.yaml<br/>submission bundle"]]
        BUNDLE --> SUB["/submit<br/>预检 + 上传 + bump 版本"]
    end

    SUB ==>|上传 submission bundle + version + note| PLATFORM

    subgraph PLATFORM["平台 Pipeline（Agent Store 平台侧）"]
        direction TB
        RECV["接收 submission<br/>sub_NNN + pending_review"]
        REBUILD["rebuild<br/>（重放构建，不信任本地产物）"]
        SCAN["scan<br/>（安全 + 合规扫描）"]
        REVIEW["review<br/>（人工/规则审核）"]
        SIGN["sign<br/>（签名以证真伪）"]
        PUBLISH["publish<br/>（发布到 Store）"]
        RECV --> REBUILD --> SCAN --> REVIEW
        REVIEW -->|CHANGES_REQUESTED| FB["结构化反馈<br/>blocker/minor + file + reason"]
        REVIEW -->|APPROVED| SIGN --> PUBLISH
    end

    PUBLISH --> STORE[["Agent Store<br/>正式 Agent Asset<br/>（Web + Desktop 双运行）"]]

    FB -.->|/review 拉取反馈| SUB
    SUB -.->|/edit + /submit --bump 迭代| E

    classDef local fill:#e3f2fd,stroke:#1565c0;
    classDef bundle fill:#e8f5e9,stroke:#2e7d32;
    classDef pipe fill:#fff3e0,stroke:#e65100;
    classDef store fill:#f3e5f5,stroke:#7b1fa2;
    class E,SYNC,V,BUILD,SUB local;
    class BUNDLE bundle;
    class RECV,REBUILD,SCAN,REVIEW,SIGN,PUBLISH,FB pipe;
    class STORE store;
```

**读图要点**：

- **粗实线**（`==>`）：DevKit 的唯一出口 = 提交 submission bundle。之后所有的 rebuild/scan/sign/publish **不在 DevKit 边界内**。
- **虚线反馈回路**：`/review` 拉平台反馈 → 开发者 `/edit` 改源 → 再 `/submit --bump` 循环。
- **rebuild 语义**：平台不信任本地 build 产物，会**用同一份源重新构建一次**——这是为什么 DevKit 本地 build 严格来说是"submission bundle"而非"正式 Agent Package"：正式包必须由平台在受控环境重新构建并签名，才具备上架资格。
- **双运行环境**：Store 发布的 Agent Asset 在 Web（云端）和 Desktop（本地）两种环境统一运行；DevKit 本身是 Desktop 上的**开发工具**，不参与运行时。

---

### 7.9 实现状态清单

按 CLAUDE.md 长任务交付规范，逐命令列出当前状态、事实源、下一步：

| 命令 | 状态 | 事实源 | 未完成项 / 下一步 |
|---|---|---|---|
| `/sync` | 完整 | `handlers.py:7126` `cmd_sync` + `7180` `_sync_generated` + `11424` `_sync_node_assembly` + `11576` `_sync_workflow_assembly` | ⚠️ `effective_policy.yaml` 的 `capability_permissions` 段当前硬编码（`handlers.py:7336-7337`），未真正从 `trismind/policy.yaml` 编译；一期简化，最终需从 policy 源真实合成 |
| `/build` | 完整 | `handlers.py:6995` `cmd_build` + `7065` `_build_blockers` + `7099` `_write_build_package` | ⚠️ 纯 `/build` 只 sync agent/tool/mcp/policy/knowledge 五个分支，**不刷新 `nodes/workflows` generated**（那要 `/sync all` 才做，`handlers.py:7155-7160`）。多 Node 项目交付前必须先跑 `/sync all` |
| `/doctor` `/validate` | 完整 | `handlers.py:1141` `cmd_doctor` + `1147` `cmd_validate` + `1200` `_render_project_validation` + `1952` `_validate_editor_file` | — |
| `/test` | UI mock（结果写死 ✓ passed，1.2s；`/test --failed` 是预设集） | `handlers.py:6751-6831` | 真实测试运行引擎（读 test.yaml → 执行 prompt → 对比 expect → 落 `.trismind/test-runs/<run_id>/`）后续接入。当前 build discovery 只计数不运行 |
| `/submit` | 框架 + mock 上传（预检真实、版本 bump 真实、上传是 mock 进度条） | `handlers.py:7702-7784` + `7786` `_submit_preflight_blockers` | 平台上传 endpoint 待接入；secrets/schema/tdc 各项预检当前展示为 hard-coded 全绿，需接真实结果 |
| `/review` | 框架 + mock 反馈（history / --watch / 单条查看均已实现；反馈内容当前 hard-coded） | `handlers.py:7820-7866` | 接入平台审核状态 API + 结构化反馈拉取 + `--watch` 真实轮询 |

**总结**：DevKit 的构建交付链路**编译半（`/sync` + `/build`）完整**、**交付半（`/submit` + `/review`）为框架**。这是刻意选择：先把"开发者能不能造出可提交的合法 bundle"打磨到真实可用，再对接平台侧真实审核 API。这与 PRD2 R7 "首期 Agent 由内部团队开发，平台一开始就提供完整开发套件框架"的定位一致——**开发者能在离线环境完成完整的编译-打包-预检闭环**，是这套工具链最先要保住的能力。
