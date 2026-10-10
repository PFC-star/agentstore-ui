# Run 瀑布流开发者例程线稿：三入口、两模式、多级折叠

> **文档状态：当前方案（线稿）**
>
> 本文定义 DevKit `run` 期瀑布流的**开发者例程与界面线稿**，用于后续代码复现。它是 [Prompt Workflow 混合编排架构](./12_Prompt_Workflow混合编排架构_PPT示例.md) 运行语义在交互层的落地，视觉与键位规范以 [DevKit 产品交互设计](./devkit产品交互设计.md) §13（Run 期 Waterfall）为上位文档。
>
> **冲突处理**：运行语义（能编排什么、Context 怎么传、失败怎么恢复）以 doc 12 为准；界面表现（区块、网格、符号、键位）以 devkit 交互设计 §13 为准；本文只补充「三入口 + 两模式 + 多级折叠钻取」的具体线稿。凡本文与 doc 12 §14.5 关于 node 单跑的旧描述冲突处，**以本文为准**（见 §6 明确标注）。

本文所有线稿采用交互设计 §13 v0.4 视觉语言：近黑底、单色高亮、**仅 8 个状态符号**（`✓ ✗ ⏸ ▸ ▾ ⚠ ⏳ 🔒`），工具类型用文字前缀（`tool` / `mcp` / `skill` / `auth` / `tdc` / `hook`），不使用旧 P05 原型的暗紫渐变与 emoji。

---

## 1. 先说结论

### 1.1 一句话

> 开发者在**三个层级**（Agent / Workflow / Node）都用同一个 `run` 命令进入运行；运行界面是**一棵可逐级折叠钻取的瀑布流**；两种运行模式（自动协作 auto / 专项处理 specialized）复用同一套 op 渲染，只在**顶层分组**和**是否可调试**上不同。

### 1.2 三条总规则

1. **命令统一**：在任意层级敲 `run` 进入运行。不带 prompt 进 setup，带 prompt 或参数则跳过对应选择。
2. **模式只在角标标识**：`run:<session> · auto ▸` 或 `run:<session> · <workflow名> ▸` 或 `node-run:<node英文名> ▸`。其余看板（Topbar、Todo、Statusbar）**一律不标模式**。
3. **主干只有 node → op 两级**；自动协作在「一个 todo 拆成多个 node/裸 op」时才多一层 step 分组，专项处理的 step 就是 workflow 定义的固定步骤。

### 1.3 层级模型（核心）

三种入口/模式的树形，从上到下：

```text
自动协作 (auto)                专项处理 (specialized)          Node 单跑
─────────────────             ──────────────────────         ──────────────
step（中文，todo 名）           step（中文步骤 · node英文名）    node（英文名 · tmp）
  ├─ ·op（主Agent裸op）          └─ op                          └─ op
  └─ node（英文名）
       └─ op
```

关键差异：

| 维度 | 自动协作 auto | 专项处理 specialized | Node 单跑 |
|---|---|---|---|
| 顶层 | step / todo 名（**全中文**，与底部 Todo 1:1） | step（**中文步骤名 · node英文名**，workflow 文件给出） | node（**英文名**，无上层 step） |
| 中间层 | node（英文名，可有多个）+ 主Agent 裸 op | 无（step 下直接挂 op） | 无 |
| 底层 | op | op | op |
| workflow 名 | 不适用，角标显 `· auto` | **不进树**，只在角标显 `· <workflow名>` | 不适用 |
| 是否有 Plan | 有（首轮生成、可对话改、冻结） | 无（首轮直接固定 Todo） | 无 |
| 是否可调试 | 否 | **是**（Step debug / 重跑） | 否（只一个 node） |
| 多轮交互 | 有（turn N 标记） | 有（turn N 标记） | 有（**无 turn 标记**，直接敲 prompt 继续） |
| session | 选择或复用 | 选择或复用 | **无**（ephemeral，跑完即删） |
| workspace | 选择或复用 | 选择或复用 | 选择或复用 |
| 产物 | 正式 artifact 版本 + 发布别名 | 正式 artifact 版本 + 发布别名 | **temporary**，不发布正式别名 |

### 1.4 为什么 auto 只在必要时才有 step 层

自动协作的 node 是主 Agent **自由组合**的，一个 todo（用户可见的中文步骤）背后可能是：

- **一个 node**：此时 step 与 node 合并成一行，顶层只显中文 todo 名，展开后才露出英文 node 名。
- **多个 node + 主 Agent 裸 op**：此时 step 作为分组层保留，其下按**时间戳交错**排列各 node 块（有缩进）和主 Agent 裸 op（前缀点 `·`，缩进浅一级）。

这样避免了「伪 workflow 层」——auto 里那个上层名字本质是主 Agent 的意图分组（step / todo），不是真正的 workflow。

### 1.5 三入口速览

| 入口 | 进入命令 | 模式 | 可切模式 | 可调试 | 详见 |
|---|---|---|---|---|---|
| **Agent 层** | `run`（对象页） | auto（默认），`Shift+Tab` 切专项 | ✓ | 切专项后可 | §4（auto）/ §5（专项） |
| **Workflow 层** | `run`（对象页） | 专项（固定为该 workflow） | ✗ | ✓ | §5 |
| **Node 层** | `run`（对象页） | 单 node | ✗ | ✗ | §6 |

### 1.6 触发词 → 瀑布流路由表（原型演示用）

本文全篇是**一个连贯示例**：同一套输入材料、同一条 session 主线、artifact 版本连续演进（见 §4–§7）。为方便代码原型按输入切换演示页面，下表把每个**触发 prompt**固定映射到一种瀑布流/交互面板。原型可据此路由，不必真跑模型。

> 触发词不是生产 API，只用于演示脚本稳定复现产品逻辑（对齐 devkit 交互设计 §13.4 的触发词约定）。

| # | 触发 prompt（首轮或追加） | 入口 / 模式 | 触发的瀑布流 / 面板 | 详见 |
|---|---|---|---|---|
| D1 | `做一份 12 页东京—京都企业客户提案` | Agent · auto | 需求收集问卷 → Plan → 全链执行 | §4 |
| D2 | （D1 问卷中提交）| Agent · auto | `Requirement ▸` 问卷（多题 / Tab / 单多选 / type anything） | §4.1 |
| D3 | （D1 Plan 面板）`Other information` | Agent · auto | `Plan ▸` 对话修改 → 新 revision | §4.2 |
| D4 | （执行到网络步）| Agent · auto | `Approval ▸`（web.read 拦截） | §4.4 |
| D5 | （执行到大纲步）| Agent · auto | `Confirm ▸`（产物版本确认 v1→v2） | §4.5 |
| D6 | （执行到发布步）| Agent · auto | `Approval ▸`（content.publish 发布别名） | §4.6 |
| D7 | `第 9 页改成客户联合工作坊` | Agent · auto 追加 | 多轮 `turn 2` + 安全取消 + Revision | §7.4 |
| D8 | `render 第 7、10 页排版溢出` | Agent · auto | 工具 partial + `agent.failed` → `Todo diff ▸` 恢复 | §7 |
| D9 | `优化第 4 页，减少文字，突出东京团队` | Workflow · 专项 | `Execution control ▸` → 固定链 | §5 |
| D10 | （D9 启动档）`Step debug` | Workflow · 专项 | `Step debug ▸` 单步 / 重跑 | §5.4–5.5 |
| D11 | `顺便新增一页费用说明` | Workflow · 专项 运行中 | `✗ scope_change.blocked` 范围锁定 | §5.7 |
| D12 | `Shift+Tab` | Agent 运行中 | 角标循环预览切模式（Enter 落地） | §2.4 |
| D13 | `单独生成 12 页大纲` | Node · 单跑 | node→op 两级、无 step / turn / 调试 | §6 |

原型实现建议：把「触发 prompt」做成可点击的 demo 按钮或输入补全项，命中即渲染对应 §节 的瀑布流帧。


---

## 2. 三入口命令与模式切换

### 2.1 入口总表

| 入口 | 所在层级 | 进入命令 | Setup 选择项 | 首轮模式 | 角标 |
|---|---|---|---|---|---|
| **入口 1** | Agent 对象页 | `run` | workspace + session | auto | `run:sess_023 · auto ▸` |
| **入口 2** | Workflow 对象页 | `run` | workspace + session | 该 workflow（专项） | `run:sess_031 · single_slide_optimize ▸` |
| **入口 3** | Node 对象页 | `run` | **仅 workspace** | 单 node | `node-run:create_deck_proposal ▸` |

