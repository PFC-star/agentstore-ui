## 1. 产品概述与定位

> 本章读者：**所有人**。先给"想理解产品的人"一个可靠心智——DevKit 是什么、替谁解决什么问题、在 Agent Store 里站在哪个位置、边界划在哪；同时给"要照着开发的人"锚定事实源（运行版代码 `原型/devkit/`、两个 demo、PRD2）。
>
> 文档状态：**当前方案（PRD）· 以现状为准**。本章描述的是运行版已实现的当前实际行为，不是愿景提案；与旧文档冲突时，按 CLAUDE.md 优先级链裁决（见 §1.7 与第 0 章）。事实源为 MAIN 运行树 `原型/devkit/` + 两个 demo（`demo_projects/travel-ppt-agent`、`demo_projects/market-research-agent-demo`）+ PRD2（`项目管理/agent-store-overall-pdr(2).md`）。

---

### 1.1 一句话定义与电梯陈述

**一句话定义**：DevKit 是 TrisMind Agent Store 的**开发者侧本地终端工具（纯 TUI）**，把一个 Agent 从"本地能跑的 prompt/脚本"工程化为可**初始化、配置、运行、测试、复现、提交、迭代**的标准 **Agent Package**。

这句话不是营销词——它是运行版启动横幅（banner）的原话。开发者第一次打开 DevKit（未登录、未开项目）时，屏幕上就是这段自我定义：

> **✳ 欢迎使用 TrisMind DevKit v0.4.0**
>
> DevKit 是 TrisMind Agent Store 的本地开发台——在这里定义、运行、测试、提交你的 Agent。

*（事实源：`原型/devkit/app.py:900-915`；版本常量 `原型/devkit/__init__.py:6` `VERSION = "0.4.0"`。）*

**电梯陈述（对不同听众的一句话）**：

| 听众 | 一句话 |
|---|---|
| 产品/业务 | DevKit 让"个人有效的 Agent"变成"他人可用的 Agent 资产"，把 Agent 开发变成有软件工程属性（可复现、可测试、可治理、可提交审核）的活动。 |
| 开发者 | 一个作用域化的 REPL 终端：`open` 项目 → 编辑 `prompts/tools/skills/mcp/knowledge/policy` 源 → `/sync` 编译 → `/run` 在瀑布流里调试 → `/test` 回归 → `/submit` 交审核。 |
| 平台/架构 | DevKit 是 Agent 生产链路的**本地前段**，产出物止于 **submission bundle（审核提交物）**；正式 `build/sign/scan/publish` 由平台 pipeline 完成（PRD2 R7，`overall-pdr:421`）。 |

---

### 1.2 现状快照（Current-State Snapshot）

> 这是"已实现产品 PRD"区别于"从零 PRD"的特色一节：先告诉读者**产品已经跑起来了，本文是收敛口径**，而非规划愿景。

| 维度 | 现状事实 | 事实源 |
|---|---|---|
| 形态 | 纯 TUI 单进程事件循环，**无 IDE / 无 TUI 框架依赖**：`readchar` 逐字符读键 + 手绘 ANSI 帧渲染 | `原型/devkit/app.py`、`input/terminal.py`（raw 模式）|
| 版本 | 代码常量 `VERSION = "0.4.0"`；demo `schema_version: 0.4` ⚠️ 旧 `README.md` 标题写 v0.5.1，**过时以代码为准** | `__init__.py:6`、`README.md:1` |
| 入口 | `原型/devkit_v04.py` 是向后兼容 shim，仅注入 `sys.path` 后 `from devkit.app import main`；真正实现在模块化包 `devkit/`（约 28,000 行 Python）| `devkit_v04.py:35`、`app.py:main` |
| 交互提示符 | `devkit ▸`（未开项目）/ `<project> ▸`（项目内）/ `run:<session> ▸`（运行态）| `app.py` |
| 状态持久化 | 落盘 `~/.devkit_v04_state.json`；`run_state / pending_*` 等瞬态字段重启清空、回到 `idle` 干净态 | `state.py:9`、`state.py:116-119` |
| demo | 两个可跑 demo：`market-research-agent-demo`（单 Agent 全配置面）与 `travel-ppt-agent`（多 Node + 固定 Workflow 混合编排，5 node / 3 workflow）| `demo_projects/` |
| 质量基线 | headless 测试基线 **9 通过 / 7 失败**；7 个失败是历史 fixture 破损，与功能无关。**回归判据看签名而非绝对数** | `DevKit已实现功能变更记录.md §0`、`devkit/tests/` |

