# 资源、CLI、原型与 Demo 冲突清单

本文逐项比较 `docs/resources/`、`docs/cli/`、`原型/devkit/` 和 `原型/demo_projects/travel-guide-agent/`。`services/` 与 `core/` 视为 canonical 原型，`commands/handlers.py` 视为仍可见的遗留实现。审计包括路径、字段、默认值、允许值、语义、命令、日志、大小写、空格、Tab、缩进和实际功能。本文只记录冲突，不以修改原型来掩盖冲突。

`Ability`、`Node` 和 `Test` 的最终协议尚未完成对齐，相关文档继续保留“待对齐后完善”。

## 跨资源冲突

### `GEN-001` 标识术语不统一

- 资源和 CLI 文档：项目称“项目 ID”；资源用户字段使用 `name`。
- 原型：Ability、Node、Test 仍以 `id` 为核心，错误码也使用 `duplicate_id`。
- Demo：Ability、Node 已用 `name`，Test 仍用 `id`。
- 处理：区分内部变量与用户字段，统一 YAML、日志和错误术语。

### `GEN-002` 名称字符规则不统一

- 资源：资源名以小写字母开头，后续仅小写字母、数字、下划线；项目 ID 可用中划线。
- 原型：Skill 允许数字开头和中划线；MCP Tool 允许点和中划线；项目 ID 只排除路径分隔符、`..` 和前导点。
- 处理：为项目、项目资源、MCP Tool、Test 分别定义唯一正则并复用。

### `GEN-003` Node 引用结构不统一

- 资源和 CLI 文档：`skills`、`tools`、`knowledge` 是名称字符串列表。
- 原型：还接受含 `ref`、`id` 或 `name` 的 mapping。
- Demo：使用字符串列表。
- 处理：决定是否保留对象引用；不保留时 validator 必须拒绝而非静默兼容。

### `GEN-004` Workflow 是否存在不统一

- 资源：不再定义 Workflow，Ability 通过 `prompt` 组织 Node。
- 原型：遗留命令、build、日志和 fixture 仍包含 Workflow。
- Demo：源 Workflow 和 generated Workflow 已移除。
- 处理：确定迁移策略并清理命令、构建产物和旧兼容入口。

### `GEN-005` canonical 与遗留命令实现冲突

- 原型同时存在 `services/*`/`core/*` 和大型 `commands/handlers.py`，在 Tool、Knowledge、Policy、MCP、Prompt、Node 和日志上采用不同 schema。
- 处理：明确唯一命令入口；遗留实现未隔离前不能认定 CLI 已对齐。

## Config

### `CFG-001` 顶层结构不同

- 资源/CLI：`metadata`、`model_tiers`、`main_agent`、`run`、可选 `env`。
- 原型：生成并校验 `metadata`、`runtime`、`variables`。
- Demo：使用目标结构。
- 处理：更新模板、loader、validator、命令、build 和 fixture。

### `CFG-002` 配置版本字段不同

- 资源：不使用 `version`。
- 原型：强制 `metadata.version` 为 `x.y.z`。
- Demo：已删除，canonical validator 会报错。
- 处理：删除旧字段并提供迁移。

### `CFG-003` 项目 ID 校验强度不同

- 资源：`metadata.name` 必须匹配小写字母开头、后续小写字母/数字/中划线。
- 原型：大写、空格等仍可能通过。
- 处理：创建和校验共用同一正则与错误文案。

### `CFG-004` 项目信息字段不同

- 资源：要求 `name`、`display_name`、`description`。
- 原型：不创建、不要求 `display_name`。
- Demo：包含该字段。
- 处理：补模板、validator 和空值规则。

### `CFG-005` 运行字段不同

- 资源：`run.default_ability`、`default_plan_control`、`default_workspace_mode`、`default_capability_tier`、`limits`。
- 原型：`runtime.default_ability`、`runtime.default_model`。
- Demo：使用 `run`，旧 runtime 无法读取。
- 处理：运行、引用修复、补全和 build 全部切换。

