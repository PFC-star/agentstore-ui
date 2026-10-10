## 2. 核心对象与数据模型

> 本章读者：**要照着开发和评审的人**。目的是让读者能一图看清 DevKit 的核心对象及其关系——磁盘上有哪些实体、源与生成物如何分区、运行时如何组织成 Session/Workspace/Run/Turn/OP、治理约束落在哪里、内存里又是什么样的数据结构。读完本章你既能画出 Agent Package 脑图，也能开箱看懂 `demo_projects/` 下的两个 demo。
>
> 文档状态：**当前方案（PRD）· 以代码为准**。所有对象命名、字段清单、目录布局均以 MAIN 运行树 `原型/devkit/` 与两个 demo（`market-research-agent-demo`、`travel-ppt-agent`）为准；与旧总纲（§5.1/§5.2/§8.1）冲突处见 §2.8。事实源锚点在每张表/每张图后标注（file:line 或 file 段落）。

---

### 2.1 对象地图（脑图）

DevKit 的对象体系按三层组织：

1. **磁盘层（Agent Package）**：一个 Agent 项目在磁盘上的完整工程单元，以「**源 vs 生成物**」二分。
2. **运行期层（Session / Workspace / Run / Turn / OP）**：一次或多次运行的承载与轨迹。
3. **治理层（policy → effective_policy / TDC）**：贯穿磁盘与运行期的权限与红线约束。

内存中还有两套并行的数据结构：`state.py` 的 **AppState**（全局持久状态）与 `models.py` 的 **OP/Node/Message/ExecutionPlan**（瀑布流渲染模型）。二者刻意分离——前者持久化到 `~/.devkit_v04_state.json`，后者只存在于渲染流。

**★ 图 2-1：核心对象地图**

```mermaid
flowchart TB
    subgraph DISK["磁盘层：Agent Package"]
        direction TB
        META["metadata.yaml<br/>（最小产品身份）"]
        subgraph SRC["源（开发者可编辑）"]
            direction TB
            CFG["trismind/config.yaml"]
            POL["trismind/policy.yaml"]
            PR["prompts/system.md"]
            KN["knowledge/*.md<br/>+ *.retrieval.yaml"]
            SK["skills/&lt;name&gt;/SKILL.md"]
            TL["tools/&lt;name&gt;/tool.py"]
            MCP["tools/mcp/&lt;name&gt;/config.yaml"]
            ND["nodes/&lt;id&gt;/node.yaml"]
            WF["workflows/&lt;id&gt;.yaml"]
            TS["test/*.test.yaml"]
        end
        subgraph GEN["trismind/generated/**（只读装配）"]
            direction TB
            GAY["agent.yaml"]
            GEP["effective_policy.yaml"]
            GKI["knowledge/index.yaml"]
            GTL["tools/&lt;name&gt;/tool.yaml"]
            GMC["mcp/&lt;name&gt;.yaml"]
            GND["nodes/&lt;id&gt;.yaml"]
            GWF["workflows/&lt;id&gt;.yaml"]
        end
        subgraph LOCAL[".trismind/**（本地状态）"]
            direction TB
            TDC["tdc.yaml"]
            RUN["runs/&lt;run_id&gt;/<br/>(trace.jsonl + plan)"]
            SESS["sessions/&lt;sess&gt;/plan.yaml"]
            BLD["builds/manifest.yaml<br/>+ &lt;project&gt;.zip"]
            IDX["index/knowledge.sqlite"]
        end
        META --> GAY
        SRC == "/sync · /build" ==> GEN
    end

    subgraph RUNTIME["运行期层"]
        direction LR
        SESSION["Session<br/>sess_NNN"]
        WS["Workspace<br/>ws_NNN"]
        RUN2["Run<br/>kind: main|node|workflow"]
        TURN["Turn"]
        OP["OP 瀑布流<br/>step→node→op"]
        SESSION -- "1:1" --> WS
        SESSION --> RUN2 --> TURN --> OP
    end

    subgraph GOV["治理层"]
        direction TB
        CAP["capability<br/>（来自 tool/mcp/node）"]
        POLICY["policy.yaml"]
        EFF["effective_policy.yaml"]
        ENF["运行时 enforcement<br/>approval 拦截"]
        TDCC["TDC 四维<br/>DoD · Role · Facts · Redlines"]
        CAP --> POLICY --> EFF --> ENF
        TDCC -. "交付前仿真" .-> OP
    end

    DISK --> RUNTIME
    POL -.-> POLICY
    GEP -.-> EFF
    TDC -.-> TDCC

    classDef src fill:#e3f2fd,stroke:#1565c0,color:#0d47a1;
    classDef gen fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20;
    classDef local fill:#fff3e0,stroke:#e65100,color:#bf360c;
    classDef runtime fill:#f3e5f5,stroke:#7b1fa2,color:#4a148c;
    classDef gov fill:#fce4ec,stroke:#ad1457,color:#880e4f;
    class META,CFG,POL,PR,KN,SK,TL,MCP,ND,WF,TS src;
    class GAY,GEP,GKI,GTL,GMC,GND,GWF gen;
    class TDC,RUN,SESS,BLD,IDX local;
    class SESSION,WS,RUN2,TURN,OP runtime;
    class CAP,POLICY,EFF,ENF,TDCC gov;
```

