# 第四章 CLI 教程重构 Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use executing-plans to implement this plan task-by-task.

**Goal:** 将 `docs/cli/` 重构为一套以真实命令实现为事实源、兼顾任务学习与精确参考、可自动检查完整性的第四章 CLI 教程。

**Architecture:** 保留 `4-1` 至 `4-5` 作为稳定主入口，增加资源页分册、典型工作流、交互模式和故障排查页面。整体采用“总览与导航 → shell/页面命令参考 → 专题教程 → 故障排查”的渐进披露结构；教程只讲完成任务所需步骤，完整语法和边界集中在参考页，通过链接连接而不重复复制。

**Tech Stack:** Markdown、YAML 文档清单、Python `unittest` 文档契约测试、仓库现有 DevKit 命令实现与 `devkit.tests.test_document_contract`。

---

## 一、研究结论

本计划参考以下 Claude Code 官方资料的组织方法，快照与分析已保存在 `docs/reference/claude/`：

- `overview.md`：入口按用户目标组织，不以功能清单代替导航。
- `commands.md`：先按典型工作阶段解释命令，再提供完整命令表。
- `cli-reference.md`：shell 启动命令、子命令和 flags 独立于会话内命令。
- `common-workflows.md`：使用“具体场景 → 分步动作 → 输入示例 → 预期状态 → Tip”的任务模板。
- `interactive-mode.md`：快捷键、输入模式、历史、交互行为独立成参考页。
- `troubleshooting.md`：先用“症状 → 处理页面”路由，再展开恢复步骤。
- `llms.txt`：教程、概念、配置、参考和故障排查属于不同的信息层。

应借鉴的是信息架构和描述方法，不复制 Claude Code 的命令、术语和版本说明。

## 二、当前第四章的主要问题

### 2.1 信息架构问题

1. `4-1` 同时承担安装、版本、页面层级、角标和输入语法，缺少“读者现在应该去哪一页”的入口导航。
2. shell 命令、项目层裸词、资源页子命令和 Run 层斜杠命令没有形成明确的参考边界。
3. `4-3` 和 `4-4` 主要是命令表，缺少前置条件、状态变化、交互面板、成功结果、失败路径和相近命令区别。
4. `4-4-resources.md` 把九类资源塞进一页，后续补齐细节后会过长，且难以从其它教程链接到精确锚点。
5. `4-5-run.md` 仍有 TODO，命令、输入前缀、Plan、审批、产物、调试和退出行为未形成完整契约。
6. 没有独立的交互模式页；pending/footer 面板、普通输入、命令历史、Esc、Enter 和页面返回规则只能散落重复。
7. 没有典型工作流页和错误排查页，读者必须从命令名猜操作顺序。
8. 没有完整命令覆盖清单，文档容易再次与 `handlers.py`、`app.py` 和契约测试漂移。

### 2.2 内容完整性问题

每条复杂命令普遍缺少以下一项或多项：

- 完整签名和必填/可选参数约定；
- 命令在哪个角标/页面可用；
- 无参数行为；
- 前置条件；
- 打开的面板与确认阶段；
- 成功后的页面、文件或状态变化；
- 取消行为；
- 输入限制与路径解析；
- 错误码、失败条件和恢复命令；
- 与相近命令的区别；
- 可继续阅读的资源 schema 或任务教程。

### 2.3 实现核对后确认的问题

#### 命令边界与页面模型

- shell 层实际包含 `trismind`、`trismind --version`、`trismind upgrade` 和 `trismind demo [target] [--setup-only]`【不需要这个什么demo命令吧】；现有第四章没有记录 demo，也没有区分 shell `upgrade` 与 TUI 内不可达的旧 handler。
- 非 Run 页面除裸词命令外，实际还支持 `@path`、`!command`、`#memo`【memo删掉】 三类输入前缀。现有文档把这些前缀只写在 Run 层，范围错误。
- resource page 的返回是 page stack 语义，不总是固定回 project。MCP 的 `exit` 返回 Tool；从资源页进入 Session/IDE 后会返回来源页；Workspace 当前契约则返回 Project。
- project 根的 `exit` 直接退出进程，不是回到仍可交互的“全局层”【已经是取消全局层了吧？直接就是退出了】。
- `help` 并非所有页面都有同等完整的专属帮助；Test/Session/IDE 存在简化或兜底输出，文档不能笼统声称完全一致。
- `version` 与 `upgrade devkit|agent-core` 的 TUI handler 仍存在，help 甚至可能展示它们，但正常命令白名单不放行。文档必须以可达路由为准，不能从 handler 或 help 文案反推公开命令。

