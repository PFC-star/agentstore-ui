# DevKit 已实现功能变更记录（收敛口径 · PRD 输入素材）

> 用途：本文件记录 DevKit 终端原型（`原型/devkit/`）已经落地并交付到运行树的功能改动，供后续撰写正式 PRD 时收敛口径使用。
> 这里描述的是**已实现的当前实际行为**，不是提案。每条都可在运行版代码/demo 中复现。
> 最后更新：2026-09-06

---

## 0. 背景与范围

- 交付载体：所有改动都落在 **MAIN 运行树 `原型/devkit/`（用户实际启动的树）**，当前为未提交状态。
- 校验基线：headless 测试 `cd 原型 && python3 -m devkit.tests.<模块>`，共 16 个模块，**9 通过 / 7 失败**；7 个失败是历史遗留的 fixture 破损（与本轮改动无关，改前改后签名一致）。
- 涉及对象：DevKit 的作用域栈为 `devkit → project → 资源页（node/workflow/tool/mcp/skill/prompt/knowledge/policy）→ run`。本记录集中在资源页与新建向导的交互契约调整。

---

## 1. Prompt 页精简：单对象只留裸词 `system`

### 变更前
Prompt 页命令为：`list`、`init system`、`edit system`、`render-preview system`、`validate system`、`remove system`。
- `list` 列出所有 prompt 层（L1–L7），但实际只有 L5 Agent system 可编辑；
- 创建走 `init system`，编辑走 `edit system`（两步、两个动词对同一个唯一对象）。

### 变更后
Prompt 页只有一个可编辑对象（L5 Agent system → `prompts/system.md`），因此收敛为**裸词命令**：

| 命令 | 行为 |
|------|------|
| `system` | 若 `prompts/system.md` 不存在则用默认模板创建，然后打开内置编辑器（**一步到位**，合并了原 `init`+`edit` 两步） |
| `render-preview system [--var key=value]` | 渲染预览，变量可用 `--var` 覆盖，输出到 `.trismind/preview/system.rendered.md` |
| `validate system` | 校验 jinja2 子集语法与变量绑定 |
| `remove system` | 删除 `prompts/system.md` |
| `back` | 返回项目层 |

### 删除项
- 删除 `list` 命令及其分支（唯一可编辑对象无需列表）。
- 删除 `init` / `new` 命令（并入 `system`）。
- 删除独立的 `edit` 命令（并入 `system`）。
- 所有指向 `init system` / `edit system` 的补救提示（remediation hint）已改指向裸词 `system`，包括 `/edit` 命令的用法提示、`/build` 前置检查提示等。

### 设计原则（可提炼进 PRD）
> **单一隐含对象场景下，收敛为裸动词。** 当某个资源页在当前 scope 下确实只有一个对象时，"动词 + 对象"是冗余的，应收敛成裸动词（`system` 而非 `edit system`）。仅在该 scope 下确实只有一个对象时才收敛，不盲目全收。

---

## 2. 新建项目向导：路径 Tab 补全 + 单选确认

### 变更前
- 新建项目向导的"项目路径"输入阶段，按 Tab **无反应**（补全逻辑此前只提交在隔离 worktree 的历史 commit，从未同步到运行树）。
- 目录已存在时的"覆盖确认"和"创建后是否打开"用的是 **`y/n` 文本提示**（`y 覆盖 · n 换路径 · Esc 取消`）。

### 变更后
- **路径 Tab 补全**：路径输入阶段按 Tab 触发 cd 式文件系统补全——
  - 首次 Tab 补全到候选的最长公共前缀；
  - 重复 Tab 循环切换候选；
  - 目录候选带结尾 `/` 便于继续深入；支持 `~`、绝对路径、相对路径；
  - 编辑输入内容后候选缓存清空。
- **覆盖/打开确认改为单选行**：不再是 `y/n` 文本，而是 `↑↓ / jk` 选择、`Enter` 确认、`Esc` 取消的单选面板（与其它 picker 一致）。`y`/`n` 仍作为快捷键兼容保留。