> 入口 1 通过 `Shift+Tab` 切到专项后，与入口 2 的运行界面**完全一致**，只是角标从 `· auto` 变为 `· <workflow名>`。因此 §5 的专项线稿对入口 1b 与入口 2 通用。

### 2.2 命令语法

```text
run                         进入 setup：按层级弹选择器（见 §2.3）
run "<prompt>"              带首轮 prompt；session/workspace 沿用上一层配置，不弹选择器
run choose                  强制进入选择器（即使有上次配置也重新选）
run choose "<prompt>"       强制选择 + 带首轮 prompt
run --session <id>          直指 session（Agent/Workflow 层）
run --workspace <id>        直指 workspace（三层通用）
run --session <id> --workspace <id> "<prompt>"   全参数直达，零选择器
```

**默认复用规则**（关键，替代旧的 `--last`）：

- **不加参数 = 默认沿用上一层配置**。Agent/Workflow 层沿用上次的 workspace + session；Node 层沿用上次的 workspace。
- **加 `choose` 才进入选择界面**。这是唯一强制重选的入口。
- 首次运行（无上次配置可沿用）时，`run` 等价于 `run choose`，自动进入选择器。

### 2.3 Setup 选择流程（按层级差异）

**Agent 层 / Workflow 层**（选 workspace + session）：

```text
market-research-agent ▸ run choose

  Session picker ▸
    ● New session
    ○ sess_018   上次的东京提案审核
    ↑↓/jk move · Enter continue · Esc cancel

  Workspace picker ▸
    ● New versioned workspace
    ○ ws_021   readonly  imported-client-files
    ↑↓/jk move · Enter continue · Esc cancel

[10:00:12] ✓ session.started
           session     sess_023
           workspace   ws_023 versioned
           reuse       (from run choose)
           waiting     输入 prompt 启动瀑布流

run:sess_023 · auto ▸ _
```

**Node 层**（仅选 workspace，无 session）：

```text
create_deck_proposal ▸ run choose

  Workspace picker ▸
    ● New workspace
    ○ ws_030   versioned
    ↑↓/jk move · Enter continue · Esc cancel

[10:00:05] ✓ node_run.ready
           node        create_deck_proposal
           workspace   ws_030
           session     none (ephemeral, 跑完即删)
           waiting     输入 prompt 启动瀑布流

node-run:create_deck_proposal ▸ _
```

> Node 层没有 session 选择器：单 node 运行是一次性隔离试跑，无持久 session；结束即销毁。详见 §6。

### 2.4 Shift+Tab 循环预览切换（仅 Agent 层入口 1，doc 14 H1）

`Shift+Tab` 在 Agent 层 run 内**循环预览**模式：`auto → workflow_a → workflow_b → … → auto`。候选 workflow = 所有 `specialized.enabled: true` 的 workflow（demo 项目退化到内置列表）。

**可切时机**：任意交互轮次之间的**安全边界**（无 agent / tool 正在执行、无面板等待）。

**交互模型 = 循环预览，不立即执行**：

- 每按一次 `Shift+Tab`，Inputbar 角标只**预览**显示下一个目标（带 `?` 后缀表示尚未落地），`run_structure` 不变。
- 连续按可绕圈：`auto? → deck_production? → … → auto? → deck_production? …`。
- `Enter` 确认当前预览目标（去掉 `?`，正式切换）；`Esc` 取消回到原模式；**直接打字**也会先确认预览再把字符送入输入。

```text
run:sess_023 · auto ▸                        ← 起始
（Shift+Tab）run:sess_023 · deck_production? ▸           ← 预览，未执行
（Shift+Tab）run:sess_023 · single_slide_optimize? ▸
（Shift+Tab）run:sess_023 · auto? ▸                      ← 循环回 auto
（Enter）    run:sess_023 · single_slide_optimize ▸      ← 落地，✓ mode.switched
```

- **session 延续**：切换只换角标模式段，**保留当前 session 与 workspace**（对齐 doc 12 §2.3）。
- 落地后落一条 `✓ mode.switched`（from / to / session / next）。

---

## 3. 界面布局、渲染网格与键位

### 3.1 四个固定区（全宽单列，Todo 沉底）

```text
┌ Topbar ───────────────────────────────────────────────────────────────┐
│ market-research-agent · sess_023 · ws_030:v · Online · ctx 41% · $0.18 │
├ Waterfall（flex，占据剩余全部高度，整宽单列）─────────────────────────────┤
│   ⏸  需求收集                                              → Requirement │
│   ✓  准备客户资料                                          25s          │
│   ▸  构建并审核 PPT                                        running       │
│   ○  确认并发布交付                                                     │
│   （展开/等待/交互面板均在 Inputbar 上方保留区渲染，不挤占本区结构）        │
├ Todo strip（固定，沉底，紧凑纵向 mini-list）──────────────────────────────┤
│   ✓ 准备客户资料          25s                                           │
│   ✓ 生成提案方案          93s                                           │
│   ▸ 构建并审核 PPT        running                                       │
│   ○ 确认并发布交付                                                      │
├ Inputbar ──────────────────────────────────────────────────────────────┤
│ run:sess_023 · auto ▸ _                                                 │
└─────────────────────────────────────────────────────────────────────────┘
```

| 区 | 内容 | 备注 |
|---|---|---|
| **Topbar** | 项目 · session · workspace · 在线 · ctx% · cost | 不含模式字段（模式只在角标） |
| **Waterfall** | 主瀑布流树，占剩余全部高度 | 独占整宽，**不再与 Todo 分栏** |
| **Todo strip** | 紧凑纵向 mini-list，每步一行 + DUR | 沉底固定；**Node 单跑时整条隐藏**（无 step） |
| **Inputbar** | 角标（含模式段）+ 输入 + 内联补全 | 命令执行中变 `⏳`，可 Ctrl+C；INSERT/NORMAL 模式色在此行体现 |

> 不设独立 Run Statusbar：模式（INSERT 绿 / NORMAL 蓝）、run/session、ctx%/cost 已分布在 Topbar 与 Inputbar，无需再占一行。
>
> 交互面板（`Approval ▸` / `Requirement ▸` / `Confirm ▸` / `Choice ▸` / `Input ▸` / `Editor ▸` / `Plan ▸` / `Todo diff ▸` / `Execution control ▸` / `Step debug ▸`）统一渲染在 **Inputbar 上方的底部保留区**，只压缩 Waterfall 高度，不移动 Topbar / Todo strip / Inputbar。详见 §8。

### 3.2 渲染网格（4 段，无时间列）

每个节点一行，四段对齐：

```text
SYM   NAME…………………………………………………………  META………………………………  DUR
```

| 段 | 内容 | 规则 |
|---|---|---|
| **SYM** | 状态符号 | 8 符号之一；缩进量 = 树层级 |
| **NAME** | 节点名 | step=中文；node=英文名；op=`工具类型.动作`（如 `tool.web_search`） |
| **DUR** | 耗时 / 运行态 | 右对齐；完成显 `46ms`/`25s`，进行中显 `running`，未开始留空 |

**折叠态只有三段 `SYM｜NAME｜DUR`，不显示任何参数**。参数、请求/响应、hook、诊断等结构化内容一律只在**展开态**出现（`Enter`/`o` 展开后逐 section 显示）。唯一例外是**等待行**追加一个 `→ 面板名` 去向（如 `→ Approval`），和**失败行**折叠态默认挂一行 `└─ fix_hint`。

- **不显示 op 级时间戳**，也不显示 step 起始时间戳。需要精确时间戳时按 `T` 打开 trace 查看。
- 长 NAME 在窄终端截断（尾部 `…`），完整名在展开态或 trace 中可见。

### 3.3 缩进 = 层级 + 裸 op 前缀点

主干**用缩进表达层级**，不画框线。折叠态示例（右侧只有耗时，无参数）：

```text
▾  生成提案方案                                                   93s
   ·✓  tool.file_reader                                          120ms
   ▸   create_deck_proposal                                      92s
```

- **裸 op**（主 Agent 亲自跑，不属于任何子 Agent）：加前缀点 `·`，缩进比 node 浅一级，直接挂在 step 下。
- **node 内 op**：缩进比 node 深一级。
- 裸 op 与 node 块在同一 step 下**按时间戳交错**排列（反映真实执行顺序），靠「前缀点 + 缩进差」区分归属。