#### Project 与资源页面

- `4-3-project.md` 的 Run 小节仍标注“待修正完善”；`4-4-resources.md` 的 Policy 小节仍标注“待优化”；`4-5-run.md` 明示调试流程待补充。【run相关的先不用管】
- `4-3-project.md` 的项目命令总表漏列 `test`，进入资源页表漏列 `config`，并把“不带参数打开选择器”错误泛化到所有资源；实际只有 Node/Workflow 使用对象 picker。
- Node/Workflow 的 New、名称输入、冲突 Open/Rename/Cancel、删除确认和返回路径没有文档化。
- Workflow `list` 列的是当前 Workflow 的有序 Node，不是所有 Workflow。【删除workflow概念，和相关命令，改为ability ，主Agent调用ability，ability灵活调用node，不再是非要线性的工作流了，ability包含 prompt（定义如何组织ability具有的node）node里面和之前类似，不过添加一些字段：是否是头结点（如果是的话，那么ability将会第一个调用，是否依赖于什么产物，也就是相当于加了一个prompt类型，类似dod，不过是开始的条件，这个如果有的话就会用，没有的话也行，主Agent只能控制到ability粒度，无法控制到node粒度，这部分你也可以根据我的思想再设计一下，核心就是如果开能力模式，就是可以选择不同的能力，一个能力下面有几个node，如果开启ultra模式，那么就是相当于主agent可以灵活调用ability，ability再灵活调用node】
- Skill/Tool/Knowledge/Prompt 的 handler 仍存在部分 project 参数旁路或旧分支，但页面白名单不允许。正式文档应只记录页面白名单和受支持入口，并通过测试推动旁路后续收敛。
- Test `new [name]` 实际直接生成固定 YAML；无名使用默认名称，不打开模板选择器。现有文档“从模板新建”容易产生错误预期。
- Config `set` 只能修改已经存在的标量 key，不能新增 key，也不能修改 mapping/list/block scalar；这是当前页面缺失的关键限制。【所有的set，都要可get，可以只get某字段，也可以看完全部】
- Policy test 需要补齐默认 capability、`--host`、`--method`、`--risk`、dry-run/no-network 和决策结果。
- 【系统默认的字段的都要有明确格式，都要设计好，然后校验，validate的时候可以校验，以及现在的validate命令no mcp不应该有警告，no skill也是，no tool也是，什么时候有警告，什么时候不会有警告，警告的层级，能否编译通过等，这些都要详细设计好】

#### Workspace、MCP 与 Knowledge

- Workspace `snapshot` 无 message 时会打开文本面板，且只适用于 versioned/local；`revert` 必须显式给 workspace id；`diff` 的默认比较基线和 HEAD 语义需要按实现精确描述。
- Workspace 删除只删除注册记录，不删除目录；direct/readonly 的受限操作需要单独列出。
- MCP `add` 的文档签名与示例不一致，并遗漏 transport、URL、stdio command、env、header、scope、preset 与交互 wizard。
- MCP `delete` 当前只删除 state 记录，不删除磁盘配置，后续 list/discover 可能再次发现；不能笼统写成“删除 server”。
- MCP 配置兼容 `tools/mcp/<name>.yaml` 与 `tools/mcp/<name>/config.yaml`，需先确定 canonical 写法，再解释兼容读取。
- Knowledge `add` 对不存在的文件会创建 TODO note，目录不会被复制；`preview --query` 的多词 query 需要加引号。现有页面没有说明这些行为。

#### Run 文档的直接冲突
【run先不用管】
- `4-1` 示例写 Run 内 `/switch`，但当前 Run 命令白名单只确认 `help`、`mode`、`artifacts`、`diff`、`exit`；`/switch` 会在分发前被拒绝。
- 因此 Run 章节必须独立审计，不能继续沿用旧文档中的命令或调试键位。