> **重大代码-文档偏离（PRD 必须以代码补齐）**：运行版已引入总纲完全没有的 **Node（子 Agent）/ Workflow（固定 node 链）主-子组合模型**与 **source→generated 装配流水线**。旧总纲仍把 Agent Package 当作扁平的 `skills/tools/prompts`。凡本章及后续章节涉及 Node/Workflow、`metadata.yaml + trismind/config.yaml` 源清单、`agent.yaml` 为生成物者，**一律以代码为准**。

---

### 1.3 解决什么问题（Problem Statement）

**核心痛点**：优质 Agent 资产从"个人本地能跑"到"他人可稳定复用"之间，缺少一条**规范化生产链路**。手工拼装一个 Agent 工程既易错又不可复现——prompt 散落、工具没有契约、权限靠口头约定、知识检索没有配置、提交没有预检、审核没有可追溯的 trace。结果是质量参差、上下文污染、无法治理。

把痛点拆到具体环节，与 DevKit 的应对能力一一对照：

| 开发者痛点（现状之前） | 后果 | DevKit 的应对（现状） |
|---|---|---|
| 手工拼 Agent 工程目录，结构随意 | 换台机器/换个人跑不起来 | `/new`/`/init` 脚手架产出标准 Agent Package 目录（源 vs 生成物二分）|
| 工具就是一段脚本，无 schema、无权限声明 | 调用参数不可控、越权风险 | Tool 走 **code-as-schema**（`@tool` + 类型注解 + docstring 生成 `tool.yaml`）|
| 权限/网络访问靠口头约定 | 上线才发现越权、SSRF | `policy.yaml` 能力四态 + network host→method 治理，`/sync` 合成只读 `effective_policy.yaml` |
| 没有运行可观测性 | 出错难定位、无法复现 | Run 瀑布流（turn→step→node→op 三级树）+ trace 落盘 |
| 提交前没有预检、审核无标准 | 反复打回、来回沟通 | `/build` 五阶段校验 + `/submit` 预检打包上传 submission bundle |
| 交付质量无红线 | 危害产物流出 | TDC 四维约束（DoD/角色/事实一致/红线语义）交付前仿真检查 |

**为什么现在做**：Agent Store 首期 Agent 主要由内部团队开发，平台从一开始就要具备完整的 Agent 开发体系框架与套件（PRD2 R7，`overall-pdr:51`）。DevKit 就是这套"可重复的开发、验证、治理流程"的本地承载面——它把权限/鉴权/TDC 治理**前置到开发态**，而不是留到发布后补救。

```mermaid
flowchart LR
    subgraph BEFORE["现状之前：个人有效"]
        A1["散落的 prompt / 脚本"]
        A2["无契约的工具"]
        A3["口头约定的权限"]
        A4["不可复现、无 trace"]
    end
    subgraph AFTER["DevKit 之后：他人可用"]
        B1["标准 Agent Package"]
        B2["code-as-schema 工具契约"]
        B3["policy → effective_policy 治理"]
        B4["瀑布流 + trace + submission"]
    end
    A1 --> B1
    A2 --> B2
    A3 --> B3
    A4 --> B4
    BEFORE -. "缺规范化生产链路" .-> AFTER
```

---

### 1.4 目标用户与使��场景

DevKit 一期是**面向 Agent 开发者的单人本地工程化开发与提交工具链**，不做多人协作与角色分层（一期边界，总纲 §1.3）。