### 3.4 瀑布流元素统一说明表

> 下文所有例程线稿**不再逐行行内注释**，元素含义一律查此表。

| 元素 | 出现位置 | 含义 |
|---|---|---|
| `✓` | SYM | 成功 |
| `✗` | SYM | 失败（折叠态默认挂一行 `└─ fix_hint`） |
| `⏸` | SYM | 等待用户输入，NAME 右侧带 `→ 面板名` |
| `▸` | SYM | 进行中 / 可展开（折叠态） |
| `▾` | SYM | 已展开 |
| `⚠` | SYM | 警告（未失败但需注意，如 tool partial） |
| `⏳` | SYM | 长时阻塞中（>2s） |
| `🔒` | SYM | 权限拦截，需 approval |
| `○` | SYM | 未开始（Todo / 后续 step） |
| `·`（前缀点） | op 行首 | 主 Agent 裸 op（不属于任何子 node），缩进浅一级 |
| 缩进 | 行首 | 层级：step → node → op → section，每深一级多一层缩进 |
| 中文名 | NAME | step / todo 名（auto 顶层全中文；专项为「中文步骤 · node英文名」） |
| 英文名 | NAME | node 名（如 `create_deck_proposal`），auto 里展开 node 后才露 |
| `工具类型.动作` | NAME（op） | op 名，工具类型前缀：`tool` / `mcp` / `skill` / `auth` / `tdc` / `hook` / `prompt_rendered` / `artifact` / `final_response` / `user.ask` / `approval` |
| `→ 面板名` | 等待行右侧 | 该等待去向哪个交互面板（`→ Approval`/`→ Requirement`/`→ Confirm`/`→ Choice`/`→ Input`/`→ Editor`/`→ Plan`/`→ Todo diff`） |
| DUR | 行尾 | 耗时（完成）/ `running`（进行中）/ 空（未开始） |
| `└─ …` | 失败/警告行下 | 折叠态挂的一行诊断或 fix_hint |
| `▾ …@vN` | 展开 section | artifact 版本引用（不可变具体版本） |
| 置灰划线 | 整行 | auto 失败恢复中被 supersede 的历史步（见 §7） |

### 3.5 折叠与钻取键位

**默认展开深度 = step 层**。三条自动展开例外：运行中的 step 展到当前 op；出错的 step 展到错误 op 并红框高亮；等待中的 step（`⏸`）展开并弹出对应面板。

```text
移动     j/k 上下 · gg/G 顶底 · Ctrl+D/U 半屏
展开     Enter/o 展一层 · c/Esc 折一层 · za 递归展/折子树
折叠深度 1 顶层 · 2 node · 3 op …（数字键=整树压/展到该层，逐步深入主控制）
跳转     E/Shift+E 下/上一个错误 · W 下一个警告 · T 打开 trace 并按光标层级定位
搜索     /pattern · n/N 下/上一个匹配 · Tab 切 section
```

> 配合用：先按 `1-3` 把整树压到某层做总览，再对可疑分支 `za` 展开细看，`T` 直接跳 trace 对应位置。

---

## 4. 入口 1a：Agent 层 · 自动协作（auto）完整线稿

以 doc 12 的旅游 PPT 为例：为 30 人企业团做 6 天东京—京都 12 页提案。这条链天然覆盖：需求收集、Plan 确认（含对话修改）、主 Agent 裸 op、多 node、approval 拦截（网络 + 发布）、产物版本确认、artifact 版本演进。


### 4.1 进入与需求收集（问卷式）

```text
market-research-agent ▸ run choose

  Session picker ▸    ● New session
  Workspace picker ▸  ○ ws_030  versioned

[10:00:12] ✓ session.started   session=sess_023  workspace=ws_030 versioned

run:sess_023 · auto ▸ 做一份 12 页东京—京都企业客户提案            (触发 D1)
```

进入 setup、选好 session/workspace 后角标变为 `run:sess_023 · auto ▸`，首轮 prompt 为普通文本。

主 Agent 读 registry、选候选 node、语义合并 Requirements 后发现缺关键信息，先进入需求收集。**树里只留一行钩子**：

```text
⏸  需求收集                                                → Requirement
```

底部保留区弹 `Requirement ▸` 问卷（触发 D2）。问卷由主 Agent 依 Markdown Requirements 临时生成：**同屏多题，`Tab`/`Shift+Tab` 切换题目**，每题为单选或多选，每题末尾固定有一个 `＋ type anything` 开放输入项：

```text
Requirement ▸ 补充旅游提案信息                              Tab 切题 · 1/3
┌──────────────────────────────────────────────────────────────┐
│ Q1  出行日期？                                   [单选]        │
│   ○ 2026-10 上旬      ○ 2026-10 下旬                          │
│   ○ 2026-11           ＋ type anything ______________         │
│                                                              │
│ Q2  受众侧重？（可多选）                          [多选]        │
│   ☑ 企业行政          ☐ 采购            ☑ 管理层             │
│   ＋ type anything ______________                            │
│                                                              │
│ Q3  是否核验当前交通与安全信息？                  [单选]        │
│   ● 需要，联网核验    ○ 不需要，用现有材料                    │
│   ＋ type anything ______________                            │
└──────────────────────────────────────────────────────────────┘
  Tab/Shift+Tab 切题 · ↑↓ 选项 · Space 选中 · Enter 该题写入 anything
  Submit 全部提交 · Esc 保持暂停
```

- **多题同屏**：主 Agent 一次把本轮缺的信息合并成一份问卷，尽量一轮问完（默认≤2 轮、硬上限 3 轮）。
- **单选 `○/●` / 多选 `☐/☑`**：由该题类型决定。
- **`＋ type anything`**：每题都可跳过给定选项，直接输入开放回答；选中它按 `Enter` 进入行内文本输入。
- 已能从 prompt / Context / Artifact 确认的项不重复问。

提交后，答案作为已确认会话事实追加 Context（后续 node 可读不可改），树里落一行：

```text
Requirement ▸ Submit
[10:00:28] ✓ requirement.collected
            Q1 出行日期   2026-10 下旬
            Q2 受众       企业行政 · 管理层
            Q3 联网核验   需要
            next          Plan ▸

✓  需求收集                                                6s
```

若提交后主 Agent 判断仍缺关键项，可在轮次上限内再弹一份更小的问卷，不重复已确认题。

### 4.2 Plan 生成与对话修改

需求齐后主 Agent 生成 Plan，`plan_control` 默认 locked（可对话补充、不可手改步骤）。树里一行钩子：

```text
⏸  plan_rev_002 待确认                                     → Plan
```

底部保留区弹 `Plan ▸`：

```text
Plan ▸ 东京—京都 12 页客户提案 · plan_rev_002
  1. 准备客户资料      prepare_trip_context
  2. 生成提案方案      create_deck_proposal
  3. 构建并审核 PPT    build_and_review_deck
  4. 确认并发布交付    deliver_deck
  budget 240k tok / $18 · outputs: editable PPTX · source register · review report
  Confirm and execute   Other information   Exit run
```

开发者用 `Other information` 对话补充（触发 D3，不改结构，只更新步骤约束），生成新 revision：

```text
Plan ▸ Other information
Input ▸ 第 7 页预算同时给人均和总额；第 10 页安全信息按出发前/在途/现场三类组织
[10:01:12] ✓ plan.feedback.received
            effect     plan_rev_002 -> plan_rev_003 · 结构未变，step 2/3 约束更新
            next       Plan ▸ Confirm and execute | Other information

Plan ▸ Confirm and execute
[10:01:20] ✓ plan.accepted
            revision   plan_rev_003 (frozen)
            file       .trismind/sessions/sess_023/plan.yaml
            next       Todo + Waterfall
```

确认后 Plan 冻结、折叠，主界面切 Todo + Waterfall。Plan 面板只在 auto 出现，专项无此步。

### 4.3 折叠态（默认深度 = step，顶层全中文）

```text
run:sess_023 · auto ▸

✓  需求收集                                                2.1s
✓  plan_rev_003 已确认
✓  准备客户资料                                            25s
▸  生成提案方案                                            running
○  构建并审核 PPT
○  确认并发布交付
```

底部 Todo strip 同步（中文，与顶层 1:1）：

```text
✓ 准备客户资料      25s
▸ 生成提案方案      running
○ 构建并审核 PPT
○ 确认并发布交付
```