#### 构建与发布

- build 的真实 blocker 覆盖 config metadata、Policy、Prompt、Skill、Node、Workflow、Tool decorator/函数、Test schema 与 MCP tools block；现有页面只写“源文件校验失败”。
- submit 的默认 bump、默认 note、`pending_review` 结果、登录/在线状态和参数解析边界均需按实现补齐。

实施时必须以可执行路由、页面白名单和契约测试为事实源，不能把现有文档、help 文案、死代码或 handler 旁路直接当作公开产品契约。

## 三、目标目录结构

保留现有主文件路径，降低既有链接失效范围；新增页面承担细节。

```text
docs/cli/
├── 4-1-command-system.md              # 第四章入口、三类命令面、语法与页面模型【删除页面的概念，这个很难解释，且会造成误解，主要就是介绍命令体系，这块参考一下claude是如何介绍的哈】
├── 4-2-global.md                      # 全局命令及 Workspace/Session/IDE
├── 4-3-project.md                     # project 层：init【删掉init命令】/validate/run/test/build/submit
├── 4-4-resources.md                   # 资源页导航、共同行为、完整速查矩阵
├── resources/
│   ├── node-workflow.md               # Node 与 Workflow 页面【这些都是一个配置文件，一个具体的md哈，里面可以再细分目录】
│   ├── skill-tool.md                  # Skill、Tool 与 MCP 页面
│   ├── prompt-knowledge.md             # Prompt 与 Knowledge 页面
│   ├── policy-config.md               # Policy 与 Config 页面
│   └── test.md                        # Test 页面
├── 4-5-run.md                         # run 层完整参考；范围以 Run 正式契约为准
├── 4-6-interactive-mode.md            # 输入、补全、历史、panel、取消、页面返回【这个run相关的还是写在run里，其它的取消，返回等，写在命令体系里吧】
├── 4-7-common-workflows.md            # 命令导向的典型任务例程【这个先删掉，暂时不需要，这个实际上是在第三章的哈】
├── 4-8-troubleshooting.md             # 症状/错误码驱动的排查入口【这个注意要能够被链接在前面的命令介绍环节】
├── command-contract.yaml              # 文档覆盖矩阵，不定义产品行为【这个删掉】
└── README.md                           # 第四章目录与读者路径
```

`docs/resources/` 继续只解释 YAML、Prompt 和目录字段；`docs/cli/resources/` 只解释资源页命令。两者通过精确锚点互链，不复制 schema。

## 四、页面写作规范

### 4.1 页面开头模板

```markdown
---
title: <标题>
description: <一句话说明范围>
---

# <标题>

> <该页解决什么问题，不解决什么问题。>

<一段范围和前置状态说明。>

本页包括：

- [任务或主题一](#...)
- [任务或主题二](#...)
```

短页面可以省略“本页包括”，长页面必须提供页内导航。

### 4.2 单条命令模板

复杂命令使用以下字段；简单命令可以合并，但不得省略事实：

```markdown
## <动作标题>

一句话说明作用和可用页面。

**用法**

| 命令 | 描述 | 示例 |
|---|---|---|
| `<完整签名>` | <行为> | <只在需要替换参数时提供> |

**参数**

| 参数 | 是否必填 | 说明 |
|---|---|---|
| `<name>` | 是 | ... |

**执行行为**

1. 前置条件。
2. 是否打开交互面板。
3. 确认后改变什么。
4. 完成后停在哪个页面。

**限制与错误**

| 条件或错误码 | 原因 | 处理 |
|---|---|---|
| `resource.not_found` | ... | ... |

**相关内容**

- [任务教程](...)
- [资源字段](...)
```

### 4.3 命令描述必须回答的问题

每条命令至少回答：

1. 在哪里输入；
2. 完整语法是什么；
3. 参数接受什么值；
4. 无参数时发生什么；
5. 是否进入页面或打开面板；
6. 成功后文件、记录或页面如何变化；
7. Esc/取消后回到哪里；
8. 哪些状态会被拒绝；
9. 用户看到什么稳定错误码或结果标识；
10. 下一步通常使用什么命令。
11. 注意添加命令可能造成的副作用等【也就是真实发生文件修改，或者什么（不可撤回的那种）】