> **读图要点**：`/sync` 是从「源」到「生成物」的唯一合法转换（粗实线），运行时/提交只信任右侧生成物；治理层从磁盘 `policy.yaml` 出发，合成 `effective_policy.yaml` 后由运行 enforcement 消费；TDC 只在**交付前**做仿真拦截，不改运行流本身。

---

### 2.2 磁盘对象：Agent Package

Agent Package 是一个 Agent 项目在磁盘上的完整工程单元，也是 `/submit` 打包的对象。它遵循一条硬边界：**「无点前缀 `trismind/` = 开发者源」vs「有点前缀 `.trismind/` = 本地状态/运行产物」**（`.trismind/` 里也放 `tdc.yaml` 这类治理源，是历史例外，见 §2.8）。生成物专门归到 `trismind/generated/**`，一律只读、`/sync` 或 `/build` 重写。

**★ 表 2-1：完整目录布局（以 `market-research-agent-demo`、`travel-ppt-agent` 为准）**

| 路径 | 类型 | 说明 |
|---|---|---|
| `metadata.yaml` | 源 · 根 | 最小产品身份 + `assembly` 指针（唯一开发者主编辑入口）|
| `trismind/config.yaml` | 源 | 项目级运行配置（variables/model_tiers/auto.budget/env 引用）|
| `trismind/config.toml` | 源 · 可选 | 少数场景保留（demo 里罕见；总纲曾把它当主入口，见 §2.8）|
| `trismind/policy.yaml` | 源 | 能力权限四态 + network host→method 治理 |
| `prompts/system.md` | 源 | 主 Agent 的 L5 system prompt（唯一根级 system）|
| `knowledge/*.md` `*.csv` | 源 | 受控知识文件 |
| `knowledge/*.retrieval.yaml` | 源 | 检索配置（top_k/score_threshold/hybrid/rerank）|
| `skills/<name>/SKILL.md` | 源 | Agent Skills 规范（frontmatter `name+description` + Markdown SOP）|
| `skills/<name>/{agents,references,scripts,templates,assets}/` | 源 · 可选 | Skill 兄弟目录 |
| `tools/<name>/tool.py` | 源 | Custom Tool 代码（`@tool` 装饰器 + 类型注解 + docstring）|
| `tools/mcp/<name>/config.yaml` 或 `tools/mcp/<name>.yaml` | 源 | MCP server 声明（transport/auth/tools 门控）|
| `nodes/<id>/node.yaml` | 源 | Subagent 定义（内联 model/execution/interaction/permissions/skills/tools/knowledge）|
| `nodes/<id>/prompts/{system,requirements,dod}.md` | 源 | Node 三份 prompt |
| `nodes/<id>/{skills,tools,knowledge}/` | 源 · 可选 | Node 私有资源 |
| `workflows/<id>.yaml` | 源 | Workflow 固定串联（`steps[{name,node_ref}]` + `budget`）|
| `test/*.test.yaml` | 源 | 测试用例（`name/prompt/variables`；⚠️ 直接放 `test/` 下不是 `test/cases/`）|
| `workspace/{input,output,shared}/` | 源 · 运行产物 | 运行时产物目录（三分区）|
| `trismind/generated/agent.yaml` | **生成** | 主装配清单（`GENERATED BY DevKit. DO NOT EDIT BY HAND`）|
| `trismind/generated/effective_policy.yaml` | **生成** | 合成的只读策略（`/sync` 从 `policy.yaml` 合成）|
| `trismind/generated/knowledge/index.yaml` | **生成** | 知识源索引汇总 |
| `trismind/generated/tools/<name>/tool.yaml` | **生成** | code-as-schema 生成的工具契约 |
| `trismind/generated/mcp/<name>.yaml` | **生成** | 逐 MCP server 生成的暴露契约（只暴露 `enabled: true` 的 tool）|
| `trismind/generated/nodes/<id>.yaml` | **生成** | Node 装配（`definition` 原文 + `resolved` 解析后模型/引用）|
| `trismind/generated/workflows/<id>.yaml` | **生成** | Workflow 装配（版本+`specialized.enabled=true`）|
| `.trismind/tdc.yaml` | 治理源 | TDC 四维约束（`constraints.{dod,role,facts,redlines}`）|
| `.trismind/runs/<run_id>/trace.jsonl` | 本地状态 | 运行轨迹 + `effective_run_config` 快照 |
| `.trismind/sessions/<sess>/plan.yaml` | 本地状态 | 冻结的 auto Plan |
| `.trismind/builds/manifest.yaml` + `<project>.zip` | 本地状态 | `/build` 产物（`inputs` 源清单 + `generated` 清单 + `tests_discovered` 计数）|
| `.trismind/index/knowledge.sqlite` | 本地状态 | 知识向量索引 |
| `.trismind/preview/system.rendered.md` | 本地状态 | prompt 渲染预览 |