这是一进 Waterfall 的默认视图：只见每个 step 的成败与耗时，右侧无任何参数。想深入某步按 `Enter`/`za`，想整体压/展按 `1-6`。

### 4.4 展开单-node 的 step

「准备客户资料」只对应一个 node。折叠态顶层显中文，`Enter` 展开后露出英文 node 名与其 op（含 approval 拦截）。**op 折叠态只有名称 + 耗时**：

```text
▾  准备客户资料                                            25s
   ▾  prepare_trip_context                                 25s
      ✓   prompt_rendered                                  46ms
      ✓   tool.file_reader                                 840ms
      ✓   tool.spreadsheet                                 660ms
      🔒  approval.required                                → Approval
      ✓   tool.web_search                                  4.7s
      ✓   final_response                                   ▾
```

再对单个 op 按 `Enter`（如 `tool.spreadsheet`）才显示其结构化参数：

```text
      ▾   tool.spreadsheet                                 660ms
          ├─ input        team-budget.xlsx@v1
          ├─ output       sheets=3 · cells_mapped=64 · currency=JPY
          └─ trace_ref    #event_04
```

approval 拦截时底部保留区弹面板（触发 D4）：

```text
Approval ▸
  action  tool.web_search · capability=web.read
  target  japan.travel / mlit.go.jp / anzen.mofa.go.jp
  state   no default selected
  ○ Allow once
  ○ Allow this tool for current session
  ○ Deny
  ○ Details
  ↑↓/jk move · Enter confirm · Esc keep run paused
```

三层折叠演示了「逐步深入」：step 折叠 → 展 node → 展单个 op 才见参数，右侧始终不堆砌。

### 4.5 展开多-node / 含裸 op 的 step

「生成提案方案」这个 todo 拆成：主 Agent 先裸调一次 file_reader 复核预算表，再交给 node。裸 op 带前缀点 `·`、缩进浅一级；node 深一级：

```text
▾  生成提案方案                                            93s
   ·✓  tool.file_reader                                    120ms
   ▾   create_deck_proposal                                92s
       ✓   prompt_rendered                                 46ms
       ✓   artifact.created                                outline@v1
       ⏸   user.ask                                        → Confirm
       ✓   artifact.created                                outline@v2
       ✓   user.ask                                        Accept
       ✓   final_response                                  ▾
```

产物确认时底部保留区弹版本绑定的 `Confirm ▸`（触发 D5）：

```text
Confirm ▸ 12 页提案大纲 · outline@v1
  1 客户与提案主题      7 预算结构与口径
  2 需求摘要            8 酒店与餐饮建议
  ...                  12 下一步与确认事项
  state   no default selected
  ○ Accept this version
  ○ Request changes
  ○ Cancel run
  Enter submit
```

选 `Request changes` 后进入 `Input ▸` 补充意见（如「第7页先总额后人均；第10页三栏」），node 内部产出 `outline@v2` 再次 `Confirm`，本轮为 round 2/2。第一行 `·✓ tool.file_reader` 是主 Agent 裸 op，其余带缩进的是 node `create_deck_proposal` 的内部 op；两者按真实时间戳交错。

### 4.6 交付发布（第二类 approval：content.publish）

```text
▾  确认并发布交付                                          12s
   ▾  deliver_deck                                         12s
      ✓   delivery.package                                 ▾
      ⏸   user.ask                                         → Confirm
      ✓   user.ask                                         Accept and publish
      🔒  approval.required                                → Approval
      ✓   alias.updated                                    final.pptx
      ✓   final_response                                   ▾
✓  run.completed                                           1m52s
```

发布是第二类 approval（`content.publish`，触发 D6）：用户先在 `Confirm ▸` 接受候选版本，再在 `Approval ▸` 批准更新交付别名，引擎才原子切换 `workspace/output/final.pptx → deck_candidate@v1`。run 完成后在流末落一行 `✓ run.completed`（不额外弹一次性状态栏）；Inputbar 恢复接受下一轮 prompt。

### 4.7 多轮追加 prompt

Plan 确认后仍可继续输入普通 prompt 作为下一轮，`▸ turn N` 标记，不重新强制展开整份 Plan：

```text
run:sess_023 · auto ▸ 把第 9 页晚宴改成客户联合工作坊

▸  turn 2
▸  生成提案方案（修订）                                    running
```

所有 turn 共享同一 session / workspace / plan_control；每轮是否再走 Plan 审阅由 plan_control 决定（locked/editable 再确认，none 直接执行）；运行中修改的取消与 revision 语义见 §7。

---

## 5. 入口 2 / 入口 1b：专项处理（specialized）完整线稿

> **承接 §4**：§4 的 auto run 交付了首版 `deck_candidate@v1`；开发者后续又跑了两轮微调，当前工作区里最新是 `deck_candidate@v3`。本节演示：单独优化这份 deck 的第 4 页——正是「已有成品、只想定向改一页」的专项场景。

专项处理 = 执行一个固定 workflow。入口 2（Workflow 对象页 `run`）与入口 1b（Agent 层 `Shift+Tab` 切到该 workflow）**运行界面完全一致**，本节通用。主线用 doc 12 的 `single_slide_optimize`（优化指定 PPT 页面）；§5.6 的工具报错片段用同一套 `build_and_review_deck` node 演示，与 §7 的 auto 失败恢复形成对照。

### 5.1 进入与执行档选择

```text
single_slide_optimize ▸ run choose

  Session picker ▸    ● New session
  Workspace picker ▸  ○ ws_030  versioned            (沿用 §4 的工作区)

[11:00:12] ✓ session.started   session=sess_031  workspace=ws_030 versioned
           workflow   single_slide_optimize@1.0.0   (名进角标，不进树)

run:sess_031 · single_slide_optimize ▸ 优化第 4 页，减少文字，突出东京团队体验，其它页不变   (触发 D9)
```

首轮无 Plan，直接固定 Todo。启动前弹执行档（底部保留区）：

```text
Execution control ▸ single_slide_optimize                (触发 D9 后)
  ○ Continuous    串行执行到完成 / 失败 / 取消 / 等待
  ● Step debug    每个 step 开始前暂停
  Enter start · Esc cancel
```

### 5.2 折叠态（workflow 名在角标；step = 中文步骤 · node英文名）

```text
run:sess_031 · single_slide_optimize ▸

✓  优化指定页面 · optimize_target_slides
▸  重建并审核 PPT · build_and_review_deck                  running
○  交付验收 · deliver_deck
```

专项折叠态同样只有 `SYM｜NAME｜DUR`：顶层是 workflow 定义的固定 step，NAME 为「中文步骤名 · node英文名」（workflow 文件 `steps[].name` + `agent_ref`）。workflow 名只在角标 `· single_slide_optimize`，不进树。专项**无 Attempt / 重跑历史徽标**——重跑直接删旧（§5.5），树永远只显示当前一次结果。

### 5.3 展开一个 step（按需收集启动信息）

专项模式下，执行 node 读自身 `requirements.md`，缺信息时按需调用交互 Tool（不是主 Agent 语义合并）。展开后 op 折叠态仍只有名称 + 状态：

```text
▾  优化指定页面 · optimize_target_slides                  30s
   ✓   requirements.assessed                             ▾
   ⏸   user.ask                                          → Requirement
   ✓   tool.extract_slide                                660ms
   ✓   final_response                                    ▾
```

底部保留区弹 `Requirement ▸` 问卷（来源为该 node 的 requirements，与 §4.1 同一问卷组件，通常题量更少）：

```text
Requirement ▸ 优化指定 PPT 页面                            Tab 切题 · 1/1
┌──────────────────────────────────────────────────────────────┐
│ 已从 prompt 解析（read-only）：                               │
│   目标页 slide_04 · 目标 减字+突出东京团队 · 保持其它页 true   │
│                                                              │
│ Q1  作为优化基准的 PPTX 版本？                    [单选]        │
│   ● deck_candidate@v3   ○ deck_candidate@v2                  │
│   ＋ type anything ______________                            │
└──────────────────────────────────────────────────────────────┘
  source agents/optimize_target_slides/prompts/requirements.md
  Submit · Esc 保持暂停

Requirement ▸ Submit
[11:00:42] ✓ requirement.collected
            Q1 基准   deck_candidate@v3
            target    current node invocation only
            next      resume step
```