### `CFG-006` 模型档位不同

- 资源：固定 `fast`、`normal`、`advanced`，每档为 `provider`、`model`、`max_output_tokens`。
- 原型：仅有 `runtime.default_model`；遗留代码还出现 `basic`、`auto`、模型 `id`。
- Demo：使用目标字段。
- 处理：统一枚举、字段、默认档位和上限校验。

### `CFG-007` Manager Agent 模型缺失

- 资源：要求 `main_agent.model.provider/model`。
- 原型：模板、validator 和 runtime 没有对应 schema。
- Demo：包含该结构。
- 处理：补加载、校验和实际消费逻辑。

### `CFG-008` `variables` 与 Prompt 模板冲突

- 资源：不定义 `variables`，Prompt 不承诺 `{{variable}}` 渲染。
- 原型：validator、Prompt preview、运行演示和测试均支持它们。
- 处理：删除隐藏功能，或恢复正式规范。

### `CFG-009` `env` 安全引用未实现

- 资源：`env` 使用 `${local_secure_store:NAME}`。
- 原型：不校验变量名、安全引用或脱敏。
- 处理：实现解析、脱敏与明文 secret 拒绝。

### `CFG-010` `config set` 能力不同

- CLI 文档：只修改已存在的标量字段。
- 原型：可创建缺失路径，并可把标量替换成 mapping。
- 处理：收紧 set，或修正文档和 schema 外字段规则。

## Policy

### `POL-001` 根字段不同

- 资源/CLI：`default`、`capabilities`、`network`。
- canonical：`permissions`。
- 遗留实现：还出现 `capability_permissions`、`auto_permissions`、`host_controls`、`per_capability`。
- Demo：使用目标结构。
- 处理：确定唯一 schema，移除多套别名。

### `POL-002` 裁决值不同

- 资源：`allow`、`user_confirm`、`deny`、`auto`。
- canonical：`allow`、`ask`、`deny`。
- 遗留实现：`auto_permissions`、`user_confirm`、`deny`，部分位置又接受 `allow`。
- 处理：统一存储值、显示值、别名、强度排序和错误文案。

### `POL-003` `auto` 语义未实现

- 资源：`auto` 先解析为明确裁决。
- canonical：不接受 `auto`；遗留 `auto_permissions` 常表示“不提示”。
- 处理：定义解析器、审计日志和失败回退，不能等同无条件允许。

### `POL-004` Network schema 不同

- 资源：`network.default`、`allow_hosts`、`deny_hosts`。
- canonical：`permissions.network.enabled` 布尔值。
- 遗留实现：另有嵌套 network 合并逻辑。
- 处理：统一 host 匹配、deny 优先级、空列表和 test 行为。

### `POL-005` capability 名称不同

- 资源：如 `web.read`、`workspace.write`。
- 原型：还使用 `network.read`、`filesystem.project_write`、`tools.local` 等。
- 处理：Tool、MCP、Policy 和 validator 共用唯一 registry。

### `POL-006` `policy set` 路径不同

- CLI 文档：新 `capabilities.*` 与 `network.*`。
- canonical：测试和实现围绕 `permissions.web.read`。
- 处理：更新 set/get/list/test、候选值、回滚和日志。

## Ability【待对齐后完善】

### `ABL-001` `id` 与 `name` 不同

- 资源/CLI：只用 `name`，与目录名相同。
- 原型：要求 `id`、显示 `name`、`description`，`id` 才与目录匹配。
- Demo：只保留目标 `name`。
- 处理：确定是否需要独立显示名称，否则移除源 YAML `id`。

### `ABL-002` 文件结构不同

- 资源：只有 `ability.yaml` 和 `nodes/`。
- 原型：创建并要求 `ability.md`。
- Demo：已删除 `ability.md`，canonical validator 会失败。
- 处理：内容迁入 `ability.yaml.prompt`，同步全生命周期。