### 4.4 统一语法约定

在 `4-1-command-system.md` 一次定义：

- `<arg>`：必填参数；
- `[arg]`：可选参数；
- `<a|b>`：必填枚举；
- `[--flag <value>]`：可选 flag；
- `...`：允许重复；
- `project ▸` 等：页面角标，不是命令；
- 裸词命令与 Run 层 `/command` 的边界；
- shell 中的 `trismind ...` 与进入 TUI 后命令的边界。

### 4.5 示例规则

- 使用统一的 `travel-guide-agent` 示例。
- ID 固定使用 `ws_001`、`sess_001`、`snap_001` 等一致样例。
- 每个任务例程说明起始角标和结束角标。
- 输出只保留用户判断成功所需的稳定字段，不复制时间戳等易变文本。
- 不用重复命令本身作为“示例”；仅在参数需要替换时增加示例列。
- 不解释基础方向键；只说明产品特有的输入所有权、取消和页面返回规则。

## 五、实施任务

### Task 1：建立真实命令清单与文档契约

**Files:**
- Create: `docs/cli/command-contract.yaml`
- Create: `原型/devkit/tests/test_cli_documentation_contract.py`
- Reference: `原型/devkit/app.py`
- Reference: `原型/devkit/commands/handlers.py`
- Reference: `原型/devkit/state.py`
- Reference: `原型/devkit/tests/test_document_contract.py`

**Step 1: 记录当前测试基线**

Run:

```bash
cd 原型
.venv/bin/python -m unittest devkit.tests.test_document_contract -q
```

Expected: 当前非 Run 契约测试全部通过；记录实际测试数量，不在文档中手填过期数字。

**Step 2: 从实现提取页面与命令矩阵**【这个不需要，直接参考我们之前写的文档即可，暂时不需要看代码，代码里面还不完善，我们先完善文档，再完善代码】

先从 `app.py` 的 `_cmd_available`、`PAGE_COMMANDS`、Run 命令白名单和 dispatch 顺序确定“能否到达”，再进入 handler 读取行为；不能把存在但被白名单挡住、被 removed 分支提前返回或只能通过偶然参数旁路到达的代码写成公开命令。

按以下 surface 建表：

- shell：`trismind`、`--version`、`upgrade`、`demo [target] [--setup-only]` 以及真实支持的启动参数；
- 跨页命令与输入前缀：`help`、`login`、`logout`、`workspace`、`session`、`ide`、`exit`、`@path`、`!command`、`#memo`；
- project；
- workspace；
- session；
- IDE；
- test；
- Node；
- Workflow；
- Skill；
- Tool；
- MCP；
- Prompt；
- Knowledge；
- Policy；
- Config；
- Run。

每项记录：`syntax`、`surface`、`availability`、`arguments`、`panel_stages`、`success_state`、`errors`、`exit_target`、`source`、`documented_in`。额外标记 `reachable`、`page_whitelisted`、`legacy_handler` 和 `run_scope`，确保死代码与公开契约分开。

**Step 3: 明确事实优先级**

出现冲突时依次采用：

1. 可执行路由与 handler；
2. 当前契约测试；
3. schema/状态结构；
4. Usage 教程；
5. 当前第四章。

文档与实现冲突时，本轮先写入审计表；除非用户另行批准，不借文档重构顺带修改产品行为。

**Step 4: 写失败的文档覆盖测试**

至少检查：

- contract 中每个公开命令都有 `documented_in`；
- `documented_in` 文件存在；
- 每个 shell/页面命令在目标 Markdown 中出现；
- 已删除的 `back`、项目层 `new/open/delete` 等不得作为可用语法出现；
- 非 Run 页不得把 `/command` 写成可用命令；
- Run 页命令必须保留 `/`；
- 本地 Markdown 链接目标存在；
- 不得存在 `【待优化】`、`【待修正完善】` 或未登记 TODO。

**Step 5: 运行测试确认先失败**

Run:

```bash
cd 原型
.venv/bin/python -m unittest devkit.tests.test_cli_documentation_contract -v
```

Expected: 因目标页面尚未补齐而 FAIL，失败信息明确指出缺失命令或文件。

**Step 6: Commit（执行阶段按用户授权决定）**