对比 §4.1：auto 由主 Agent 语义合并候选 Requirements 后统一出问卷；专项由**当前执行 node** 自己按需弹问卷，二者复用同一个 `Requirement ▸` 组件（多题 / Tab / 单多选 / type anything）。

### 5.4 Step debug 面板与单步执行

`Continuous` 档串行跑到完成/失败/取消/等待。`Step debug` 档在每个 step 开始前暂停，底部保留区弹面板（面板动作，非 slash 命令）：

```text
Step debug ▸ 2/3 重建并审核 PPT                            (触发 D10)
  ● Continue step        执行这一步
  ○ Run to end           一路跑到底
  ○ Re-run current step  重跑当前步（删旧结果，见 §5.5）
  ○ Stop invocation      终止本次专项运行
  Enter select · Esc keep paused
```

- **Continue step**：执行当前 step，完成后停在下一个 step 前。
- **Run to end**：切换为连续执行，跑到完成/失败/等待。
- **不提供 Skip**：不能跳过某步。
- **下游已开跑不能回头**：某 step 一旦开始，不能再重跑其上游 step。

调试是专项独有能力（auto 无 Step debug，node 单跑无调试）。

### 5.5 重跑（Re-run，删旧无痕）

`Re-run current step` 从「当前 step 执行前冻结的 Context」重新创建一次执行，**旧结果直接删除**：瀑布流不显示历史，不保留 Attempt 徽标，trace 中旧记录一并删除（本方案取无痕，见 §9）：

```text
✓  重建并审核 PPT · build_and_review_deck                  16s
   ▾  tool.render_deck                                    16s
   ✓   final_response                                     ▾
```

重跑后该 step 就是一次全新的干净结果，看不出曾重跑过。若开发者改了 node 或 workflow 源文件，必须退出当前 invocation，在对应对象页 `validate` + `sync` 后，再新建 `Continuous` invocation 做整链回归（对齐 doc 12 §14.9）。

### 5.6 工具报错：partial + hook

`build_and_review_deck` 这个 node 内部批量渲染时可能部分页失败（专项与 auto 复用同一 node，故报错形态一致；差别只在失败后的处理，见 §5.7 vs §7）。折叠态 step 级只见警告符 + 一行 fix 提示：

```text
▾  构建并审核 PPT · build_and_review_deck                  ⚠
   ▸  tool.render_deck                                    ⚠ partial
   ✗  agent.failed                                        max_turns
      └─ retained render_diagnostics@v2 · recovery_page_set@v2
```

展开 `tool.render_deck` op，才显示 partial 明细与 hook 生命周期：

```text
   ▾  tool.render_deck                                    ⚠ partial
      ├─ hook.PreToolUse    validate_input.py   ✓ page_count=12
      ├─ tool.result        status=partial · success=10 · failed=[7,10]
      │  └─ candidate=null · 10 successful page artifacts (each immutable)
      └─ hook.PostToolUse   ⚠ slide_07 labels overflow · slide_10 card overflow
```

hook 结果收进 op 内，折叠时不出现。`tool.result status=partial` 触发 `PostToolUse`（Tool 正常返回结构化 partial）；只有 Tool 抛错/中断/无法形成 contract 响应才触发 `PostToolUseFailure`。node 在自身循环内决定修复、重调或返回失败说明。

### 5.7 专项失败即结束 + 范围锁定

任一 node `failed`，当前 Workflow Invocation 立即结束，不访问后续 step，也不自动加修复 node、不生成 Plan Revision（这是专项与 auto 的关键差异）：

```text
✗  agent.failed          build_and_review_deck · max_turns, DoD unmet
   └─ 专项 invocation 结束 · 后续 step 不执行 · 保留诊断与临时 artifact
```

运行中试图改范围（如「顺便加一页」），直接拒绝并给出去向：

```text
run:sess_031 · single_slide_optimize ▸ 顺便新增一页费用说明，放到最后   (触发 D11)

✗  scope_change.blocked
   reason    固定 workflow 不改变页数或步骤顺序
   fix       继续 / 停止本次 invocation，或完成后排队给主 Agent
```

固定链在 invocation 存续期间锁定范围；新增页这类超出冻结入参与步骤的请求，只能排队到完成后交主 Agent。

### 5.8 完成与 handoff

Workflow 完成后，引擎把运行摘要和 artifact 引用交回主 Agent，保留 session 与 workspace。第二轮起普通文本由主 Agent 接管，不重放 workflow、不续聊末步 node：

```text
✓  workflow.completed    single_slide_optimize@1.0.0
   artifacts deck_candidate@v4 · review_report@v4
   handoff   main Agent for subsequent turns

run:sess_031 · single_slide_optimize ▸ 再增加一页费用说明，并告诉我需要哪些补充数据
▸  turn 2
   handler   main_agent
```

第二轮 `turn 2` 由主 Agent 处理（不再显 workflow 步骤），它带着 workflow 摘要与 artifact 引用作为 Context，自行决定回答、进入自动规划或启动另一 workflow。

---

## 6. 入口 3：Node 层单跑完整线稿

> **本节明确覆盖 doc 12 §14.5 的旧描述**：doc 12 原写 node 隔离跑用默认 `tmp`、无 workspace picker、`run "<prompt>"` 一次性不能追加。本方案改为：**可选 workspace、可多次交互**（但无 session、无 turn 标记、无调试）。以本节为准。

Node 单跑是把 auto / 专项里某个 node 抽出来独立试跑，用于隔离验证该 node 的 Prompt / Tool / Hook / DoD / 最终响应。**承接前文**：§4 的 `create_deck_proposal` 是整链的一环，开发者若只想反复打磨这个「出大纲」node，不必每次跑全链，直接在它的对象页 `run` 单跑即可。

### 6.1 进入（仅选 workspace，无 session）

```text
create_deck_proposal ▸ run choose

  Workspace picker ▸  ○ ws_030  versioned

[10:00:05] ✓ node_run.ready
           node      create_deck_proposal
           workspace ws_030
           session   none (ephemeral, 跑完即删)

node-run:create_deck_proposal ▸ 单独生成 12 页大纲；把这段文本当作主 Agent 传入的累积 Context   (触发 D13)
```

- **无 session**：ephemeral，运行结束即销毁；不进 session 列表，不可 resume。
- **上游 Context 靠 prompt 喂**：node 独立跑没有上游 step，开发者在首轮 prompt 里手打模拟「主 Agent 传入的记忆 / workflow 入参 / 前序摘要」。
- **底部 Todo strip 整条隐藏**（无 step，无计划）。

### 6.2 瀑布流（node → op 两级，无 step、无 turn、无调试）

```text
node-run:create_deck_proposal ▸

▾  create_deck_proposal · tmp
   ├─ initial prompt                                     模拟主 Agent 传入 Context
   ✓   prompt_rendered                                   46ms
   ✓   tool.file_reader                                  840ms
   ✓   artifact.created                                  outline@v1
   ⏸   user.ask                                          → Confirm
   ✓   user.ask                                          Accept
   ✓   final_response                                    ▾
```

node 即顶层，无上层 step 分组；折叠态同样只有名称 + 耗时。产物只登记为 **temporary artifact**，不发布正式别名（`workspace/output/*` 不切换）。执行中只能回答 node 主动发起的 `Approval ▸` / `Choice ▸` / `Confirm ▸` / `Requirement ▸`。首行 `initial prompt` 就是开发者手打的、模拟主 Agent 传入的累积 Context。

### 6.3 多次交互（直接敲 prompt，无 turn 标记）

想继续交互，直接在角标后输入 prompt——不分 turn、无 `▸ turn N` 标记，视觉上就是 node 继续产出新 op：

```text
node-run:create_deck_proposal ▸ 第 9 页改成客户联合工作坊
   ✓   final_response                                    outline@v3

node-run:create_deck_proposal ▸ 预算改成人均 + 总额两栏
   ✓   final_response                                    outline@v4
```

多次 prompt 之间，node 的累积 Context 像正常会话一样保留（同一 ephemeral 运行内）；产物持续产出 temporary 版本。想彻底重来 = 退出后重新 `run`（node 单跑不提供 Step debug / Re-run，无调试）。

---

## 7. 自动协作的失败恢复（Revision + supersedes）

> **本节是 §4 主线的一条分支**：把 §4 的 auto run 想象成「构建并审核 PPT」这一步撞上了 §5.6 那种 render 部分失败（触发 D8）。同样的工具报错，在专项里是 invocation 直接结束（§5.7），在 auto 里则由主 Agent 提议 Revision 恢复——这正是两种模式最关键的分野。