| 角色 | 技术水位 | 用 DevKit 做什么 | 一期是否覆盖 |
|---|---|---|---|
| 内部开发者 | 高，熟悉终端/YAML/Python | 从模板起 Agent、配全套资源、本地调试、提交审核、按反馈迭代 | ✅ 主要对象 |
| 受邀内测开发者 | 中高 | 同上，依赖平台提供的规范骨架/样例/校验/调试支持 | ✅ 覆盖 |
| 社区开发者 | 不限 | 后续开放，一期不做完全自助的第三方公开上架 | 📋 规划（Non-Goal，见 §1.7）|

**典型使用场景（贯穿作用域栈 devkit → project → page → run）**：

1. **从零起一个 Agent**：`login` → `new`（选模板 minimal/full/empty）→ 编辑 `metadata.yaml`/`trismind/config.yaml` → 逐资源页配 prompt/knowledge/skill/tool/mcp/policy → `/sync` → `/run` 验证 → `/test` → `/submit`。
2. **多 Node 混合编排**（`travel-ppt-agent` 场景）：为"旅游提案 PPT"拆 5 个职责隔离的 Node，用 3 个固定 Workflow（`material_prepare` 1 步 / `deck_production` 4 步 / `single_slide_optimize` 3 步）串联，专项模式下 node 级单步调试。
3. **单 Agent 全配置面**（`market-research-agent-demo` 场景）：一个主 Agent 挂 4 份知识 + 3 个 skill + 5 个 custom tool + 6 个 MCP server，自动协作模式下主 Agent 现场生成 Plan 执行竞品调研。
4. **按审核反馈迭代**：`review` 看审核状态/失败原因 → `edit` 修源 → `/submit --bump` 升版重交。

---

### 1.5 核心价值主张

DevKit 的价值可归纳为四条主张，每条都锚定到已实现能力：

| # | 价值主张 | 落地机制（怎么做到的） | 状态 |
|---|---|---|---|
| V1 | **工程化**：Agent 是可复现的软件工程产物 | 标准 Agent Package 目录 + `metadata.yaml`（最小身份）+ 源清单 | ✅ |
| V2 | **源生成分离**：开发者只维护源，运行只信任生成物 | 编辑源 → `/sync`/`/build` → `trismind/generated/**` 只读装配，运行时/提交只用 generated | ✅ |
| V3 | **治理前置**：权限与红线在开发态就被约束 | `policy.yaml` 四态 + network 裁决 + TDC 四维，`/sync` 合成 `effective_policy.yaml` | ✅（`effective_policy` 的 capability 段当前为硬编码模板，⚠️ 见第 12/14 章）|
| V4 | **可观测运行**：运行即可调试、可暂停、可追溯 | Run 瀑布流三级树 + 审批真实暂停 + node 级 F9/F10/F5 调试 + trace 落盘 | ✅（auto 富流程 123 断言全绿）|

> **设计原则**：开发者只编辑"源"（`metadata.yaml`、`trismind/config.yaml`、`trismind/policy.yaml`、`prompts/`、`knowledge/`、`skills/`、`tools/`、`tools/mcp/`、`nodes/`、`workflows/`、`test/`）；`trismind/generated/**` 一律**只读**，由 `/sync` 或 `/build` 生成，手改会被下次编译覆盖。这条边界是 DevKit 全部构建语义的基石。

---

### 1.6 与 Agent Store 的关系（DevKit 在 Agent Store 中的位置）

DevKit 只是 Agent 生产链路的**本地前段**。理解它在 Agent Store 全局中的位置，关键在于一条边界：

> **DevKit 本地 build 的边界是生成用于审核的 submission bundle，不生成正式线上 Agent Package。** 正式 Agent Package 的 build、sign、scan、publish，以及最终可上架 Agent Asset 的生成，由平台侧 pipeline 完成。（PRD2 R7，`overall-pdr:421`）

三方分工：

| 承载面 | 归属 | 职责 | 产出 |
|---|---|---|---|
| **DevKit / CLI**（本地） | 开发者侧 | 登录、建模板、本地运行/调试、validate、test、生成 submission bundle、提交审核、查看日志 | submission bundle（`.trismind/builds/<project>.zip` + `manifest.yaml`）|
| **开发者中心 SaaS**（浏览器） | 开发者侧 | 身份、CLI 授权、submission 记录、审核状态、反馈收件箱、轻量编辑、收益面板 | 授权 token / scope、审核状态、反馈流 |
| **平台 pipeline** | 平台侧 | rebuild、scan、审核、sign、publish | 正式 Agent Package → 上架 Agent Asset |