### `ABL-003` `prompt` 位置不同

- 资源：`ability.yaml.prompt`。
- 原型：执行说明在 `ability.md`，不校验 YAML `prompt`。
- 处理：定义必填/空值规则并移除 Markdown 消费逻辑。

### `ABL-004` Node 条目键不同

- 资源：`nodes[].name`、`nodes[].description`。
- 原型：主要从 `nodes[].id` 解析，也兼容字符串。
- Demo：使用 `name`。
- 处理：统一 schema、重复检查和 entry 检查。

### `ABL-005` `entry` 要求不同

- 资源：有 Node 时指定入口 Node。
- 原型：允许空字符串，仅非空时检查。
- 处理：明确空 Ability 是否允许及何时强制 entry。

### `ABL-006` 创建日志不同

- CLI 文档：只报告 `ability.yaml`。
- 原型：`created ability <id>`，并报告 `ability.yaml · ability.md`。
- 处理：结构迁移后锁定唯一日志快照。

### `ABL-007` 删除后的 Config 修复路径不同

- 资源：修复 `run.default_ability`。
- 原型：修复 `runtime.default_ability`。
- 处理：切换路径并覆盖默认 Ability 删除测试。

## Node【待对齐后完善】

### `NOD-001` `id` 与 `name` 不同

- 资源/CLI：只用 `name`，与目录名一致。
- 原型：要求 `id`、显示 `name`、`description`、`prompt`。
- Demo：使用目标 `name`。
- 处理：与 Ability 标识一起统一。

### `NOD-002` 单文件与多文件结构不同

- 资源：`prompt`、`description`、`requirements`、`dod` 都在 `node.yaml`。
- 原型：要求 `prompt.md`、`description.md`，并把 requirements/dod 当路径。
- Demo：旧 Markdown 已删除，canonical validator 会失败。
- 处理：更新 scaffold、loader、validator、edit、build、migrate。

### `NOD-003` `prompt` 类型不同

- 资源：多行字符串。
- 原型：相对文件路径，并检查目录逃逸。
- Demo：多行字符串会被误当路径。
- 处理：移除路径解析，校验文本值。

### `NOD-004` `requirements`/`dod` 类型不同

- 资源：多行文本。
- 原型：可选文件路径，list/detail 按文件存在性显示。
- 处理：更新显示、编辑和校验。

### `NOD-005` 未文档化的 `permissions`

- 资源：Node 不定义局部 permissions。
- 原型：validator 接受 mapping，遗留实现还有继承和不得放宽逻辑。
- 处理：删除，或正式定义“仅可收紧”语义。

### `NOD-006` 删除时修改对象不同

- 资源：更新 `ability.yaml`。
- 原型：还修改 `ability.md`。
- 处理：删除 Markdown 修复路径，保证 YAML 事务一致。

### `NOD-007` validation tree 仍列旧文件

- CLI 文档：Node 是单 `node.yaml`。
- 原型：成功树/错误仍列多个 Markdown 文件。
- 处理：更新 result model 和日志快照。

## Skill

### `SKL-001` 名称正则不同

- 资源：小写字母开头，后续小写字母、数字、下划线。
- 原型：允许数字开头和中划线。
- 处理：复用统一资源名 validator。

### `SKL-002` 空资源目录表现不同

- 资源：四个资源目录可为空。
- 原型：创建 `.gitkeep`，物理目录并非真正空。
- 处理：明确占位文件是否是模板合同，并如实展示。

### `SKL-003` frontmatter 字段范围不同

- 资源：只定义 `name`、`description`。
- 原型：还识别 `scripts`、`templates`、`references`、`assets` 列表。
- 处理：删除隐藏字段或正式定义类型、路径和语义。

### `SKL-004` 创建占位文案不同

- 资源：待填写的用途/执行说明。
- 原型：自动写 `<Pretty> skill.`。
- 处理：统一模板原文，使文档可复现。