```bash
git add docs/cli/command-contract.yaml 原型/devkit/tests/test_cli_documentation_contract.py
git commit -m "test(docs): define CLI documentation contract"
```

### Task 2：重写第四章入口与命令体系

**Files:**
- Create: `docs/cli/README.md`
- Modify: `docs/cli/4-1-command-system.md`
- Test: `原型/devkit/tests/test_cli_documentation_contract.py`

**Step 1: 写第四章 README**

提供三条读者路径：

| 目标 | 起点 |
|---|---|
| 第一次使用 | `4-1` → `4-7` 的首次项目工作流 |
| 查某条命令 | `4-2` / `4-3` / `4-4` / `4-5` |
| 遇到错误 | `4-8` |

**Step 2: 重构 `4-1`**

顺序固定为：

1. 第四章覆盖范围；
2. shell、非 Run 页面、Run 三类命令面；
3. 页面层级与角标；
4. 裸词和斜杠规则；
5. 参数语法；
6. 一个从 `trismind` 到资源页再返回的最小例程；
7. “按工作阶段选择命令”表；
8. 下一步链接。

安装的详细操作应链接到 `docs/GETTING-STARTED.md` 或 3.1；本页只保留 shell 命令参考，避免重复维护三份安装教程。

**Step 3: 补齐 shell 命令参考**

只写实现确认支持的命令。每项包含运行目录、是否进入 TUI、退出码或结果、前置条件和示例。

**Step 4: 运行文档测试**

Run:

```bash
cd 原型
.venv/bin/python -m unittest devkit.tests.test_cli_documentation_contract -v
```

Expected: `README`、语法约定和 shell 命令相关断言 PASS。

**Step 5: Commit（执行阶段按用户授权决定）**

```bash
git add docs/cli/README.md docs/cli/4-1-command-system.md
git commit -m "docs(cli): rebuild chapter overview"
```

### Task 3：补齐全局命令与管理页面

**Files:**
- Modify: `docs/cli/4-2-global.md`
- Test: `原型/devkit/tests/test_cli_documentation_contract.py`

**Step 1: 写全局可用性矩阵**

矩阵必须区分 project、普通资源页、Workspace、Session、IDE、MCP、Run，并标明 `help`、`login`、`logout`、`workspace`、`session`、`ide`、`exit` 的实际可用范围。

**Step 2: 补齐 Workspace**

逐项记录：

- `list` 的字段；
- `new`、`--mode`、`--path` 的组合与跳过哪些面板；
- 非空目录确认；
- versioned/direct/readonly 的允许操作；
- snapshot ID 与 Git commit 的关系；
- `revert` 的目标选择和破坏性影响；
- `diff` 的参数省略规则；
- `delete` 只删除注册记录还是目录；
- 当前 workspace 被删除后的状态；
- 每个拒绝场景和恢复方式。

**Step 3: 补齐 Session 与 IDE**

说明列表字段、删除确认、空列表、`ide` 和 `ide <file>` 的差异、文件名搜索顺序、相对/绝对路径边界、IDE config 面板和返回位置。

**Step 4: 补齐登录与退出行为**

说明在线/离线、重复登录、未登录 logout，以及每个页面上的 `exit` 目标。Ctrl+D 与 `exit` 分开记录。

**Step 5: Run tests**

```bash
cd 原型
.venv/bin/python -m unittest devkit.tests.test_cli_documentation_contract devkit.tests.test_document_contract -q
```

Expected: PASS。

### Task 4：重写 project 层参考

**Files:**
- Modify: `docs/cli/4-3-project.md`
- Test: `原型/devkit/tests/test_cli_documentation_contract.py`

**Step 1: 修正项目命令总表**

必须包含真实公开的 `init`、`validate`、`run`、`test`、`build`、`submit` 和所有资源页入口；删除所有不可达或已废弃命令。

**Step 2: 补齐 init**

列出三种模板的精确文件清单、当前目录规则、已初始化/非空目录冲突、覆盖确认、成功后的角标与下一步。

**Step 3: 补齐 validate**

提供完整 target 语法、类型 target 与单资源 target 的支持范围、输出结构、失败状态和修复路径。明确 `validate` 与资源页内 `validate` 的差异。