**★ 关系图：DevKit 在 Agent Store 中的位置**

```mermaid
flowchart TB
    Dev(["开发者"])

    subgraph LOCAL["本地（Desktop）"]
        direction TB
        DK["DevKit / CLI （纯 TUI）<br/>init · configure · run · debug<br/>validate · test · build"]
        SRC["源文件<br/>metadata.yaml · trismind/config.yaml<br/>prompts/ knowledge/ skills/ tools/<br/>tools/mcp/ nodes/ workflows/ test/"]
        GEN["trismind/generated/**（只读装配）<br/>agent.yaml · effective_policy.yaml<br/>nodes/*.yaml · workflows/*.yaml"]
        BUNDLE["submission bundle<br/>.trismind/builds/*.zip + manifest.yaml"]
        SRC -- "/sync · /build" --> GEN
        GEN --> BUNDLE
    end

    subgraph SAAS["开发者中心 SaaS（浏览器）"]
        direction TB
        AUTH["身份 / CLI 授权 / token·scope"]
        FB["反馈收件箱 / 审核状态"]
        EDIT["已上架 Agent 轻量编辑"]
    end

    subgraph PIPE["平台 pipeline（平台侧）"]
        direction TB
        REBUILD["rebuild"]
        SCAN["scan / review"]
        SIGN["sign"]
        PUB["publish"]
        REBUILD --> SCAN --> SIGN --> PUB
    end

    subgraph STORE["Agent Store 运行环境"]
        direction LR
        ASSET["Agent Asset（正式上架包）"]
        WEB["Web 云端运行"]
        DESK["Desktop 本地运行"]
        ASSET --> WEB
        ASSET --> DESK
    end

    Dev --> DK
    DK --> SRC
    Dev -. "浏览器管理" .-> SAAS
    AUTH -. "登录授权 CLI" .-> DK
    BUNDLE == "提交审核（/submit）" ==> PIPE
    PUB --> ASSET
    FB -. "私密反馈 + trace 引用" .-> DK
    EDIT -. "轻量修改进版本/审计流" .-> ASSET

    classDef local fill:#e3f2fd,stroke:#1565c0,color:#0d47a1;
    classDef saas fill:#f3e5f5,stroke:#7b1fa2,color:#4a148c;
    classDef pipe fill:#fff3e0,stroke:#e65100,color:#bf360c;
    classDef store fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20;
    class DK,SRC,GEN,BUNDLE local;
    class AUTH,FB,EDIT saas;
    class REBUILD,SCAN,SIGN,PUB pipe;
    class ASSET,WEB,DESK store;
```

> **读图要点**：粗实线（`==>`）是 DevKit 的唯一"出口"——提交 submission bundle 给平台 pipeline。DevKit **不越过这条线**去做 sign/scan/publish。它与开发者中心 SaaS 的关系是"SaaS 管身份/反馈/轻量编辑，DevKit 管本地工程/调试/打包"（PRD2 R7，`overall-pdr:404`）。

**双运行环境语义**：Agent Store 统一 Web（云端）+ Desktop（本地）双运行环境（CLAUDE.md §3）。DevKit 本身是 Desktop 上的**开发工具**；它产出的 Agent 最终在 Web 与 Desktop 两种环境运行——但那已是 pipeline 发布之后的事，不在 DevKit 边界内。

---

### 1.7 产品边界（做什么 / 不做什么）

**本篇在文档体系中的定位（冲突裁决）**：出现口径冲突时，按 CLAUDE.md 优先级链决策，越靠前优先级越高——

```text
P0  项目管理/agent-store-overall-pdr(2).md（PRD2）
P1  项目管理/devkit产品设计文档总纲V2.md · 09_DevKit总纲修订策略.md
P2  组件规格说明 Component Spec V1.2 · 技术架构 v1.3 · Agent 核心组件架构
P3  历史草案（Agent_Store_产品需求.md 等）
```