### 实现要点（PRD 可忽略，供工程参考）
- 新增 `complete_fs_path(text, only_dirs=True)` 与 `longest_common_prefix(items)`（`input/prefixes.py`）。
- 向导状态新增 `path_completions` / `path_comp_index`；新增 Tab 补全辅助方法。
- 注意：INIT 向导（已有项目内 `/init`）与 NEW-project 向导是两套，本次只改 NEW-project 向导。

---

## 3. Workflow 目录扁平化

### 变更前
每个 workflow 一个目录：`workflows/<name>/workflow.yaml`。

### 变更后
扁平为单文件：`workflows/<name>.yaml`（文件内容不变，仅路径与承载方式变化）。

### 影响面（已全部处理）
- 对象扫描 `_scan_object_ids("workflow")`：从 `glob("*/workflow.yaml")` 取父目录名，改为 `glob("*.yaml")` 取文件名（stem）。
- 装配新鲜度判断 `_generated_object_is_current`：workflow 分支读扁平的 `workflows/<id>.yaml` 单文件。
- 编辑/IDE 打开/校验读取/sync 生成/删除，所有路径字符串从 `workflows/<id>/workflow.yaml` 改为 `workflows/<id>.yaml`。
- 新建 workflow 脚手架直接写扁平文件（不再建目录）。
- 删除 workflow 从 `rmtree(目录)` 改为 `unlink(文件)`。
- demo 侧 4 个 workflow（`deck_production` / `material_prepare` / `single_slide_optimize` / `snake_case`）已用 `git mv` 扁平化，保留历史。

---

## 4. 节点级 Policy 移除：内容内联进 node.yaml

> **范围裁决（重要）：只删节点级，保留项目级。** 本项仅移除 node 页的 policy 子命令与 `nodes/<id>/policy.yaml`；项目级 `/policy` 页、两个 demo 的 `trismind/policy.yaml`、`effective_policy.yaml` 生成、项目→节点收紧校验（ceiling validation）**全部保留**。

### 变更前
- node 页有 `policy` 子命令，编辑独立的 `nodes/<id>/policy.yaml`；
- node.yaml 通过 `policy: policy.yaml` 引用该文件；
- policy.yaml 里含 `model` / `execution` / `interaction` / `permissions` 四块 + 独立 `version: 1`。

### 变更后
- **四块配置内联进 node.yaml 顶层**：`model` / `execution` / `interaction` / `permissions` 直接写在 node.yaml，不再有独立 policy.yaml。
- node.yaml 中的 `policy: policy.yaml` 引用行删除。
- node 页 `policy` 子命令删除（被下方 §5 的 `node` 命令替代）。
- 节点校验 `_validate_node` 改为直接从 node.yaml 顶层读取四块并校验；`_resolve_node_model`、节点 sync 装配同步改为读内联字段。
- 项目→节点的 ceiling 校验（`_validate_agent_policy_ceiling`：子节点权限不得放宽于项目 policy）**保留**，现在校验对象是 node.yaml 内联的 `permissions` 块。
- demo 侧：travel-ppt-agent 的 5 个 node 已内联并删除各自 policy.yaml；`market-research-agent-demo` 同理。

### 校验覆盖率变化说明
- 旧的独立 policy.yaml 里有一个整型 `version: 1` 字段并被校验；内联后该字段取消（node.yaml 自身的语义版本也已在 §6 移除）。
- 除 version 外，四块的校验规则（model.capability 枚举、execution.max_turns 正整数、interaction 轮次非负整数、permissions 收紧不放宽）全部保留。

---

## 5. Node 页新增 `node` 命令

### 新增
node 页新增裸词命令 `node`：选中某 Agent 后输入 `node`，直接打开该节点的 `nodes/<id>/node.yaml` 进行编辑（模型 / 执行 / 交互 / 权限四块现在都在这个文件里）。