*（事实源：`demo_projects/market-research-agent-demo/**`、`demo_projects/travel-ppt-agent/**`、`原型/devkit/commands/handlers.py:7126` `cmd_sync`、`handlers.py:6995` `cmd_build`。字段权威说明见 `demo_projects/market-research-agent-demo/docs/config-field-reference.md`。）*

**★ 表 2-2：源 vs 生成物二分（一图记忆）**

| 维度 | 源（开发者可编辑） | 生成物（只读装配） |
|---|---|---|
| 位置 | 根 + `trismind/config.yaml`/`policy.yaml` + `prompts/`+`knowledge/`+`skills/`+`tools/`+`tools/mcp/`+`nodes/`+`workflows/`+`test/` | `trismind/generated/**` |
| 谁写 | 开发者手写（或从模板生成种子文件）| `/sync` 或 `/build` 装配 |
| 是否可手改 | ✅ 可 | ⚠️ **不可**，手改会被下次编译覆盖 |
| 是否入 Git | 通常 ✅ | 通常 ✅（一致性要求，避免运行时二次编译）|
| 是否入 submission bundle | ✅ | ✅（`.trismind/builds/<project>.zip` 全打）|
| 顶部标注 | 无 | `# GENERATED BY DevKit. DO NOT EDIT BY HAND.` |
| 关键锚点 | `metadata.yaml` 的 `assembly:` 字段指向生成的 `agent.yaml` | `trismind/generated/agent.yaml` 顶部标 `managed_by: devkit` |

> **关键文件锚点**：读一个 Agent Package 从三个文件开始就够——`metadata.yaml`（我是什么产品）→ `trismind/generated/agent.yaml`（我挂了哪些能力）→ `trismind/generated/effective_policy.yaml`（我被授权做什么）。

---

### 2.3 源 → 生成流水线

这是 DevKit 全部构建语义的基石。开发者只维护「源」，运行/提交只信任「生成物」——中间的桥是 `/sync`（增量装配）与 `/build`（校验+装配+发现测试+打包）。

**★ 图 2-2：源→生成流水线（数据流 DFD）**

```mermaid
flowchart LR
    subgraph SRC["源（开发者编辑）"]
        direction TB
        S1["metadata.yaml"]
        S2["trismind/config.yaml<br/>trismind/policy.yaml"]
        S3["prompts/system.md"]
        S4["knowledge/*.md + retrieval.yaml"]
        S5["skills/&lt;n&gt;/SKILL.md"]
        S6["tools/&lt;n&gt;/tool.py<br/>@tool + 类型注解 + docstring"]
        S7["tools/mcp/&lt;n&gt;/config.yaml"]
        S8["nodes/&lt;id&gt;/node.yaml + prompts/"]
        S9["workflows/&lt;id&gt;.yaml"]
        S10["test/*.test.yaml"]
    end

    SYNC{"/sync target=<br/>all | agent | tool<br/>| mcp | policy<br/>| knowledge"}

    subgraph GEN["trismind/generated/**（只读）"]
        direction TB
        G1["agent.yaml<br/>主装配"]
        G2["effective_policy.yaml<br/>合成策略"]
        G3["knowledge/index.yaml"]
        G4["tools/&lt;n&gt;/tool.yaml<br/>code-as-schema"]
        G5["mcp/&lt;n&gt;.yaml"]
        G6["nodes/&lt;id&gt;.yaml<br/>definition + resolved"]
        G7["workflows/&lt;id&gt;.yaml"]
    end

    BUILD{"/build<br/>①validate ②sync all<br/>③test discovery ④package"}

    subgraph OUT[".trismind/builds/"]
        direction TB
        O1["manifest.yaml<br/>inputs + generated + tests_discovered"]
        O2["&lt;project&gt;.zip<br/>submission bundle"]
    end

    S1 --> SYNC
    S2 --> SYNC
    S3 --> SYNC
    S4 --> SYNC
    S5 --> SYNC
    S6 --> SYNC
    S7 --> SYNC
    S8 --> SYNC
    S9 --> SYNC

    SYNC --> G1
    SYNC --> G2
    SYNC --> G3
    SYNC --> G4
    SYNC --> G5
    SYNC --> G6
    SYNC --> G7

    GEN --> BUILD
    S10 --> BUILD
    BUILD --> O1
    BUILD --> O2

    classDef src fill:#e3f2fd,stroke:#1565c0,color:#0d47a1;
    classDef gen fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20;
    classDef out fill:#fff3e0,stroke:#e65100,color:#bf360c;
    class S1,S2,S3,S4,S5,S6,S7,S8,S9,S10 src;
    class G1,G2,G3,G4,G5,G6,G7 gen;
    class O1,O2 out;
```

**编译产物清单**（对应 `market-research-agent-demo/trismind/generated/`）：