**Step 4: 补齐 test**

project 的 `test` 只解释“进入 Test 页”；Test 页命令移动到 `docs/cli/resources/test.md`，这里链接过去。

**Step 5: 补齐 build**

记录 source validation、生成目录、manifest、zip、blocker、重复构建行为，以及 build 与 validate 使用同一组校验的契约。

**Step 6: 补齐 submit**

记录登录/在线前置条件、`--bump` 与 `--version` 互斥或优先级、semver、note、preflight 项目、成功结果和失败恢复。

**Step 7: 为 run 只保留入口摘要**

这里解释从 project 启动 run 的参数；Run 层内部命令链接到 `4-5-run.md`，不得重复两套定义。

**Step 8: Run tests**

```bash
cd 原型
.venv/bin/python -m unittest devkit.tests.test_cli_documentation_contract devkit.tests.test_document_contract -q
```

Expected: PASS。

### Task 5：拆分并补齐资源页命令

**Files:**
- Modify: `docs/cli/4-4-resources.md`
- Create: `docs/cli/resources/node-workflow.md`
- Create: `docs/cli/resources/skill-tool.md`
- Create: `docs/cli/resources/prompt-knowledge.md`
- Create: `docs/cli/resources/policy-config.md`
- Create: `docs/cli/resources/test.md`
- Test: `原型/devkit/tests/test_cli_documentation_contract.py`

**Step 1: 把 `4-4` 改为资源导航与共同行为页**

保留：

- 资源入口矩阵；
- 页面角标；
- `list`、`switch`、`new`、`validate`、`delete`、`ide`、`exit` 的共同行为与差异表；
- 项目级资源与 Node 引用关系；
- 五个分册链接；
- 完整资源页命令速查矩阵。

删除各资源的重复详情。

**Step 2: 写 Node/Workflow 页**

覆盖选择器、新建、冲突处理、list/switch、IDE 路径、validate、run、delete、Node 与 Workflow 互跳、删除确认、返回路径和 schema 链接。

**Step 3: 写 Skill/Tool/MCP 页**

覆盖名称规则、生成文件、冲突、Python tool 校验、Tool → MCP → Tool 页面栈，以及 MCP 的 add/add-json/discover/connect/list/schema/delete 完整状态机。

MCP 至少提供 remote 与 local 两套完整例程，并说明：

- transport/url/command/args；
- JSON quoting；
- discover 与 connect 的区别；
- enabled/authenticated/status 的含义；
- build 只装配哪些工具；
- 认证失败、配置错误和连接失败如何恢复。

**Step 4: 写 Prompt/Knowledge 页**

覆盖 Prompt 可执行命令、文件入口；Knowledge 的项目内路径限制、目录/Markdown/YAML、重名确认、validate 范围、preview query 和无结果场景。

**Step 5: 写 Policy/Config 页**

Policy 覆盖 validate/test 的 capability、host、method 和裁决输出；Config 覆盖 key path、值解析、已存在键限制、修改结果和 schema 链接。

**Step 6: 写 Test 页**

覆盖 list、run、`--case`、`--failed`、new、生成文件、无用例、无失败记录、执行结果和 Run 层测试的边界。

**Step 7: Run tests**

```bash
cd 原型
.venv/bin/python -m unittest devkit.tests.test_cli_documentation_contract devkit.tests.test_document_contract -q
```

Expected: PASS。

### Task 6：独立整理交互模式

**Files:**
- Create: `docs/cli/4-6-interactive-mode.md`
- Modify: `docs/cli/4-1-command-system.md`
- Modify: `docs/cli/4-2-global.md`
- Modify: `docs/cli/4-4-resources.md`
- Test: `原型/devkit/tests/test_cli_documentation_contract.py`

**Step 1: 记录输入所有权与输入前缀**

明确普通命令输入、命令历史、补全和 pending/footer 面板的互斥关系。单独记录 `@path`、`!command`、`#memo` 的真实跨页可用范围、项目 cwd、输出截断、历史记录与空输入错误；不得继续把三者误写成 Run 专属。

**Step 2: 记录面板类型**

按行为而非内部变量名组织：选择、文本输入、路径输入、确认、冲突处理、对象选择。每类说明 Enter、Esc、错误显示和取消后的状态。