### 7.1 node 失败 → 停在失败步

```text
✓  准备客户资料                                            25s
✓  生成提案方案                                            93s
✗  构建并审核 PPT                                          failed
   └─ slide_10 仍不过布局检查 · retained render_diagnostics@v2
○  确认并发布交付
```

失败步折叠态照 §3.2 规则：`SYM｜NAME｜DUR(failed)` + 一行 `└─` fix/诊断。下游 step 留 `○` 未开始。底部 Todo strip 同步：

```text
✓ 准备客户资料      25s
✓ 生成提案方案      93s
✗ 构建并审核 PPT    failed
○ 确认并发布交付
```

### 7.2 主 Agent 提议 Revision（需确认）

主 Agent 读失败 invocation / 临时页 / 诊断，从注册 node 中选 `optimize_target_slides` 修复。主动建议必须等确认，树里一行钩子：

```text
⏸  todo.revision.proposed                                 → Todo diff
```

底部保留区弹 `Todo diff ▸`：

```text
Todo diff ▸ proposed recovery · plan_rev_003
  Frozen history
    ✓ 准备客户资料
    ✓ 生成提案方案
    ✗ 构建并审核 PPT
  Proposed suffix
    + 修复失败页面    optimize_target_slides
      input: recovery_page_set@v2 + render_diagnostics@v2 + slide_10
    + 重新构建并审核  build_and_review_deck
    + 确认并发布交付  deliver_deck
  state   no default selected
  ○ Confirm revision
  ○ Keep run stopped
  Enter submit
```

### 7.3 确认后：失败步置灰划线保留，追加恢复后缀

确认生成新执行 Revision。失败步不删，**置灰划线保留**在原位；新步通过 `supersedes` 明确替代，历史 Invocation Record 不改写为成功：

```text
✓  准备客户资料                                            25s
✓  生成提案方案                                            93s
✗̶ ̶构̶建̶并̶审̶核̶ ̶P̶P̶T̶                                          superseded
▸  修复失败页面 · optimize_target_slides                   running
○  重新构建并审核
○  确认并发布交付
```

底部 Todo strip 同步（失败步置灰划线 + 恢复后缀）：

```text
✓ 准备客户资料      25s
✓ 生成提案方案      93s
✗̶ ̶构̶建̶并̶审̶核̶ ̶P̶P̶T̶    superseded
▸ 修复失败页面      running
○ 重新构建并审核
○ 确认并发布交付
```

置灰划线是本文唯一的整行样式（见 §3.4 元素表），表示该步被 supersede、仅留档不计入 active Revision 完成状态。

### 7.4 运行中用户主动修改（取消 + Revision）

用户在 running 中输入普通 prompt 要求改动，主 Agent 在安全边界取消当前 node，生成新 Revision（用户主动修改可直接生成，无需再确认）：

```text
run:sess_023 · auto ▸ 第 9 页取消晚宴，改客户联合工作坊，省下预算留机动金   (触发 D7)

✓  prompt.appended
▸  cancellation.assessed
✓  agent.cancelled_safely
✗̶ ̶生̶成̶提̶案̶方̶案̶                                            superseded
▸  生成提案方案（修订） · create_deck_proposal             running
```

主 Agent 判断当前 node 可在模型回合边界安全取消（`tool_active=false`），保留已确认的 `outline@v2`、丢弃未提交的模型响应，然后用 `plan_rev_004` 的新步 supersede 被取消的旧步。若当前 node 正在执行不可中断的批量 Tool，主 Agent 必须等 Tool 返回并登记逐页结果，才能取消 node 和改后续 Todo（对齐 doc 12 §17）。

### 7.5 auto vs 专项 失败处理对照

| 维度 | 自动协作 auto | 专项处理 specialized |
|---|---|---|
| node 失败后 | 主 Agent 提议 Revision（需确认） | invocation 立即结束 |
| 是否自动加修复步 | 是（从注册 node 选，需确认） | 否 |
| 失败步展示 | **置灰划线保留** + supersedes 追加后缀 | 保留失败 op，无后缀 |
| 恢复机制 | Plan Revision | 需人工重新 run / 重跑 |
| 重跑 | 无（用 Revision 替代） | Step debug 的 Re-run（删旧无痕） |

---

## 8. 交互面板全集（底部保留区渲染）

所有等待用户输入的场景，**树里只留一行 `⏸ … → Xxx` 钩子**，真正的交互面板渲染在 **Inputbar 上方的底部保留区**。面板只压缩 Waterfall 高度，不移动 Topbar / Todo strip / Inputbar。普通 `run:<session> ▸` prompt 不承担面板应答。

### 8.1 面板类型与触发

| 树内钩子 | 面板 | 触发场景 | 应答方式 |
|---|---|---|---|
| `🔒 approval.required → Approval` | `Approval ▸` | 命中 `user_confirm` 的工具/网络/发布 | 选放行作用域或 Deny |
| `⏸ user.ask → Requirement` | `Requirement ▸` | 需求收集 / 按需补信息 | **问卷**：多题同屏、Tab 切题、单/多选、每题 type anything，Submit 一次提交 |
| `⏸ user.ask → Confirm` | `Confirm ▸` | 产物版本确认 / 破坏性操作确认 | Accept / Request changes / Cancel |
| `⏸ user.ask → Choice` | `Choice ▸` | 单选（如输出格式） | 选一项 |
| `⏸ user.ask → Input` | `Input ▸` | 短文本（如版本号，带格式校验） | 输入文本 |
| `⏸ user.ask → Editor` | `Editor ▸` | 多行内容（如 release note） | `$EDITOR` 编辑保存 |
| `⏸ plan_rev_xxx 待确认 → Plan` | `Plan ▸` | auto 计划确认（locked/editable） | Confirm / Other information / Exit |
| `⏸ todo.revision.proposed → Todo diff` | `Todo diff ▸` | auto 失败恢复主动建议 | Confirm revision / Keep stopped |
| `○ Execution control` | `Execution control ▸` | 专项启动前选执行档 | Continuous / Step debug |
| `⏸ (step 前暂停) → Step debug` | `Step debug ▸` | 专项 Step debug 每步前 | Continue / Run to end / Re-run / Stop |
| Inputbar 角标 `· <target>?` | 无面板 | Shift+Tab 循环预览切模式 | Enter 落地 · Esc 取消 |

### 8.2 面板通用规范

- **无默认预选**：批准、破坏性确认、模式切换等关键决策不预选任何项（`no preselection`），防误触。
- **敏感值脱敏**：token / secret / 鉴权 URL 永远 `<redacted>`；Approval 的 `Details` 展开也不还原。
- **中断**：`Esc` 取消当前输入回到 INSERT（不中断 run）；`Ctrl+C` 中断整个 run。
- **带超时的输入**（可选）：如 `Confirm ▸ timeout 30s default=No`，超时用默认值并记 `answer=no (timeout)`。
- **校验失败**：如 `Input ▸` 格式不符，就地报错 + 重新等待，不进树、不推进 op。

### 8.3 Approval 作用域（沿用 §13.1A）

| 选项 | 作用域 | 下次同类动作 |
|---|---|---|
| Allow once | once | 仍拦截 |
| Allow this tool for current session | tool@session | 同工具不再拦截 |
| Allow this target for current session | target@session | 同目标不再拦截 |
| Deny | — | 该 op 记 `✗`，run 降级继续 |
| Esc | — | 暂停 run，不记决策 |

- 作用域**不跨 session**：切 session / 新 run 后自动放行失效。
- **高危操作**（删除/支付/代用户身份）强制单次确认，不显示会话级放行。
- 每次决策生成 `approval.resolved` 审计事件写入 trace（含 policy_ref / rule_matched / payload_summary / user_choice / scope / history / trace_ref）。

---

## 9. Trace 与错误定位

### 9.1 Trace = 瀑布流的持久化（带层级）

一次 run 只有一个 trace 文件（`.trismind/runs/<run_id>/trace.jsonl` 或 session 内 `.trismind/sessions/<session_id>/...`），它就是**这棵瀑布流树的完整持久化**，保留层级关系（step → node → op → section）。Waterfall 是 trace 的可折叠投影。

### 9.2 `T` 按光标层级定位