### `SKL-005` scripts 校验未说明

- 资源：未说明所有 `.py` 都会被语法解析。
- 原型：递归解析 `scripts/` 下每个 Python 文件。
- 处理：写入规范或缩小 validator 范围。

## 本地 Tool

### `TOL-001` 源文件结构不同

- 资源/CLI：固定 `tool.py` 入口，可有辅助模块，无源侧 `tool.yaml`/README。
- canonical：创建并要求 `tool.py` 和 `README.md`。
- 遗留实现：部分路径还创建 `tool.yaml` 和 README。
- Demo：只保留 `tool.py`。
- 处理：源码只保留入口约束；generated `tool.yaml` 仅为构建产物。

### `TOL-002` decorator 模块缺失

- 资源/CLI/Demo：`from devkit.decorators import tool`。
- 原型：没有 `devkit/decorators.py` 或等价公开模块。
- 处理：实现稳定 decorator API 和 import/AST 测试。

### `TOL-003` 创建模板没有 `@tool`

- 资源：入口必须用 `@tool`。
- canonical：创建普通函数。
- 遗留实现：另一套 decorator 模板字段又不同。
- 处理：canonical scaffold 生成唯一目标模板。

### `TOL-004` 入口函数名不同

- 资源：被 `@tool` 修饰的函数是入口，示例用 `run`；Tool 可含多个模块。
- canonical：函数名固定为 Tool 名；遗留 validator 又要求 `def run`。
- Demo：使用 `run`。
- 处理：明确函数名是否固定并统一创建、列表、校验、build。

### `TOL-005` decorator 字段未完整校验

- 资源：`name`、`description`、`input_schema`、`output_schema`、`capabilities`、`timeout`、`max_retries`。
- canonical：主要检查 callable、decorator 名和 Python 类型标注。
- Demo：字段存在但未受可靠校验。
- 处理：AST 静态逐字段校验，list/validate 不执行项目代码。

### `TOL-006` 重试字段不同

- 资源：`max_retries` 是非负整数次数。
- 遗留定义/build：布尔 `retryable`。
- canonical：无重试元数据。
- 处理：删除 source schema 的 `retryable`；运行事件字段另行定义。

### `TOL-007` 输入输出字段描述契约缺失

- 资源：schema 每个字段都有类型与 description。
- 原型：只依赖函数参数/返回类型，不检查字段 description。
- 处理：定义 JSON Schema 子集、必填项和错误路径。

### `TOL-008` Python keyword 限制未写入文档

- 资源：仅通用命名规则。
- 原型：额外拒绝 Python keyword。
- 处理：文档补充，或固定 `run` 后取消该限制。

### `TOL-009` list/detail 输出不同

- CLI 文档：展示 timeout、max retries、capabilities 等。
- canonical：仅 entry、function、refs、docstring description。
- 处理：静态读取目标 decorator 并同步表格。

### `TOL-010` 可执行脚本块不同

- 资源：未要求 `if __name__ == "__main__"`。
- canonical 模板：自动加入。
- 处理：决定是否属于标准模板并同步文档。

## MCP

### `MCP-001` `type` 与 `transport` 重复

- 资源：只用 `type: remote|local`。
- 原型 add：同时写 `type` 和 `transport`，validator 兼容别名。
- 处理：保留一个字段并迁移旧配置。

### `MCP-002` `tools` 类型不同

- 资源：以 Tool 名为 key 的 mapping。
- canonical validator：要求 list。
- 遗留实现/fixture：又有不同形态。
- 处理：统一 discover 写回、enabled、能力和 control。

### `MCP-003` Tool 权限字段不同

- 资源：`capabilities` 与 `control`。
- 原型：`permissions`，enabled Tool 还被要求有 permissions。
- 处理：切换字段并复用 Policy 校验器。

### `MCP-004` 瞬时状态写入源配置