**Step 3: 记录页面导航**

提供 project → resource → nested resource → exit 的页面栈示例，特别标明 MCP 返回 Tool、Workspace/Session/IDE 返回来源页或 project 的真实规则。

**Step 4: 记录历史与补全**

说明何时 Up/Down 属于历史，何时属于面板选择；不重复解释基础键位。

**Step 5: 链接替代重复说明**

其它页面只写该命令特有的面板阶段，统一行为链接到本页锚点。

### Task 7：完成 Run 层参考

**Files:**
- Modify: `docs/cli/4-5-run.md`
- Reference: `docs/usage/3-4-debug-and-run.md`
- Reference: `原型/devkit/` 中 Run 路由与状态实现
- Test: 新增或扩展 Run 文档契约测试

**Step 1: 单独确认 Run 契约**

Run 层此前不属于非 Run 实现范围。编写前必须重新审计真实实现，不得从旧 TODO 推断。

**Step 2: 建立 Run 命令矩阵**

当前路由初步核对只确认 `/help`、`/mode`、`/artifacts`、`/diff`、`/exit` 在 Run 白名单中。实施时逐项读取 Run dispatch、状态和测试，确认语法、参数、前置状态与结果；`/switch`、`/inspect` 及调试键位只有在代码和测试均证明可达时才能进入正式文档。删除未实现命令，补齐已实现命令。

**Step 3: 补齐运行入口与状态**

说明 session/workspace 选择、plan control、approval、capability、new/reuse、开始角标和结束角标。

**Step 4: 补齐输入前缀和调试**

逐项核实 `@file`、`!bash`、`#memo` 和 F9/F10/F11/Shift+F5 是否真实可用，再记录输入限制、失败行为和退出路径。

**Step 5: 移除 TODO**

所有待完善标记必须被真实契约替换；未实现能力应明确写“当前不支持”，而不是写未来 TODO。

### Task 8：新增典型命令工作流

**Files:**
- Create: `docs/cli/4-7-common-workflows.md`
- Modify: `docs/usage/3-1-login-and-new.md`
- Modify: `docs/usage/3-2-design-agent.md`
- Modify: `docs/usage/3-5-validate-build-publish.md`

**Step 1: 定义任务模板**

每个任务都包含：起始角标、前置条件、步骤、每步命令、稳定预期结果、失败时链接、结束角标。

**Step 2: 编写首批工作流**

1. 在空目录初始化 full 项目；
2. 创建 Node 并加入 Workflow；
3. 创建并校验 Skill/Tool；
4. 添加 remote MCP 并连接；
5. 添加 local MCP 并连接；
6. 添加并预览 Knowledge；
7. 创建 Test 并运行失败用例；
8. 创建 versioned Workspace、snapshot、diff、revert；
9. validate → build → submit；
10. 从资源页进入 Workspace/IDE 后返回原页面；
11. 启动、切换和退出 Run。

**Step 3: 去除 Usage 章节中的重复参考**

第三章保留业务任务路径；参数全集链接到第四章。第四章工作流不重复解释资源字段，链接到 `docs/resources/`。

### Task 9：新增故障排查与错误码索引

**Files:**
- Create: `docs/cli/4-8-troubleshooting.md`
- Reference: `原型/devkit/commands/handlers.py`
- Reference: 相关测试中的稳定错误码

**Step 1: 写症状路由表**

至少覆盖：

- `trismind` 找不到或无法启动；
- 当前目录未初始化；
- 命令在当前页面不可用；
- 面板取消后仍像处于 pending；
- validate 失败；
- build 被 blocker 阻止；
- submit 未登录/离线/版本错误；
- workspace 模式不允许 snapshot/revert；
- IDE 找不到文件；
- MCP 配置、认证、discover、connect 失败；
- knowledge 路径越界或类型不支持；
- test 无用例或无失败记录；
- Run 无 session/workspace 或审批阻塞。

**Step 2: 建错误码索引**

格式固定为：

| 错误码或症状 | 出现位置 | 含义 | 恢复操作 |
|---|---|---|---|

只记录用户可见且稳定的错误码；内部临时字符串不作为公开契约。