| 生成物 | 来源 | 由谁生成 | 关键内容 |
|---|---|---|---|
| `agent.yaml` | 汇总所有源 | `_sync_generated('agent')` | `name/system_prompt/knowledge.sources[]/skills[]/tools[{generated,source}]/mcp[{generated,source}]/subagents[]/workflows[]/tests[]/policy: → effective_policy.yaml` |
| `effective_policy.yaml` | `trismind/policy.yaml` | `_sync_generated('policy')` | `capability_permissions`（⚠️ 当前 capability 段硬编码，见 §2.8）+ `network.{allow_hosts,deny_hosts,methods.default}` + `mcp_sources` + `workspace_mode` |
| `knowledge/index.yaml` | `knowledge/*.md` + `*.retrieval.yaml` | `_sync_generated('knowledge')` | `sources[]` 汇总条目 |
| `tools/<n>/tool.yaml` | `tools/<n>/tool.py` | `_sync_generated('tool')` | 从 `@tool` 装饰器 + `TypedDict/Literal/Annotated` + docstring 解析出 `name/description/capabilities/schema.input/output/timeout/audit_level/retryable/errors[]` |
| `mcp/<n>.yaml` | `tools/mcp/<n>/config.yaml` | `_sync_generated('mcp')` | 只暴露 `enabled: true` 的 tools |
| `nodes/<id>.yaml` | `nodes/<id>/node.yaml` + Node 私有 source | `_sync_node_assembly` | `definition` 原文 + `resolved.model{capability→provider+id+max_output_tokens}` + 解析后的 `prompts/skills/tools/knowledge/policy` |
| `workflows/<id>.yaml` | `workflows/<id>.yaml` | `_sync_workflow_assembly` | 追加 `version` + `specialized.enabled=true` |

*（事实源：`handlers.py:7126` `cmd_sync`、`handlers.py:7180` `_sync_generated`、`handlers.py:11424` `_sync_node_assembly`、`handlers.py:11576` `_sync_workflow_assembly`、`handlers.py:6995` `cmd_build`。）*

> **`/build` 的五阶段**（`cmd_build:6995`）：①validate source（`_build_blockers` 检查 metadata/config/policy/prompts 必需文件、`tool.py` 有无 `@tool`、test schema 是否合规、mcp config 是否含 `tools` 块）→ ②`_sync_generated('all', quiet=True)` → ③断言 `agent.yaml`/`effective_policy.yaml`/`knowledge/index.yaml` 存在 → ④test discovery（只 `len()` 计数、不真跑）→ ⑤`_write_build_package` 打 zip + 写 `manifest.yaml`。

---

### 2.4 运行期对象

一次运行的对象链条是：**Session → Workspace（1:1 配对） → Run（三种入口） → Turn（多轮） → OP 瀑布流（三级树）**。

**★ 表 2-3：运行期五个对象**

| 对象 | 关键字段 | 生成方式 | 事实源 |
|---|---|---|---|
| **Session** | `sess_NNN`；`project/workspace/context_pct/cost/status/last_prompt` | `AppState.new_session()` 与 `ws_NNN` 一一配对创建 | `state.py:166-189` |
| **Workspace** | `ws_NNN`；`project/mode/state/path/last_used/archived`；三种挂载 `mode ∈ {versioned, direct, readonly}` | 与 Session 配对；默认 `mode=versioned/state=local/path=workspace/ws_NNN` | `state.py:180-188`、`state.py:27` |
| **Run** | `run_kind ∈ {main, node, workflow}`；`run_origin/current_invocation`；关联 `effective_run_config` | 三种入口：主 Agent `/run`、Node 隔离试跑（`/node ... run "<prompt>"`）、Workflow 专项运行 | `state.py:85-87`、`app.py:908-915` |
| **Turn** | `run_turn` 计数；对应 `turn.started`/`turn.completed` OP | 每一轮用户 prompt 计 1 Turn；同一 Session 内多 Turn 共享上下文 | `models.py:15-23` OP_TYPES |
| **OP** | `op_type/symbol/label/summary/timestamp/sections[]/kind ∈ {step,node,op}/parent_id/tier ∈ {user,developer}/run_state ∈ {queued,thinking,streaming,waiting,done,error,warn}` | 由运行器持续追加，`op_builders.py` 构造 | `models.py:59-124` |

**★ 图 2-3：运行期对象关系图**