### node 页当前完整命令集
| 命令 | 行为 |
|------|------|
| `node` | 编辑 node.yaml（模型 / 执行 / 交互 / 权限均在此） |
| `prompt` | 编辑 prompts/system.md |
| `requirements` | 编辑自然语言 requirements |
| `dod` | 编辑自然语言完成条件 |
| `skill \| tool \| knowledge` | 进入对应的私有资源控制页 |
| `validate \| sync` | 校验源或生成该 Agent 装配 |
| `list` | 列出全部 Subagent |
| `switch` | 打开选择器切换到其它 Subagent（见 §9） |
| `remove` | 确认后删除本 Agent 并回项目层 |
| `back` | 返回来源页 |

未知命令提示中原来的 `policy` 项已改为 `node`。

---

## 6. Node / Workflow 的 `version` 字段改为非必填并从模板移除

### 变更前
- `_validate_node` 把 `version` 列为必填字段（缺失或非字符串即校验失败）；`_validate_workflow` 同样把 `version` 列为必填。
- 新建 node/workflow 脚手架都写入 `version: 0.1.0`。
- demo 的 node.yaml / workflow.yaml 都带 `version: 1.0.0`（或 `0.1.0`）。

### 变更后
- **node 校验**：必填字段从 `("id","name","description","version")` 改为 `("id","name","description")`——version 不再必填。
- **workflow 校验**：必填字段元组与非空字符串检查都去掉 `version`。
- **脚手架**：新建 node.yaml、新建 workflow.yaml 都不再写 `version` 行。
- **demo**：travel-ppt-agent 的 4 个 node + market-research 的 2 个 node（共 6 个 node.yaml），以及 travel-ppt-agent 的 4 个 workflow（`deck_production` / `material_prepare` / `single_slide_optimize` / `snake_case`），顶层 `version` 行全部删除。

### 兼容性
- version 从"必填"改为"可选"：仍带 `version` 字段的旧文件**不报错**（向后兼容）；不带的文件现在也能通过校验。
- 修复了一个此前的矛盾状态：`prepare_trip_context/node.yaml` 之前已内联无 version，却因 version 必填而校验失败；本次改动后它校验通过。

### 期望的 node.yaml 顶层结构（收敛口径）
```yaml
id: <node_id>
name: <显示名>
description: <职责描述>
prompt: prompts/system.md          # 相对 Node 目录
requirements: prompts/requirements.md
dod: prompts/dod.md
model:                              # ← 原 policy 四块，现内联
  capability: normal               # fast | normal | advanced
  parameters:
    temperature: 0.2
execution:
  max_turns: 8
  timeout: 300s
interaction:
  max_requirement_rounds: 2
  max_confirmation_rounds: 2
permissions: {}
skills:
  - ref: <shared_skill_id>         # 或 - source: skills/<name>/SKILL.md
tools:
  - source: tools/<name>/tool.py   # 或 - ref: <shared_tool_id>
knowledge:
  - ref: <shared_knowledge_id>     # 或 - source: knowledge/<path>
```
（无 `version` 行；无 `policy:` 引用行。）

### 期望的 workflow.yaml 顶层结构
```yaml
id: <workflow_id>
name: <显示名>
description: <描述>
budget:
  max_tokens: 50000
  max_cost: 5.00
steps:
  - name: <步骤名>
    node_ref: <node_id>
specialized:
  enabled: false
```
（无 `version` 行。）

---

## 7. Tool 页：可解析的 `params=` 修饰器 + 参数表展示

### 背景
Tool 页从不 import tool.py，只按**源码文本正则解析**。此前参数信息只能从函数签名 + docstring 的 Args 段推断，没有结构化、可稳定解析的声明。

### 变更：新增 `@tool(params={...})` 结构化修饰器
参照 MCP 声明工具的方式，`@tool(...)` 新增 `params=` 关键字，用一个"字典的字典"声明每个参数：
```python
@tool(
    name="image_search",
    description="...",
    capabilities=["web.read"],
    params={
        "query":  {"type": "str", "required": True,  "description": "搜索关键词"},
        "limit":  {"type": "int", "required": False, "description": "返回结果数量"},
    },
)
def run(query: str, limit: int = 5): ...
```