`T` 打开当前 run 的 trace，并**按光标所在层级自动定位**：

| 光标所在 | T 定位到 |
|---|---|
| step / node（顶层） | 该 step / node 的起始记录（含其下全部 op 区间） |
| op | 该 op 的具体记录（如 `#event_06`） |
| op 展开的 section | 该 section 对应字段 |

- Trace 不保存隐藏推理、secret、不必要的完整大文件内容。
- Waterfall 与 trace 都不展示原始隐藏推理。

### 9.3 重跑删旧 = trace 无痕

本方案取**无痕**：专项 Step debug 的 Re-run 删除旧结果时，trace 中旧记录一并删除，不保留 `superseded` 底账。瀑布流与 trace 始终只反映当前一次结果。

> ⚠️ **合规提示**：这与 doc 12 §7.3 / 项目 CLAUDE.md 的「Trace append-only 审计底账」原则存在张力。若后续合规要求不可篡改，需改为「瀑布流不显示旧结果，但 trace 留一条 `superseded` 底账（仅 `T` 可见）」。**此处按当前对齐结论取无痕，代码实现时请确认合规边界。**

### 9.4 错误定位键位

- `E` / `Shift+E`：下一个 / 上一个 `✗`。
- `W`：下一个 `⚠`。
- 跳转时相关 op 高亮（如失败的 mcp_call 高亮其上游未鉴权的 `mcp.add`）。
- 错误 op 折叠态默认带 fix_hint（`└─ CONNECTION_REQUIRED … → /tool mcp auth github`）；展开态给完整诊断 + related_ops + trace_ref。
- 错误链（因果关系）用 `caused by ↓` 串联。

---

## 10. 代码复现清单

### 10.1 组件拆解

| 组件 | 职责 | 关键状态 |
|---|---|---|
| `RunShell` | 五区布局容器、alternate screen、resize 重排 | mode(INSERT/NORMAL)、entry(agent/workflow/node) |
| `Topbar` | 项目/session/workspace/在线/ctx%/cost（**无模式段**） | 静态字段 + 延迟更新的 ctx%/cost |
| `Waterfall` | 瀑布流树、折叠状态、光标、渲染网格 | tree、cursor、foldDepth(1-6)、activeNode |
| `TodoStrip` | 沉底紧凑纵向 mini-list（node 单跑时隐藏） | todos[]（含 superseded 划线态） |
| `InteractionArea` | 底部保留区，渲染 11 种面板 | activePanel、panelPayload |
| `RunStatusbar` | 模式色 + run 状态 + 键位摘要 + 一次性闪烁 | modeColor、flashState |
| `Inputbar` | 角标（含模式段）+ 输入 + 补全 | prompt、mode-segment |

### 10.2 树节点数据结构（建议）

```jsonc
{
  "kind": "step | node | op",        // 三种层级
  "entry": "agent | workflow | node",// 决定顶层命名规则
  "mode": "auto | specialized",      // node 单跑无此字段
  "name_zh": "生成提案方案",          // step 用；auto 顶层全中文
  "name_en": "create_deck_proposal", // node 英文名
  "bare": false,                     // true = 主Agent裸op，渲染前缀点·、浅一级
  "sym": "✓|✗|⏸|▸|▾|⚠|⏳|🔒",
  "meta": "scope=agent layers=7",
  "dur": "46ms",
  "superseded": false,               // true = 置灰划线（auto 失败恢复）
  "wait": { "panel": "Approval|Requirement|Confirm|Choice|Input|Editor|Plan|TodoDiff|StepDebug|SwitchMode", "payload": {} },
  "sections": [ { "title": "request", "content": "...", "open": false } ],
  "trace_ref": "#event_06 | #L42-L89",
  "children": [ /* 递归 */ ]
}
```

### 10.3 三入口差异开关

| 开关 | agent-auto | agent/workflow-specialized | node |
|---|---|---|---|
| 顶层命名 | step 中文 | step「中文·英文」 | node 英文 |
| step 分组层 | 有（多 node/裸 op 时） | 有（workflow 固定步骤） | **无** |
| 裸 op（前缀点·） | 有 | 无 | 无 |
| Plan 面板 | 有 | 无 | 无 |
| Execution control / Step debug | 无 | 有 | 无 |
| Todo strip | 显示 | 显示 | **隐藏** |
| session | 有 | 有 | **无** |
| turn 标记 | 有 | 有 | **无** |
| 失败恢复 | Revision + 置灰划线 | invocation 结束 | 退出重跑 |
| 产物 | 正式 + 发布别名 | 正式 + 发布别名 | temporary |

### 10.4 必测交互清单（每条都应在原型可复现）

1. 需求收集 Requirement（title/prompt/ask 三行，≤2 轮）
2. Plan locked 确认 + Other information 对话改（plan_rev 递增）
3. 主 Agent 裸 op 与 node 时间戳交错、前缀点渲染
4. approval 拦截（web.read）+ 作用域选择
5. approval 拦截（content.publish 发布别名）
6. 产物版本 Confirm（Accept / Request changes → v2）
7. 多轮 turn 追加（auto / 专项）
8. Shift+Tab 切模式 + 记忆 Keep/Discard
9. 专项 Execution control → Step debug → 单步 / Run to end
10. 专项 Re-run 删旧无痕
11. 工具 partial + hook Pre/Post 收进 op
12. 专项 agent.failed 即结束 + scope_change.blocked
13. auto 失败 → Todo diff 确认 → 失败步置灰划线 + supersedes 后缀
14. node 单跑：仅选 workspace、多次 prompt 无 turn、temporary 产物、Todo 隐藏
15. 折叠钻取：1-6 深度键、za 递归、E/W 跳错误、T 按层级定位 trace

### 10.5 与上位文档的对齐点（复现时校验）

- 视觉/符号/键位：devkit 交互设计 §13、§2.2、§3.4。
- 运行语义/失败恢复/Context 传递：doc 12 §2、§5、§6、§7、§14、§17、§18、§19、§20。
- **本文主动覆盖点**：node 单跑可选 workspace + 可多次交互（覆盖 doc 12 §14.5）；模式只在角标（覆盖早期「topbar 也标模式」）；重跑删旧无痕（§9.3 合规待确认）。

---

## 11. 原型演示指南（已在 `原型/devkit` 落地）

> 本节针对 `原型/devkit_v04.py`（模块化包 `原型/devkit/`）的**实际可跑原型**。以下命令与触发词均已实现，按顺序敲即可复现 §4–§7 的分层瀑布流。

### 11.1 启动

```bash
cd 原型
venv/bin/python devkit_v04.py          # 必须用 venv 的 Python 3.12（根 python 3.9 会报 union 类型错误）
```

进入全屏 TUI 后，先建立项目上下文（若已登录/已开项目可跳过）：

```text
/login alice@example.com               # 登录
/open demo_projects/travel-ppt-agent   # 打开旅游 PPT 示例项目（或 market-research-agent-demo）
```

### 11.2 演示 A：自动协作（auto）完整流程（需求问卷 → Plan → 确认 → 分层瀑布流）

```text
/run                                   # 进 setup：Session picker 选 New，Workspace picker 选任意
做一份 12 页东京—京都企业客户提案        # 首轮 prompt：弹出 Claude Code 卡片式问卷
```

> **关键顺序（doc 14 §4.1-4.2）**：首轮 prompt **不会**直接出 Todo，而是依次经过 **需求问卷 → 生成 Plan → 对话修改 → 确认执行**，确认后才显示底部 Todo strip 并跑瀑布流。

**① 问卷卡片操作**（底部保留区，仿 Claude Code AskUserQuestion）：
- 顶部 chip 行 `□ 出行日期 · ☑ 受众侧重 · ☑ 信息核验 · ✔ Submit`，`Tab`/`←→` 在题目与 Submit 间切换
- 每题：问题正文（淡色）+ 编号选项（`label` 加粗 + `description` 淡色）+ `Type something`（自由输入）+ `Chat about this`
- `↑↓` 移动，`Enter` 选中（单选自动跳下一题），`Space` 多选切换，选到 `Type something` 按 `Enter` 行内输入
- 切到 `✔ Submit` chip 按 `Enter`（或输入 `Submit`）提交

**② Plan 审阅**：提交后生成 `plan.generated`（预算 + 已确认事实）与 4 步 node 计划面板：
- `Other information` → `Input ▸` 对话补充约束（生成新 revision，此时仍无 Todo）
- `Confirm and execute`（或 `Accept and execute`）→ 冻结 Plan → **底部 Todo strip 出现** → 跑分层瀑布流