```mermaid
flowchart LR
    Dev(["开发者"])
    Agent(["Agent<br/>(主)"])

    subgraph SESSION["Session sess_NNN"]
        direction TB
        WS["Workspace ws_NNN<br/>mode: versioned/direct/readonly<br/>workspace/{input,output,shared}"]
        subgraph RUNS["多次 Run（三种入口）"]
            direction LR
            R1["Run kind=main<br/>主 Agent（可组合 Node）"]
            R2["Run kind=node<br/>Subagent 隔离试跑"]
            R3["Run kind=workflow<br/>固定 Node 链专项"]
        end
        subgraph TURN["每 Run 内多 Turn"]
            direction TB
            T1["Turn 1<br/>turn.started → ... → turn.completed"]
            T2["Turn 2"]
        end
        WS -.-> RUNS
        RUNS -.-> TURN
    end

    subgraph OPTREE["OP 瀑布流（step→node→op 三级树）"]
        direction TB
        STEP["step<br/>专项 workflow step<br/>或 auto Plan step"]
        NODE["node<br/>agent.invocation<br/>agent.final_response"]
        OP["op<br/>tool_call/skill_call/<br/>knowledge_retrieval/<br/>approval.required/tdc_decision"]
        STEP --> NODE --> OP
    end

    subgraph ERC["effective_run_config<br/>（.trismind/runs/&lt;run_id&gt;/）"]
        E1["plan_control · capability_tier"]
        E2["effective_policy 快照"]
        E3["workspace + tool/skill allowlist"]
        E4["budget · trace 级别 · TDC 策略"]
    end

    Dev --> Agent --> SESSION
    TURN --> OPTREE
    RUNS -.-> ERC
    OPTREE -. "追加 trace.jsonl" .-> ERC

    classDef obj fill:#e3f2fd,stroke:#1565c0,color:#0d47a1;
    classDef run fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20;
    classDef op fill:#fff3e0,stroke:#e65100,color:#bf360c;
    classDef erc fill:#f3e5f5,stroke:#7b1fa2,color:#4a148c;
    class WS,SESSION obj;
    class R1,R2,R3,T1,T2 run;
    class STEP,NODE,OP op;
    class E1,E2,E3,E4 erc;
```

> **三种 Run 入口的用户价值**：
> - **`kind=main`**：主 Agent 自动协作，`plan_phase` 依次经 `requirement → design → task`，最后按 `plan_control` 档位（`none/locked/editable`）执行；用于业务主流程。
> - **`kind=node`**：单独跑一个 Subagent，无 Session/Workspace picker、无持久 Session；用于 Node 开发期的单元自测（`travel-ppt` 每写一个 Node 都先隔离试跑，再进 Workflow）。
> - **`kind=workflow`**：跑固定 Workflow 链，Waterfall 层级比主 Run 多 `workflow.invocation → workflow.step → workflow.attempt → agent.invocation`，可 F9/F10/F5 单步/续跑/跳出；用于专项处理与整链回归。

*（事实源：`app.py:908-915` banner 陈述；`app.py:1327` `cmd_init`；`state.py:76,85-87` scope/run 字段；`op_builders.py:418-450` `tdc_decision` 构造；`models.py:15-23` OP_TYPES 含 `workflow.*` `agent.*`。）*

---

### 2.5 主-子 Agent 组合模型（Agent + Node + Workflow）

这一节是**代码相对旧总纲最大的一处结构性演进**。旧总纲把 Agent Package 当扁平的 `skills/tools/prompts`；实际代码引入了 Node（子 Agent）+ Workflow（固定 node 链）两个组合单元，两个 demo 都以此为骨架。

**三个对象的角色分工**：

| 对象 | 磁盘位置 | 角色 | 编排能力 | 典型例子 |
|---|---|---|---|---|
| **主 Agent** | 根 `prompts/system.md`（无独立 `agent.yaml` 源）| 编排者：理解目标 → 读 generated 里的 Workflow/Node 摘要 → 选自动协作或专项处理 | ✅ 可**自由组合** Node（auto 模式下生成线性 Plan）；不直接持文件/网络/发布 Tool | `market-research-agent-demo`（单主 Agent，无 nodes/workflows）|
| **Node（Subagent）** | `nodes/<id>/node.yaml`；装配里叫 `subagents[]` | 职责隔离的执行单元；独立 `prompts/requirements/dod` 三件套 + 模型档 + 私有 skills/tools/knowledge/permissions | ❌ **不能**调度别的 Node/Workflow；只能跑自身模型循环 + 调自身 Tool | `travel-ppt-agent`：`prepare_trip_context` / `create_deck_proposal` / `build_and_review_deck` / `optimize_target_slides` / `deliver_deck` |
| **Workflow** | `workflows/<id>.yaml` | Node 的**固定线性串联**（`steps[{name,node_ref}]`）+ `budget.{max_tokens,max_cost,token_allocation}` + `specialized.enabled=true` | 无分支/并行/join/循环/嵌套（`_validate_workflow` 强制）| `deck_production`（4 步）/ `material_prepare`（1 步）/ `single_slide_optimize`（3 步）|

**★ 图 2-4：主-子 Agent 组合（以 `travel-ppt-agent` 为原型）**

```mermaid
flowchart TB
    MAIN(["主 Agent<br/>prompts/system.md"])

    subgraph NODES["Node Pool（可复用）"]
        direction LR
        N1["prepare_trip_context"]
        N2["create_deck_proposal"]
        N3["build_and_review_deck"]
        N4["optimize_target_slides"]
        N5["deliver_deck"]
    end

    subgraph WFS["Workflow（固定串联）"]
        direction TB
        WF1["material_prepare<br/>1 step"]
        WF2["deck_production<br/>4 steps"]
        WF3["single_slide_optimize<br/>3 steps"]
    end

    MAIN -. "auto：自由组合" .-> NODES
    MAIN -. "specialized：选 workflow" .-> WFS
    WF1 --> N1
    WF2 --> N1 --> N2 --> N3 --> N5
    WF3 --> N4

    classDef main fill:#fce4ec,stroke:#ad1457,color:#880e4f;
    classDef node fill:#e3f2fd,stroke:#1565c0,color:#0d47a1;
    classDef wf fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20;
    class MAIN main;
    class N1,N2,N3,N4,N5 node;
    class WF1,WF2,WF3 wf;
```