**Step 3: 增加敏感与破坏性警告**

针对 `revert`、delete、凭据文件、MCP token 和 submit 明确写影响范围；不在示例中放真实凭据。

### Task 10：统一链接、站点与验收门

**Files:**
- Modify: `docs/STYLE.md`
- Modify: `docs/site/index.html`
- Modify: `docs/cli/*.md`
- Modify: `docs/usage/*.md`
- Modify: `docs/resources/*.md`
- Test: `原型/devkit/tests/test_cli_documentation_contract.py`

**Step 1: 更新 STYLE**

吸收以下规则：

- 教程、参考、交互和故障排查分层；
- 页面摘要与范围；
- 必填/可选参数符号；
- 命令行为契约字段；
- 任务教程模板；
- 症状路由表；
- 相关内容链接；
- 不手写测试数量和易过期状态。

同时修正 STYLE 中与当前项目级资源模型冲突的旧描述。

**Step 2: 检查全部本地链接和锚点**

新增测试解析 Markdown link，验证：

- 相对文件存在；
- 显式锚点能在目标文件找到对应标题；
- 没有指向已删除旧页面的链接；
- `docs/resources/` 与 `docs/cli/resources/` 的职责链接正确。

**Step 3: 更新教程站入口**

`docs/site/index.html` 只提供第四章的新导航和重点入口，不复制命令正文。若站点需要自动生成，另行规划生成器；本轮避免手工维护第二份命令全集。

**Step 4: 运行完整验收**

```bash
cd 原型
.venv/bin/python -m unittest \
  devkit.tests.test_cli_documentation_contract \
  devkit.tests.test_document_contract -q
.venv/bin/python -m compileall -q devkit
cd ..
git diff --check
```

Expected:

- 文档契约测试通过；
- 产品契约测试通过；
- Python 编译通过；
- 无 Markdown 链接错误；
- 无 TODO 占位；
- 无旧命令、旧页面角标或非 Run 斜杠命令；
- `git diff --check` 无格式错误。

**Step 5: 人工验收**

从一个不了解实现的读者视角完成以下任务：

1. 只依赖第四章找到 `init`；
2. 确认当前角标下哪些命令可用；
3. 找到 Workspace revert 的风险和恢复方式；
4. 从 Tool 找到 MCP 的完整 remote 流程；
5. 查到 `validate node.review` 与 Node 页 `validate` 的区别；
6. 查到 build blocker 的修复入口；
7. 根据错误码进入排查页；
8. 在不阅读源码的情况下知道每次 `exit` 回到哪里。

**Step 6: Commit（执行阶段按用户授权决定）**

```bash
git add docs 原型/devkit/tests/test_cli_documentation_contract.py
git commit -m "docs(cli): rebuild chapter four command guide"
```

## 六、验收标准

### 信息架构

- 新手、任务型读者和查表型读者各有明确入口。
- shell、非 Run 页面、Run 三类命令不混写。
- 教程不复制完整参数参考；参考页不承担冗长业务教程。
- 资源 schema 与资源页命令分开。

### 命令完整性

- 每个公开命令都有唯一 canonical 语法和详情入口。
- 每个参数、枚举、默认值和无参数行为均可查。
- 每个页面的命令表与真实路由一致。
- 每个复杂命令包含前置条件、状态变化、错误和恢复。
- 每个 `exit`、Esc 和取消行为都有明确返回目标。

### 可维护性

- `command-contract.yaml` 覆盖所有公开 surface。
- 自动测试阻止新增命令未写文档、删除命令仍留在文档、链接失效和斜杠规则回退。
- 测试数量、时间戳、演示状态等易变信息不手写进教程。
- 官方参考快照与 TrisMind 教程分开存放，参考更新不会覆盖产品文档。

## 七、范围控制

本轮文档重构不自动修改产品行为。审计中发现的实现缺陷单独记录为产品问题；只有命令实现和契约测试明确支持的行为才进入正式参考。

Run 层必须作为独立审计项处理。此前“非 Run”契约不能证明 Run 文档中的命令、调试键位或输入前缀已经实现。

不在文档或示例中加入真实账号、Basic Auth、MCP token、Cloudflare token 或 `deploy/state/credentials.env` 的内容。