此外，凡"文档 vs 运行代码"冲突，**以 MAIN 运行树 `原型/devkit/` + git + 可复现 demo 为准**（对齐项目纪律"运行版=MAIN"）。

**DevKit 做什么（In Scope，一期）**：

| 能力域 | 具体做 | 状态 |
|---|---|---|
| 初始化 | `new`/`init` 脚手架，三档模板 minimal/full/empty | ✅ |
| 配置 | prompt / knowledge / skill / tool（code-as-schema）/ mcp / policy 六类资源页编辑 | ✅ |
| 编排 | Node（子 Agent）+ 固定 Workflow 主-子组合；auto 自动协作 / workflow 专项两种运行心智 | ✅ |
| 构建 | `/sync`（源→generated）、`/build`（校验+同步+发现测试+打 zip/manifest）| ✅ |
| 运行/调试 | `/run` Run 瀑布流、审批真实暂停、node 级调试（F9/F10/F5/Shift+F5）| ✅ |
| 测试 | `/test` 用例与回归（当前结果为 UI mock，⚠️ 见第 14 章）| 🚧 |
| 提交 | `/submit` 预检打包上传 submission bundle、`review` 看审核状态、`--bump` 迭代 | ✅ |
| 治理 | 权限四态 + network 裁决 + TDC 四维，`effective_policy` 合成 | ✅（capability 段硬编码，⚠️）|

**DevKit 不做什么（Non-Goals，一期明确不做）**：

| # | 不做 | 原因 / 归属 |
|---|---|---|
| N1 | 不做正式线上包的 build/sign/scan/publish | 归平台 pipeline；DevKit 止于 submission bundle（PRD2 R7）|
| N2 | 不做图形化低代码编排 | 一期是纯 TUI 终端工具，唯一可编排单元是 Node（子 Agent）|
| N3 | 不做多人协作 / 角色分层 | 一期是单开发者本地工具链（总纲 §1.3）|
| N4 | 不做开放的第三方公开上架与开发者分成 | 公开上架/收益受平台审核与权限约束（PRD2 R7，`overall-pdr:441`）|
| N5 | 不做 AI 辅助开发 | 一期不做；旧 `README` 的 `/ai` `/apply` `/discard` 命令**已移除**，裸文本输入改为路由到 run 追加 prompt（`app.py:append_run_prompt`）|
| N6 | 不做完整图形化 IDE | 仅提供支持 Kiro 模式联调的轻量 IDE 插件（PRD2 R7）|
| N7 | 不做开放 MCP 市场 | MCP 走本地 `tools/mcp/<name>/config.yaml` 声明 + `connect` + `/sync mcp`，不引入市场 |

> **易踩坑提醒（这些是"已移除/过时"，不要写成现存功能）**：
> - MCP 的 `perm` / `show` / `test` / `ide` / `reload` / `reset` / `logs` 子命令**已移除**——权限改配置后走 `/sync mcp` 生效，连接走 `connect`（`handlers.py:9138-9153`）。
> - `/agent` 命令名实不符：help/补全里仍列但**无实现**，真正入口是 `/node`（`cmd_node`，内部 `kind='agent'`）。
> - 版本号对外口径需统一：代码 `0.4.0` 是准，`README` 的 `v0.5.1` 已过时。

---

### 1.8 本章小结与去向

- **想理解产品的人**：读完本章你应已建立心智——DevKit 是本地终端工具，把 Agent 工程化并产出 submission bundle 交平台审核；它不发布、不做低代码、一期单人。继续读第 2–7 章（问题/目标/用户旅程/概念模型/架构）。
- **要照着开发的人**：本章的事实源（`原型/devkit/app.py`、`state.py`、两个 demo）与边界（源 vs generated、DevKit vs pipeline）是后续所有章节的地基。作用域栈、命令矩阵、配置 schema、权限治理、实现索引分别在第 9–14 章展开；本章出现的每个 ⚠️ 标注都会在对应章节校准。