> **Node 引用的三种方式**（对应 `create_deck_proposal/node.yaml`）：`ref` = 引用项目级共享资源；`source` = 私有源码（Node 目录内）；`main_tools.yaml` = 从主 Agent 项目级工具集**白/黑名单继承**（不复制文件、`/sync` 时展开成 `ref`）。同一 Workflow Invocation 内 Node **共享累积 Context**，但 Prompt/Skill/Tool/Knowledge/Policy/模型都不传递——每个 Node 是独立沙箱。

*（事实源：`travel-ppt-agent/nodes/create_deck_proposal/node.yaml`、`travel-ppt-agent/workflows/deck_production.yaml`、`handlers.py:11481` `_validate_workflow`、`handlers.py:11550-11553` workflow 字段规范。）*

---

### 2.6 治理对象（policy → effective_policy · TDC）

治理分两条独立链路：**权限治理链**（capability → policy.yaml → effective_policy → runtime enforcement）与 **TDC 交付治理**（四维仿真检查 → tdc_decision）。

**权限治理链**：

```
[能力声明 capability]              [项目策略 policy.yaml]                [合成只读 effective_policy]           [运行时 enforcement]
 tool.@tool(capabilities=[...])  →  capability_permissions.<cap>       →  /sync 合成 policy 段              →  查表 → allow / user_confirm / deny
 mcp.tools.<t>.capabilities         = allow | user_confirm | deny         + network 段（allow_hosts/deny_hosts    → user_confirm 触发 approval.required
 node.permissions                   | auto_permissions                    /methods.default/hosts）              → approval.resolved 后放行
                                    default: auto_permissions             + mcp_sources 汇总                      → 本会话可 auto_approved 记忆
                                    network: {allow_hosts, deny_hosts,    + workspace_mode
                                             methods.{default, hosts}}
```

**★ 表 2-4：`policy.yaml` 关键字段**（demo：`market-research-agent-demo/trismind/policy.yaml`）

| 字段 | 值域 | 说明 |
|---|---|---|
| `default` | `auto_permissions / allow / user_confirm / deny` | 兜底档；demo 用 `auto_permissions`，⚠️ 总纲规定应为 `deny`，见 §2.8 |
| `capability_permissions.<cap>` | 同上四态 | 逐能力（`agent.plan / user.ask / knowledge.read / workspace.{read,write,delete} / web.read / ticket.create / external.delete / sandbox.execute` 等）|
| `network.default` | 四态 | 网络默认档 |
| `network.deny_hosts[]` | list[str] | 强制黑名单（demo 含 `169.254.169.254 / localhost / 127.0.0.1 / 0.0.0.0`）|
| `network.allow_hosts[]` | list[str] | 白名单 |
| `network.methods.default.<VERB>` | `allow/deny/user_confirm` | 全局方法策略（`GET/HEAD/POST/PUT/PATCH/DELETE`）|
| `network.methods.hosts.<host>.<VERB>` | 同上 | 逐 host 覆盖 |

**★ 表 2-5：TDC 四维**（`.trismind/tdc.yaml` schema）

| 维度 | 语义 | 典型处理 |
|---|---|---|
| **DoD**（`constraints.dod[]`）| 目标一致性：交付是否实质回应原始目标 | 未满足 → rewrite / degrade |
| **Role**（`constraints.role[]`）| 角色一致性：语气/专业深度是否符合声明的角色 | 越角色 → rewrite |
| **Facts**（`constraints.facts[]`）| 事实与引用一致性：外部引用与证据是否语义一致 | 引用不实 → 补充引用 / rewrite |
| **Redlines**（`constraints.redlines[]`）| 红线语义约束：拦截实质危害产物 | 触发 → block |

交付前 TDC 仿真检查，Trace 里落 `tdc_decision` OP，`sections` 含 `triggered_rules` + 开发者可读原因 + 动作 `pass/rewrite/degrade/block`。

*（事实源：`demo/trismind/policy.yaml`、`demo/trismind/generated/effective_policy.yaml`、`demo/.trismind/tdc.yaml`、`op_builders.py:418-450` `tdc_decision` 构造、`config-field-reference.md:149` 权限链说明。）*

---

### 2.7 内存数据结构（AppState · OP · Node · Message · ExecutionPlan）

DevKit 的运行时内存里同时活着两套数据结构，各自独立：

**★ 表 2-6：`AppState` 关键字段**（`state.py:12-108`，落盘 `~/.devkit_v04_state.json`）