- 资源：不定义 `state`、`connected_at`。
- 原型：add 写 `state: not_connected`，connect 写 `connected_at`。
- 处理：移入本地状态目录，或正式纳入 schema。

### `MCP-005` 认证引用不同

- 资源：Config `env`/安全存储，再由 `auth.token_env` 引用变量名。
- 原型：接受 `${ENV:VAR}` 并直接检查进程环境；明文 token 规则也不一致。
- 处理：采用唯一安全引用链与脱敏规则。

### `MCP-006` timeout schema 不统一

- 资源：`timeout.connect_sec`、`timeout.tool_sec`。
- 原型：不同实现中的字段形态和单位不同。
- 处理：固定整数秒、范围、默认值并实际消费。

### `MCP-007` discover/connect 是模拟功能

- CLI 文档：表述为发现和连接服务器。
- 原型：主要是 deterministic catalog 和本地状态修改，不实际联网。
- 处理：标注原型模拟，或实现真实协议后重录文档。

### `MCP-008` 删除引用粒度不同

- 资源：Node 引用 MCP Tool 名。
- 原型：删除 server 主要移除等于 server 名的 Node 项，并修旧 `policy.permissions.mcp`。
- 处理：按 server-to-tool 索引修复，并切换新 Policy。

### `MCP-009` MCP Tool 名称规则不同

- 项目资源规则只允许下划线形式。
- 原型 discover Tool 名允许点和中划线。
- 处理：明确外部全限定名规则及 Node 引用格式。

### `MCP-010` capability 示例不同

- 资源：`web.read`。
- 原型 discover：曾生成 `network.read`。
- 处理：与 `POL-005` 一起统一。

## Knowledge

### `KNW-001` 配置位置不同

- 资源/CLI：`knowledge/<name>/retrieval.yaml`。
- canonical：项目级 `knowledge/retrieval.yaml`。
- 遗留实现：另有独立配置实现。
- Demo：使用独立文件，canonical layout 无法发现。
- 处理：统一 add/list/preview/delete/validate/build 的 layout。

### `KNW-002` 根 schema 不同

- 资源：`name`、`sources`、`retrieval`。
- canonical：每项只有 `path`、`formats`。
- 处理：实现目标 loader 和旧 mapping 迁移。

### `KNW-003` 来源数量不同

- 资源：`sources` 列表，可多个来源。
- canonical：单个 `path`。
- 处理：所有来源都参与 preview、索引、size、modified、删除确认。

### `KNW-004` `type` 值不同

- 资源：`file` 或 `directory`。
- canonical list：`file` 或 `dir`，且放在名为 `format` 的列。
- 处理：统一字段和值，来源形态不能称为文件格式。

### `KNW-005` `format` 与 `formats` 不同

- 资源：每 source 单数 `format`，值 `markdown|yaml`。
- canonical：复数 `formats` 列表。
- 处理：明确目录多格式时的唯一表达。

### `KNW-006` 基础检索参数缺失

- 资源：`top_k`、`score_threshold`、`retrieval_mode`、`max_chunks`。
- canonical：不保存、不校验、不消费。
- Demo：已填写目标默认值。
- 处理：接入实际检索，不只是写 YAML。

### `KNW-007` 遗留检索字段多于规范

- 资源：仅四个基础参数。
- 遗留实现：还生成 `use_chat_history`、`rerank.enabled/top_n`。
- 处理：正式定义或停止默认写入。

### `KNW-008` `retrieval_mode` 功能未实现

- 资源：`semantic`、`keyword`、`hybrid` 有不同语义。
- canonical：query 是 deterministic token 匹配。
- Demo：`hybrid` 不会获得描述的混合检索。
- 处理：实现模式或明确称 prototype keyword preview。

### `KNW-009` add 日志不同

- CLI 文档：独立 config、source type/format、默认检索参数。
- canonical：source、files、项目级 config，无目标 mode/top_k。
- 处理：迁移后锁定日志快照。