### 解析规则
- 用括号深度扫描定位 `@tool(...)` 内的 `params={...}` 子串，再用 `ast.literal_eval` 单独解析该子串（比手写正则稳，且仍是"解析文本、不 import 模块"）。
- `type` 取值映射到 JSON-schema 词表：`str→string`、`int→integer`、`float→number`、`bool→boolean`、`list→array`、`dict→object`。
- 解析失败或无 `params=` 时**优雅回退**到函数签名 + docstring 解析，页面不崩。

### 展示
- Tool 页 `validate <name>` 在校验通过后渲染一个 **Parameters 参数表**：每个参数一行，显示 名称 / 类型 / 必填(required)或可选(optional) / 说明。
- demo 侧 `image_search`、`market_research_exporter` 两个 tool 已补上 `params=`；新建项目模板里的 `market_research_exporter` 也带 `params=`，保证脚手架产物一致。

### 附带修正
- `validate` 此前要求 tool.py 必须同时含 `@tool` 且 `def run`；实际 demo 工具用 `def export_report` 等非 `run` 函数名。已放宽为"含 `@tool` + 任一 `def 函数`"，与解析器一致。

---

## 8. Tool 页：import 限制为 `<agent>.<tool>` + 删除 `tool test`

### import 限制
- 变更前：`import` 接受路径形式（`tools/xxx`、`./tools/xxx`）和 registry 坐标两种。
- 变更后：**只接受 `<agent>.<tool>` registry 坐标**。含 `/`、`\` 或以 `.py` 结尾的输入一律拒绝，并给出用法提示。用法字符串统一为 `import <agent>.<tool>`。

### 删除 `tool test`
- 变更前：`tool test <name> [--input ...]` 是活的实现（读 tool.yaml、解析 `--input`、产出 mock 产物）。
- 变更后：从 dispatch 中移除 `test`，输入 `tool test ...` 落到"命令未找到"（回退到 tool 页 usage 错误）。usage / help 字符串里去掉 `test`。
- 注意：项目级 `/policy test <capability>`（策略决策预览）是**另一个** `test`，予以保留，与 tool test 无关。

---

## 9. `switch` 命令补入 help

### 背景
node/agent 页与 workflow 页早就有 `switch` 命令（`_open_object_list_picker`，打开对象选择器切换到同类其它对象），但从未出现在 help 里，用户看不到。

### 变更
- node 页 help 命令列表新增 `switch`（"打开选择器切换到其它 Subagent"）；`list` 的描述从"列出并切换"改为纯"列出全部 Subagent"，与 `switch` 分工明确。
- workflow 页 help 新增 `switch`（"打开选择器切换到其它 Workflow"）。
- 两个页面的"命令未找到"提示里也补上 `switch`。

---

## 附：交付与校验纪律（工程备忘，PRD 可忽略）

- **改动必须落到 MAIN 运行树**：DevKit 曾被多个并行 session 开发，历史上出现过"修复只提交在隔离 worktree、从未同步到运行树"导致用户看到旧行为的问题。判断某功能是否生效，先确认它在 MAIN 的 `原型/devkit/` 里。
- **回归判据看签名而非绝对数**：16 个测试模块基线为 9 通过 / 7 失败；7 个失败是历史 fixture 破损。判回归时对比"哪些绿变红 / 红的签名是否变化"，而非看绝对失败数。
- **测试运行前需清状态**：每次跑 headless 测试前 `rm -f ~/.devkit_v04_state.json`，否则残留状态污染断言。
- 本轮所有改动交付后，MAIN 全量测试仍为 9 通过 / 7 失败，与基线签名一致；导入健全（`import devkit.app` / `import devkit.commands.handlers` 均干净）。