| 分组 | 字段 | 类型 · 默认 | 说明 |
|---|---|---|---|
| 账号 | `logged_in / account / online` | `bool/str/bool = False/""/True` | 登录态与联机态 |
| 项目 | `current_project / project_path / projects[]` | `Optional[str] / list[dict]` | 当前项目 + 项目列表 |
| Session | `current_session / current_workspace / workspace_mode / sessions{} / workspaces{}` | `Optional[str] / str="versioned"` | Session 与 Workspace 一一配对 |
| 资源 | `skills[] / tools[] / prompts[] / mcps[] / env_vars{}` | `list/dict` | 内存索引，用于补全与页面渲染 |
| 版本 | `current_version / submissions[] / review_status` | `str="0.1.0"` | 提交与审核 |
| 运行模式 | `edit_mode / plan_control / run_structure / capability_tier / approval_behavior / workspace_default_mode` | 见表下枚举 | 多轴 Mode（详见 §2.4）|
| 运行态 | `run_state / plan_phase / run_turn / run_kind / current_invocation` | `str/int/str` | 状态机字段 |
| 瞬态面板 | `pending_new / pending_init / pending_delete / pending_mcp / pending_editor / pending_mode / pending_object_picker / pending_node_run / pending_workflow_run / pending_requirement / pending_open_picker` | `Optional[dict]` | 各类 wizard/confirm 面板；**不持久化** |
| 导航 | `current_page / current_scope / current_node / current_workflow / page_stack[]` | `str="Project"/"project"` | 作用域栈 |
| 会话辅助 | `session_memo[] / bash_history[] / recent_files[]` | list | `#` 备忘、`!` 历史、`@` 补全 |

**多轴 Mode 枚举**：

| 轴 | 取值 |
|---|---|
| `edit_mode` | `INSERT / NORMAL`（终端 Vim 式）|
| `plan_control` | `none / locked / editable`（Agent 行为约束）|
| `run_structure` | `automatic / specialized` |
| `workspace_mode` | `versioned / direct / readonly` |
| `capability_tier` | `basic / advanced / auto` |
| `approval_behavior` | `auto / confirm / all` |
| `run_state` | `idle / waiting_prompt / executing / waiting_approval / waiting_user / plan_review` |
| `plan_phase` | `""(空) / requirement / design / task` |

**瞬态字段清空协议**（`state.py:116-119`）：`_TRANSIENT = {"run_todos", "session_requirements", "pending_requirement", "pending_mode", "pending_object_picker", "pending_node_run", "pending_workflow_run", "run_state", "plan_phase"}`——重启后清零、`run_state` 强制回 `idle`。这条协议保证瀑布流/Todo/审批面板不会跨会话残留。

**★ 表 2-7：`models.py` 关键数据类**（`原型/devkit/models.py`）

| 类 | 用途 | 关键字段 | 位置 |
|---|---|---|---|
| **`OP`** | 一条 Waterfall 操作记录（折叠+展开双态）| `op_type/symbol/label/summary/duration/timestamp/sections[Node]/inline_hint/depth/expanded/op_id/trace_ref` + **doc14**：`kind ∈ {step,node,op} / parent_id / collapsed / bare / name_zh / name_en / superseded / wait_panel / tier ∈ {user, developer}` + **doc16 流式**：`run_state / partial_text / full_text / lane_total / lane_done / sub_steps / sub_step_done / tool / tool_args / detail_lines / collapse_summary / _pending_reveal` | `models.py:59-124` |
| **`Node`** | 通用树节点（section 或叶子），支撑 OP.sections 的展开树 | `key/value/children[]`；辅助 `leaf()/section()` 链式 API | `models.py:36-56` |
| **`Field_`** | 叶子字段（key+value+children）| `key/value/children[]` | `models.py:20-27` |
| **`Message`** | Stream 消息类型 | `text/msg_type ∈ {normal, command, waterfall, plan, preview, phase} / op / plan / is_navigable / phase_name / phase_collapsed / tier` | `models.py:132-149` |
| **`PlanStep`** | 计划单步 | `id/type ∈ {retrieve, tool, skill, write, validate}/target/note/modified` | `models.py:156-165` |
| **`ExecutionPlan`** | 完整计划 | `steps[PlanStep]/control ∈ {none, locked, editable}/modified/run_id/selected_step/phase ∈ {draft, approved}/style ∈ {todo, metro}/original[]/version/revisions[]/revise_note` | `models.py:168-202` |
| **`Completion`** | 补全候选 | `text/description/available/reason/score/extra/kind ∈ {command, param, file, bash, suggest}` | `models.py:209 附近` |

`OP_TYPES`（`models.py:15-23`）枚举 30+ 种操作，覆盖会话（`session_start / turn.started / turn.completed / run_end`）、执行（`prompt_rendered / knowledge_retrieval / skill_call / tool_call`）、审批（`approval.required / approval.resolved / user.ask / user.answer`）、治理（`tdc_decision / auth_event`）、产物（`file_write / workspace_snapshot / plan_context_compacted`）、Workflow 层（`workflow.invocation / workflow.step / workflow.attempt / workflow.completed / workflow.failed / workflow.cancelled`）、Agent 层（`agent.invocation / agent.final_response`）与 `hook`。