### `KNW-010` list 日志不同

- CLI 文档：应展示独立配置和检索信息。
- canonical：path、files、size、`format=file|dir`、modified、used_by。
- 处理：确定最终列，纠正 `format` 含义。

### `KNW-011` 删除目标不同

- 资源：删除独立 retrieval 和 Node 引用，不删 source。
- canonical：修改项目级 mapping。
- 处理：切换事务目标并保留原地引用语义。

### `KNW-012` 原地引用与复制行为冲突

- 资源/canonical service：来源原地读取，空目录可登记，忽略隐藏文件和符号链接。
- 遗留实现：存在复制/添加文件的另一套流程。
- 处理：保留原地引用边界，移除复制型行为。

## 项目级 Prompt

### `PRM-001` 文件数量不同

- 资源/CLI/canonical validator：只有 `prompts/system.md`。
- 旧模板、测试、遗留命令：仍创建或引用项目级 `requirements.md`。
- Demo：只保留 `system.md`。
- 处理：删除旧项目级 requirements；Node requirements 留在 YAML。

### `PRM-002` 模板变量功能冲突

- 资源：普通 Markdown。
- canonical validator/遗留 preview：解析 `{{...}}`，读取旧 Config variables 或 `env.*`。
- 处理：与 `CFG-008` 同步删除或规范化。

### `PRM-003` Prompt 命令能力不同

- CLI 文档：list 和 IDE 编辑 system，不新增/删除。
- 遗留实现：还有 render-preview、变量注入、requirements 行为。
- 处理：只暴露最终命令集并清理帮助/补全。

## Test【待对齐后完善】

### `TST-001` 断言 schema 不同

- 资源/CLI：`expect_contains`，字符串或字符串列表。
- 原型：还接受 `expect` 和 `assert`。
- 处理：正式定义高级断言，或拒绝旧字段。

### `TST-002` 未文档化断言类型

- 资源：只有包含关系。
- 原型：还支持 `contains`、`equals`、`not_contains`。
- 处理：统一 schema、错误和结果展示。

### `TST-003` 文件名与 `id` 一致性

- 原型：要求 Test `id` 等于文件名 stem。
- Demo：当前文件名为 `basic-travel-guide.test.yaml`、`itinerary-facts.test.yaml`，`id` 分别为 `basic_travel_guide`、`itinerary_facts`，两项都会违反 canonical validator 的一致性要求。
- 处理：锁定规则并加回归测试。

### `TST-004` 不是实际 Agent 执行

- CLI 文档：运行 Agent 测试并检查最终输出。
- 原型：PrototypeRuntime 生成固定文本，不真实执行指定 Node、Tool、Knowledge 或模型。
- Demo：`Day 1` 可能固定通过；`来源` 可能失败且不能证明使用 Knowledge。
- 处理：标注模拟运行或接入真实执行图。

### `TST-005` 结果存储未说明

- 原型：写 `.trismind/test-results` JSON。
- 资源：未说明目录、生命周期和版本控制规则。
- 处理：定义本地状态目录，不得当作资源/build 输入。

### `TST-006` 删除日志不同

- 原型实际标题为 `Delete test case`，并使用动态 renderer 间距。
- CLI 文档的标题、`file · ...`、成功 path 间距不完全一致。
- 处理：用快照生成文档示例，不手工对齐。

## Travel Demo

### `DEM-001` Demo 与 canonical validator 无法同时通过

- Demo 已迁移到目标 Config、Policy、Ability、Node、Tool、Knowledge。
- canonical 仍要求旧 version/runtime、permissions、Markdown、README、项目级 retrieval。
- 处理：原型迁移前将 Demo 视为目标规范样例，不是当前可运行样例。

### `DEM-002` Tool import 不可解析

- Demo 导入 `devkit.decorators.tool`，原型没有该模块。
- 处理：实现 decorator 后做 import 和 AST 校验。