**③ NORMAL 模式（按 `Esc`）体验分层折叠**：

| 按键 | 效果 |
|---|---|
| `1` | 整树压到 **step 层**（只见 4 个中文步骤 + `run.completed`） |
| `2` | 展到 **node 层**（step 下露出英文 node 名 + 主 Agent 裸 op 的 `·` 前缀点） |
| `3` | 展到 **op 层**（node 下所有 op） |
| `j`/`k` | 上/下移动光标 |
| `Enter`/`o` | 展开光标所在 step/node 一层；**op 上则展开看细致结构** |
| `c` | 折叠一层 |
| `za` | 递归展/折光标所在子树 |
| `E`/`W` | 跳下一个错误/警告 |
| `T` | 打开当前 run 的 trace 并按光标层级定位 |

观察点：顶部 Topbar **无 mode 段**；底部 **Todo strip 沉底**（4 步中文 + 耗时）；Inputbar 角标 `run:sess_xxx · auto ▸`；`⏸ user.ask → Confirm`、`🔒 approval.required → Approval` 的等待行；`run.completed`（**无 turn 字样**）。

**④ op 细致结构（doc 14 §F5）**：在 op 上按 `Enter` 展开，工具类 op 有 **输入 / 执行过程 / 输出结果** 三段子树 + `cost`/`trace_ref`；`prompt_rendered` 有 L1-L7 层 + 变量 + 缓存 + token；`approval.required` 有 capability/control/effect/payload；`hook.Pre/PostToolUse` 有 checks 生命周期；`final_response` 有 message/artifacts/usage。示例（`tool.web_search` 展开）：

```text
▾ tool.web_search        4.7s
 ├─ 输入        queries=[...] · count=4 · region=JP
 ├─ 执行过程    provider=bing.v7 · requests=4 · rerank=true · as_of=2026-07-26
 ├─ 输出结果    hits=23 · kept=7 · top=japan.travel/traffic-2026
 ├─ cost        $0.008
 └─ trace_ref   .trismind/runs/run_ppt/trace.jsonl#L60-L96
```

### 11.3 演示 B：多轮无 turn 标记

在 auto run 完成后（`waiting for next prompt`）直接再敲任意文本：

```text
第 9 页改成客户联合工作坊
```

观察点：两轮之间只有一条**淡灰分隔线 `╌╌╌`**，**没有任何 `turn 2` 标记**（doc 14 关键要求）。

### 11.4 演示 C：专项处理（specialized）完整交互例程

专项处理 = 跑一个固定 workflow。有**两个入口**，运行界面一致。

#### C-1 入口一：Agent run 内 `Shift+Tab` 循环切换（doc 14 H1）

在 auto run 的安全边界（无执行/等待）反复按 `Shift+Tab`，角标**循环预览**下一个目标（不立即执行）：

```text
run:sess_001 · auto ▸                     ← 起始
（按 Shift+Tab）run:sess_001 · deck_production? ▸        ← 预览下一个，带 ? 表示未落地
（再按）        run:sess_001 · single_slide_optimize? ▸
（再按）        run:sess_001 · material_prepare? ▸
（再按）        run:sess_001 · auto? ▸                    ← 循环回到 auto
（Enter 确认）  run:sess_001 · single_slide_optimize ▸    ← 去掉 ?，正式切换
```

- 每按一次只前移一格预览；**不执行切换**（`run_structure` 不变）。
- `Enter` 确认落地当前预览目标；`Esc` 取消回到原模式；直接打字也会先确认预览再把字符送入输入。
- 切换只换角标模式段，**保留同一 session**（`✓ mode.switched` 记录 from/to/session）。

#### C-2 入口二：Workflow 对象页 `run`

```text
/workflow                              # 打开 workflow 选择器（↑↓ 选，Enter 进）
run                                    # 进 setup（同 auto，但首轮无 Plan、无需求问卷）
```

#### C-3 执行档选择（Execution control）

首轮无 Plan，启动前底部弹 `Execution control ▸` 小面板（↑↓ 选，Enter 确认）：

```text
Execution control ▸ single_slide_optimize
   ›● Continuous    串行跑到完成/失败/等待
    ○ Step debug    每个 step 开始前暂停，供逐步调试
```

- **Continuous**：一路跑到完成、失败、取消或真实交互暂停。
- **Step debug**：每个 step 前暂停，弹调试面板（见 C-4）。

#### C-4 Step debug 单步调试

`Step debug` 档在每个 step 前暂停，底部弹面板：

```text
Step debug ▸ 2/3 重建并审核 PPT
   ›● Continue step        执行当前 step，完成后停在下一个 step 前
    ○ Run to end           切连续执行，跑到底
    ○ Re-run current step  重跑当前 step（删旧结果、无痕重来）
    ○ Stop invocation      终止本次专项运行
```

- **不提供 Skip**；**下游 step 已开跑后不能回头重跑上游**。
- `Re-run` 从「该 step 执行前冻结的 Context」重来，旧结果直接删除（无 Attempt 历史）。

#### C-5 专项瀑布流结构

顶层是 workflow 定义的固定 step（中文步骤名 · node英文名），角标带 workflow 名，**无 Plan 面板**、**无需求问卷**（需求由执行 node 自己按需 `⏸ user.ask` 收集）：

```text
run:sess_001 · single_slide_optimize ▸

✓  优化指定页面 · optimize_target_slides           30s
▸  重建并审核 PPT · build_and_review_deck          running
○  交付验收 · deliver_deck
```

op 折叠/展开、`1-6` 折叠深度、`E/W` 跳错误、`T` 打 trace 与 auto 完全一致。

#### C-6 范围锁定与完成 handoff

专项 invocation 存续期间**锁定范围**——运行中想加页/改步骤会被拒：

```text
run:sess_001 · single_slide_optimize ▸ 顺便加一页费用说明
✗  scope_change.blocked   固定 workflow 不改变页数/步骤
   fix   继续 / 停止本次 invocation，或完成后排队给主 Agent
```

任一 node `failed` → invocation 立即结束（不自动加修复步、不生成 Revision，与 auto 的失败恢复相反）。完成后运行摘要与 artifact 引用交回主 Agent，第二轮普通文本由主 Agent 接管（不重放 workflow）。


### 11.5 演示 D：Node 单跑

```text
/agent                                 # 选一个 node（如 create_deck_proposal）打开
run                                    # 只弹 Workspace picker（无 Session）
单独生成 12 页大纲；把这段文本当作主 Agent 传入的累积 Context   # 触发 D13
```

观察点：角标 `node-run:create_deck_proposal ▸`；**底部 Todo strip 隐藏**（无 step）；node→op 两级；再敲 prompt 继续时**无 turn 标记**。

### 11.6 触发词速查（原型已接线）

| 触发 | 说明 | 已实现 |
|---|---|---|
| `做一份 12 页东京—京都企业客户提案` | auto：问卷 → 分层 step→node→op | ✓ `_run_ppt_demo` |
| 含「东京」+「提案」/「12 页」+「提案」/「ppt」+「提案」 | 同上（触发判定） | ✓ `_is_ppt_demo_prompt` |
| `Submit` / `提交`（问卷激活时） | 提交问卷 | ✓ `resolve_requirement` |
| `1`–`6`（NORMAL） | 全局折叠深度 | ✓ `_fold_depth` |
| `za`（NORMAL） | 递归展/折子树 | ✓ `_toggle_subtree` |
| `Shift+Tab`（run 内） | 循环预览切 auto/专项，Enter 落地 | ✓ 角标预览 |

### 11.7 无界面快速验证（不进 TUI）

```bash
cd 原型
# 分层树 + 折叠过滤
venv/bin/python -m devkit.tests.test_waterfall
# 布局（Topbar 无 mode、无常驻 statusbar、Todo strip）
venv/bin/python -m devkit.tests.test_fullscreen_layout
```

> 说明：`test_integration` / `test_developer_journey` / `test_p1` / `test_p3` 等存在**与本次改造无关的既有失败**（登录态、真实文件系统写入、workflow Attempt 深层语义）；本次改造的渲染/交互测试（`test_waterfall` / `test_p2` / `test_fullscreen_layout` / `test_workflow_runtime_boundaries` / `test_agent_contract` / `test_devkit_scope`）全部通过。