> **两套模型分离的价值**：`AppState` 是「跨会话事实」，可靠地告诉界面「我是谁、在哪、开着什么」；`OP/Message/Plan` 是「本次运行的过程」，随 run 结束而落 trace、随重启而清零。这条分离直接对应 §2.4 的运行期对象层次。

---

### 2.8 与旧文档的偏离（open questions）

以下差异在 PRD 内以**代码 + config-field-reference.md** 为最终口径，旧总纲对应段落需要在后续修订中同步（列出的差异均来自 `00_核心对象与数据模型.json` open_questions）：

| # | 差异点 | 旧文档口径 | 现状口径（以代码/demo 为准）|
|---|---|---|---|
| D1 | **配置目录点前缀** | 总纲 §5.1/§14.4：治理配置在 `.trismind/`（带点，如 `.trismind/policy.yaml`/`.trismind/config.toml`/`.trismind/mcp.yaml`）| demo 里开发者源配置放 `trismind/`（无点：`trismind/config.yaml/policy.yaml`），只有 `tdc.yaml` 留在 `.trismind/`。**新分工：无点=开发者源；有点=本地状态/生成/治理源** |
| D2 | **主装配位置** | 总纲 §5.1/§8.1：`agent.yaml` 是根 Manifest（含 `inputs/outputs/skills/tools/prompts`）| 已拆成根 `metadata.yaml`（最小身份）+ `trismind/generated/agent.yaml`（生成装配）。`inputs/outputs/budget/workspace` 从装配移除（随 run 而变）|
| D3 | **Skill/Tool 承载形式** | 总纲：`skills/<name>/<name>.skill.yaml` + `tools/<name>.tool.yaml` + `test/cases/` | 实际：`skills/<name>/SKILL.md`（Agent Skills frontmatter 规范，无独立 `.skill.yaml`）+ `tools/<name>/tool.yaml` 目录制 + 测试直接放 `test/` 下（非 `test/cases/`）|
| D4 | **MCP 承载** | 总纲：单文件 `.trismind/mcp.yaml` | 改为 per-server：源 `tools/mcp/<name>/config.yaml` + 生成 `trismind/generated/mcp/<name>.yaml` |
| D5 | **Node 命名漂移** | 磁盘 `nodes/` / 装配 `subagents:` / UI `Node` / `node.yaml` 头注释仍写 `agents/<id>/agent.yaml` | 三套命名（**Agent / Subagent / Node**）指同一对象；PRD 与本章统一使用 **Node（Subagent）**，`node_ref` 为字段名 |
| D6 | **CLAUDE.md 核心语义与代码落差** | `Agent/Session/Thread/Mode/Workspace/TDC` 列出 Thread | `Thread` 在原型代码几乎零实现（仅 Session 承载连续上下文）；反而 `Node/Workflow` 是实际落地对象却不在该语义清单中 |
| D7 | **`policy.yaml` 默认档** | 总纲 §6.5.4/§14.4：`default: deny`（default deny + 显式 allow）| demo 用 `default: auto_permissions`（demo 与规范默认值相反）|
| D8 | **`effective_policy` 合成语义未完整实现** | 应从 `policy.yaml` 编译 `capability_permissions` | `_sync_generated:7336-7337` 无条件硬编码 `workspace.read: auto_permissions / workspace.write: user_confirm / web.read: auto_permissions / ticket.create: user_confirm`；只有 `network.{allow_hosts,deny_hosts,default}` 真解析 |
| D9 | **`/build` 不刷新 Node/Workflow generated** | `cmd_build → _sync_generated('all')` 应重装配一切 | 该函数只处理 `agent/mcp/policy/knowledge/tool`；`nodes/workflows` 装配只在 `cmd_sync` 的 `all` 分支单独调（`7156-7160`）。多 Node 项目交付前**必须先跑 `/sync`** |
| D10 | **知识检索配置命名不自洽** | 装配 `agent.yaml` 写 `knowledge.defaults.config_source: knowledge/retrieval.yaml` | 实际文件是逐源 `knowledge/<name>.retrieval.yaml`，且 `index.yaml` 把 `.retrieval.yaml` 当作 `source` 之一列入。检索配置是全局单文件还是逐源文件——**实现不自洽**，PRD 后续章节需收敛 |

> **章节小结**：本章给出的心智应能贯穿后续所有章节——第 3–4 章的命令面（`/sync /build /run /submit`）都以「源→生成」的边界为语义前提；第 5 章的 Run 瀑布流以 §2.4 的 OP 三级树为渲染骨架；第 6 章的治理章节以 §2.6 的双链路为治理蓝图；第 12/14 章的实现索引会针对 §2.8 D8/D9/D10 三处代码-文档缺口给出具体修复位置。凡本章表格出现的字段，均可在 `demo_projects/**` 里找到可运行的实证。