### `DEM-003` Knowledge 不会被 layout 发现

- Demo 使用每 Knowledge 独立配置。
- canonical `layout.knowledge_names()` 读取项目级 mapping。
- 处理：更新 layout 后验证三个 Knowledge 的 list/preview/Node 引用。

### `DEM-004` generated 产物已删但 build 未对齐

- 当前删除旧 generated，避免旧 schema 被误认为目标输出。
- 原型 build 仍可能重建旧 Ability/Node/Tool/Knowledge/Workflow schema。
- 处理：更新 build 后重新生成并做可重复检查。

### `DEM-005` Demo Test 真实性不足

- Demo 断言行程和来源，原型 runtime 不会真实调用当前 Tool/Knowledge。
- 处理：真实执行链完成前，Test 通过不能证明协议对齐。

## CLI 日志与格式

### `LOG-001` 创建日志术语和文件不同

- 文档使用 `name` 和目标结构。
- 原型仍输出 id 语义并报告旧文件。
- 处理：迁移后统一 result renderer 和快照。

### `LOG-002` 大小写不一致

- 原型同时出现 `Select Ability`/`Select ability`、`no Abilities`、`no Nodes in this Ability`。
- 处理：建立 UI 文案表，避免各 handler 手写。

### `LOG-003` 删除消息不统一

- 原型分别使用 `deleted ability/node/skill/tool/MCP server/knowledge`，确认摘要字段和顺序也不同。
- 处理：统一标题、path、references、成功消息顺序。

### `LOG-004` 表格空格不可逐字符稳定

- 原型 `format_table` 按数据宽度动态计算列间空格。
- 文档示例手工固定空格。
- 处理：标明示意输出，或由固定 fixture 自动生成片段。

### `LOG-005` Tool detail 字段不足

- 文档报告 decorator 元数据；canonical 仅报告 entry/function/docstring 等。
- 处理：完成 Tool AST 读取后更新快照。

### `LOG-006` Knowledge 日志仍是旧路径/字段

- 文档按独立 config；canonical 按项目级 mapping。
- 处理：迁移后重录 add/list/preview/delete。

### `LOG-007` MCP 日志基于模拟状态

- 文档输出易被理解为真实协议结果；原型来自 deterministic catalog。
- 处理：标注 prototype 或真实实现后重录。

## 空白、Tab 与缩进

### `FMT-001` Tab 字符

- 本次扫描未在比较范围的 Markdown、YAML、Python 中发现 Tab。
- 结论：当前无已知 Tab 冲突；lint 应持续禁止 YAML/Markdown Tab 缩进。

### `FMT-002` 行尾空格

- 本次扫描未发现资源文档和旅游 Demo 的已知行尾空格。
- 结论：保留 `git diff --check` 作为提交前检查。

### `FMT-003` YAML 缩进与序列化风格

- 资源和 Demo 使用两个空格，Demo YAML 可解析。
- `dump_yaml` 的引号、换行、列表风格未必与手写文档逐字符一致。
- 处理：语义与序列化格式分开定义；若要求逐字符一致，固定 dumper 并用 golden files。

### `FMT-004` 末尾换行与占位文件

- 文档示例默认文本文件有末尾换行。
- 原型还创建未全部展示的零字节 `.gitkeep`。
- 处理：确定占位文件是否属于模板合同并同步 tree 输出。

## 完成条件

只有同时满足以下条件，才可删除对应条目：

1. 资源、CLI 文档、canonical CLI 和 Demo 使用同一 schema；
2. 遗留 `commands/handlers.py` 已删除、隔离或完全对齐；
3. create/list/detail/validate/rename/delete/build/test 都有覆盖；
4. CLI 输出有逐字符快照，包括大小写、字段顺序和空格；
5. Demo 通过目标 validator、build 和 Test，且 Tool、Knowledge、MCP 被真实消费；
6. `git diff --check`、Markdown 链接检查、YAML 解析和名称扫描全部通过。
