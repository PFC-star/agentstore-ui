# 资源章节文档改版 Plan

**目标：** 以当前产品总览、资源索引、`config.yaml`、MCP 配置和第四章 CLI 为基准，统一重写其余资源文档，使第一次接触 TrisMind 的用户能够理解资源用途、看懂创建后的文件、准确填写字段，并从资源说明跳转到对应 CLI 操作。

**范围：** 主要修改 `docs/resources/`。CLI 只修正与资源字段、自动生成内容、编辑入口或校验行为直接相关的描述，不在本轮重构完整 CLI 章节，也不修改 Run 文档。

**事实来源：** 已确认的产品设计与当前资源规范优先，其次是 travel-guide demo 和 CLI 文档。原型实现只用于发现冲突，不直接覆盖已确认的产品设计；发现冲突时记录到 `docs/resources/CONFLICTS.md`。

---

## 一、文档风格总结

### 1.1 信息分层

文档采用“产品总览 → 资源索引 → 单项配置参考 → CLI 操作”的渐进结构：

1. `docs/overview.md` 解释产品解决什么问题、核心理念和整体执行关系。
2. `docs/resources/index.md` 只说明资源目录、统一命名规则、编辑方式和各字段文档入口。
3. 单项资源文档解释文件用途、创建后内容、字段含义、填写规则、资源引用和配置结果。
4. `docs/cli/` 解释命令在哪里输入、如何交互、会生成或修改什么，以及成功和失败结果。

同一个事实只在一个位置完整说明。其它页面用一句必要概述和精确链接引导用户，不复制整段规则。

### 1.2 面向用户表达

- 默认用户第一次接触 TrisMind，不假设其了解 Ability、Node、capability、frontmatter 或资源引用。
- 术语第一次出现时先说明用途，再介绍字段或命令。
- 使用“您”描述需要用户完成的动作，不使用“开发者需要”“系统维护者应当”等第三人称。
- 使用具体结果描述行为，例如“`discover` 自动写入工具名称”，不使用“系统会进行处理”一类模糊表达。
- 不写设计过程、迁移历史、旧文件、已删除字段、原型现状和内部实现讨论。
- 不使用正则表达式向用户解释名称规则；改用自然语言、有效示例和无效示例。
- 不用“内嵌编排”“内嵌提示”等需要再次解释的词，直接说明字段保存什么、运行时由谁使用。

### 1.3 单项资源文档结构

每篇资源文档按以下顺序组织；没有对应内容时可以省略，但不能改变信息职责：

1. **用途与文件位置**：说明资源解决什么问题、由谁使用、文件在哪里。
2. **创建后的最简内容**：展示 CLI 创建后用户实际看到的文件，说明哪些字段自动写入。
3. **完整示例**：展示完成配置后的可运行示例；与最简内容明确区分。
4. **字段总表**：字段、类型、是否必填、写入方式、简要说明；字段名链接到下方详细章节。
5. **字段详解**：按功能分组说明取值、默认值、互斥关系、引用目标和实际影响。
6. **资源关系**：只说明该资源如何引用或被其它资源引用，并链接到对方的权威说明。
7. **编辑与校验**：简述 IDE 与 CLI 的职责边界，操作步骤链接到 CLI，列出关键校验结果。

字段说明回答“文件应该写什么”；CLI 说明回答“怎样创建、查看、修改或删除”。资源文档不重复完整命令流程，CLI 文档也不复制整套字段表。

### 1.4 示例和表格

- 示例统一使用旅游攻略 Agent，名称在所有资源文档中保持一致。
- 最简示例只展示创建后真实存在的字段；完整示例再加入用户配置的可选字段。
- YAML、Markdown frontmatter 和目录树必须能够直接对应文中规则。
- 字段表的“写入方式”明确区分：CLI 自动生成、同步命令自动更新、由您填写、按需添加。
- 表格只承担检索作用；复杂原因、取值差异和示例下沉到字段详解。
- 同一规则不在表格前后重复。表格放短说明，详细内容通过锚点链接到唯一章节。

### 1.5 链接原则

- 资源索引链接到每类资源的权威字段文档。
- 字段总表链接到本页对应详解。
- 资源文档链接到精确 CLI 小节，例如“添加 MCP”或“发现与连接”，不只链接到 CLI 文件顶部。
- CLI 创建命令链接到“创建后的最简内容”；CLI 修改或校验命令链接到对应字段或校验章节。
- capability、名称规则、安全凭据、资源引用等跨页面概念只保留一个权威说明位置。

---

## 二、现有文档主要问题

### 2.0 已完成的写作基准

- `overview.md` 负责产品理念、整体执行关系和阅读入口。
- `resources/index.md` 负责项目目录、统一规则和字段文档导航。
- `mcp-config.md` 已形成“创建后的最简配置、字段写入方式、字段详解、权限配置、完整示例”的参考结构。

后续页面以这三篇和当前 `config-yaml.md` 的有效字段为写作样本。`mcp-config.md` 本轮不整体重写；Policy、Config 或 CLI 的权威定义发生调整时，只复核它的链接、术语和示例是否仍然一致。

### 2.1 已有但需要重写

- `policy-yaml.md`：capability 说明过于简略，尚不能承担 MCP 和 Tool 的权威能力索引；存在 `workspace` 等待确认字段。
- `ability-yaml.md`：字段可用，但仍使用正则、snake_case 和 Workflow 对比式表达；缺少创建后的最简文件和字段写入方式。
- `node-yaml.md`：混入旧文件迁移规则；资源引用、空数组和入口关系需要重新组织。
- `skill-md.md`：内容较完整，但包含外部产品对比和正则；需要区分 CLI 自动生成的骨架与用户编写的正文。
- `retrieval-yaml.md`：命令操作多于字段解释；需要说明 `knowledge add` 自动生成什么、哪些内容可以调整。

### 2.2 内容缺失

- `tool-py.md` 只有标题，需要改为本地 Tool 的完整配置与代码入口参考。
- `tool-readme.md` 只有标题，且当前资源模型不需要单独维护 Tool README，应删除页面并清理链接。
- `prompts.md` 只有两段，需要解释项目级 Prompt 文件、职责边界、编写原则和 CLI 入口。
- `test-yaml.md` 只有标题，需要定义测试文件结构、输入、预期结果、资源引用和运行关系。

### 2.3 结构性问题

- `index-yaml.md` 与 `index.md` 职责重复，且“第五章”命名依赖尚未建立的章节结构。
- 多篇文档使用“编辑和校验”段落重复命令列表，却没有链接到精确 CLI 小节。
- 多篇文档记录旧模型或“当前不支持”的设计过程，不符合最终产品文档口吻。
- CLI 中仍有少量字段或流程描述与当前资源规范不一致，需要随资源页面分批修正。

---

## 三、实施顺序

### Phase 1：建立共享规则的权威页面

#### Task 1：重写 `policy-yaml.md`

**状态：已完成并根据首轮评审修正。**

目标：让 Policy 成为所有权限与 capability 的唯一权威说明。

内容：

- 说明 Policy 对整个项目生效，以及与 Tool、MCP `control` 的裁决关系。
- 增加创建后的最简 Policy 和完整示例。
- 增加顶层字段表：`default`、`capabilities`、`network`。
- 详细解释 `allow`、`user_confirm`、`deny` 的最终效果和优先级。
- 建立 capability 索引，按文件、知识、网络、代码执行、外部系统等类别说明名称与适用场景。
- 详细解释网络主机边界及其与 capability 的联合裁决。
- 使用自然语言说明格式，不暴露正则。
- 将 Policy CLI 操作链接到 `4-5-resource-commands.md#policy`。

CLI 联动：

- 修正 Policy `list/get/set/validate` 对字段范围和复杂结构编辑方式的描述。
- 所有 MCP、Tool 的 capability 链接统一指向 Policy 页面。

验收：

- MCP 页面中的 `web.read`、`ticket.create` 能在 Policy 页面找到完整含义。
- 用户能从 Policy 页面判断一个操作最终是允许、确认、拒绝还是交由平台自动裁决。
- YAML 示例可解析，字段与 travel demo 一致。

#### Task 2：统一 `config-yaml.md`

**状态：已完成，待评审。**

目标：将当前内容调整为与 MCP 相同的信息结构和用户口吻。

内容：

- 增加初始化项目后可见的最简 Config，并与完整示例区分。
- 顶层字段表增加写入方式和字段详解链接。
- 删除 `variables`、旧模板能力等历史性说明，只描述最终支持的字段。
- 将 `metadata`、`model_tiers`、`main_agent`、`run`、`env` 分别写成完整字段组。
- 用自然语言说明项目 ID 与资源名的差异。
- Config 不使用顶层版本字段。
- `env` 成为安全凭据引用的权威页面，MCP 和 Tool 只链接到这里。

CLI 联动：

- 核对 Config `list/get/set/delete/validate` 与可编辑字段范围。
- 修正 CLI 示例中的默认字段与 Config 文档。

验收：

- 所有顶层字段都能从总表跳到唯一详解。
- 最简配置与初始化模板一致。
- MCP `token_env` 链接能够解释凭据从哪里取得。

### Phase 2：统一 Ability 与 Node 的任务模型

#### Task 3：重写 `ability-yaml.md`

**状态：已完成。**

目标：清楚说明 Manager Agent 如何选择 Ability，以及 Ability 如何组织所属 Node。

内容：

- 先解释 Ability 的业务粒度和与 Manager Agent、Node 的关系。
- 展示 `ability new` 后生成的最简文件。
- 展示包含多个 Node 和 `prompt` 的完整示例。
- 逐项解释 `name`、`description`、`entry`、`nodes`、`prompt`。
- 用自然语言解释名称、目录一致性和项目内唯一性。
- 说明 `entry` 是首个调用 Node，后续 Node 由 Ability 根据上下文选择。
- 说明 `nodes[].description` 如何帮助 Ability 判断职责，不使用“编排提示”等抽象词。
- 删除 Workflow、旧 id 和迁移对比式描述。

CLI 联动：

- 修正 Ability 创建结果、生成文件、列表字段、切换和删除引用清理说明。
- CLI 只链接字段页，不重复 Ability schema。

验收：

- 用户能区分 Manager Agent 选择 Ability 与 Ability 调用 Node。
- 示例中的 Node 均存在于 demo，`entry` 与目录一致。

#### Task 4：重写 `node-yaml.md`

**状态：已完成。**

目标：清楚说明 Node 的单一职责、执行条件、完成条件和共享资源引用。

内容：

- 展示 Node 创建后的最简文件和完整示例。
- 逐项解释 `name`、`description`、`prompt`、`requirements`、`dod`、`skills`、`tools`、`knowledge`。
- 说明 `requirements` 是执行前需要具备的信息，`dod` 是完成前必须满足的条件。
- 说明列表中的名称如何解析到 Skill、本地 Tool、MCP Tool 和 Knowledge。
- 说明无引用时使用空数组、名称不得重复、缺失引用如何被 `validate` 报告。
- 删除“文件合并规则”和所有旧文件迁移内容。
- 入口规则只链接到 Ability 的 `entry` 详解，不在 Node 页面重复维护。

CLI 联动：

- 修正 Node 创建结果、列表字段、切换、删除和校验说明。
- 删除 CLI 中“内嵌提示”“内嵌编排”等词。

验收：

- Node 页面中的每类引用都能跳到对应资源页面。
- 用户能判断哪些字段是角色提示、前置条件和完成条件。

### Phase 3：补齐 Node 可引用的执行资源

#### Task 5：重写 `skill-md.md`

**状态：已完成。**

目标：说明 Skill 何时适用、CLI 创建什么，以及用户如何编写可复用流程。

内容：

- 展示 `skill new` 后的目录和最简 `SKILL.md`。
- 展示完整 frontmatter 与正文示例。
- 解释 `name`、`description` 和正文职责。
- 说明 `scripts/`、`references/`、`templates/`、`assets/` 何时创建。
- 删除 Claude Code 对比、正则和内部规范口吻。
- 链接 Node `skills` 引用规则和 Skill CLI。

验收：

- 用户能从页面独立写出一个可被 Node 引用的 Skill。
- frontmatter 示例可解析，名称与目录一致。

#### Task 6：新建完整的本地 Tool 文档

**状态：已完成。**

目标：将 `tool-py.md` 改写为本地 Tool 的权威文档，并删除空的 `tool-readme.md`。

内容：

- 页面标题改为“本地 Tool 配置”。
- 展示一个 Tool 目录以 `tool.py` 为固定入口，并可包含多个辅助 Python 文件。
- 展示 CLI 创建后的完整 `@tool` 装饰器和入口函数骨架。
- 定义装饰器中的名称、说明、输入输出 schema、超时、重试次数和 capability。
- 明确入口函数与输入输出 schema 的对应关系，以及多文件代码如何组织。
- 说明代码签名、输入输出、错误和依赖要求。
- 权限名称链接到 Policy，安全凭据链接到 Config `env`。
- 删除单独 Tool README 的要求，并清理所有 `tool-readme.md` 链接。

CLI 联动：

- 核对 Tool `new/list/validate/delete` 生成内容和显示字段。
- 修正 CLI 中只生成固定 `tool.py` 或必须 README 的旧说明。

验收：

- 用户能从文档创建包含多个 Python 文件的 Tool。
- `tool.py` 示例、travel demo 和 CLI 生成结果一致。
- 仓库内不再链接 `tool-readme.md`。

#### Task 7：重写 `retrieval-yaml.md`

**状态：已完成。Knowledge 按当前 CLI 的原地引用语义编写。**

目标：让 Knowledge 页面以配置字段为中心，命令流程下沉到 CLI。

内容：

- 解释项目内复制与外部原地引用的使用差异。
- 展示 `knowledge add` 后为单个 Knowledge 自动生成的独立 `retrieval.yaml`。
- 说明 `sources`、`format` 和 `retrieval` 参数的类型、写入方式和规则。
- 说明支持的文件格式、路径可移植性和删除范围。
- 操作步骤链接到 Knowledge CLI，不在资源页重复完整命令输出。
- 说明 Node `knowledge` 如何引用条目名称。

验收：

- 用户能判断文件是否被复制、删除 Knowledge 是否影响外部源。
- 所有 Knowledge 示例与 CLI 和 demo 一致。

### Phase 4：补齐项目级文本与测试资源

#### Task 8：重写 `prompts.md`

**状态：已完成。**

目标：明确项目级 Prompt 的职责，不与 Ability 或 Node Prompt 混淆。

内容：

- 说明唯一项目级 Prompt `prompts/system.md` 的用途与文件位置。
- 解释项目 Prompt 只约束 Manager Agent；Ability 和 Node 的提示分别位于各自 YAML。
- 提供最简与完整文本示例。
- 给出角色、边界、响应要求和信息收集规则的编写原则。
- 说明 Prompt 不保存资源引用、权限或密钥，并链接对应页面。
- 链接 Prompt CLI 的查看、编辑和校验入口。

验收：

- 用户能区分 Manager Agent、Ability 和 Node 三层提示的职责。
- 页面不再引用 Node 的旧 `prompts/` 目录。

#### Task 9：重写 `test-yaml.md`

**状态：已完成。测试字段按当前 CLI 运行器支持范围编写。**

目标：定义可读、可运行的项目测试用例格式。

内容：

- 解释测试用于验证什么，以及文件位置和命名方式。
- 展示 CLI 创建后的最简测试和覆盖 Ability/Node/Tool 的完整示例。
- 定义输入、目标 Ability、期望输出、断言、fixture 或 mock 等最终字段。
- 说明哪些字段由 CLI 生成、哪些需要用户填写。
- 说明测试引用资源名称的规则和缺失引用错误。
- 运行、列表、删除和校验步骤链接到 Test CLI。

验收：

- YAML 示例可解析并与 travel demo 测试一致。
- 用户能理解“测试文件格式”和“执行 test 命令”的职责边界。

### Phase 5：收口索引和 CLI 联动

#### Task 10：清理资源索引与重复页面

内容：

- 更新 `resources/index.md` 的文件树、页面标题和阅读顺序。
- 判断 `index-yaml.md` 是否仍有独立价值；若没有，将有效内容合并进 Plan 或资源索引后删除。
- 删除 `tool-readme.md`。
- 清理已删除页面、旧 Node Markdown、Workflow 和 Tool README 的全部链接。
- 确保 `overview.md`、资源索引和各资源页面形成双向导航。

#### Task 11：最小化修正 CLI

仅处理资源文档改版直接产生的联动：

- 创建命令生成哪些目录和最简文件。
- 自动写入字段与用户填写字段的边界。
- `list`、详情页和校验输出中的字段名称。
- 删除资源时同步清理哪些引用。
- CLI 到字段文档的精确链接。
- 将“开发者”改为直接面向用户的表达。

不在本轮处理 Run、Workspace、Session、发布流程或完整 CLI 信息架构。

---

## 四、每批实施方法

每个 Task 按以下步骤执行：

1. 读取对应资源文档、CLI 小节、travel demo 和相关冲突记录。
2. 列出最终字段、自动生成内容、用户编辑内容和资源引用。
3. 先确认最简示例，再编写完整示例和字段总表。
4. 将详细规则收口到唯一章节，删除重复、历史和内部说明。
5. 只修正与该资源直接相关的 CLI 文案和链接。
6. 检查 YAML/frontmatter、相对链接、标题锚点和术语一致性。
7. 若文档设计与原型不一致，更新 `CONFLICTS.md`，不在本轮修改原型。

建议每完成一个 Task 就单独评审，不把所有资源一次性重写后再统一确认。

---

## 五、整体验收标准

### 内容

- 每类资源都有用途、文件位置、最简内容、完整示例、字段总表和字段详解。
- 自动生成字段、自动同步字段和用户填写字段有清晰区分。
- 不存在旧资源模型、迁移历史、已删除字段或实现讨论。
- 不使用正则表达式代替用户可读规则。
- 不使用无法直接理解的内部术语。

### 一致性

- `overview.md`、资源索引、单项资源文档、CLI 和 travel demo 使用同一资源模型。
- Ability、Node、Skill、Tool、MCP、Knowledge 的名称与引用规则一致。
- capability、凭据和名称规则各有唯一权威页面。
- CLI 生成结果与资源文档中的最简示例一致。

### 技术检查

- `git diff --check` 通过。
- 所有 YAML 代码块可解析。
- 所有 Skill frontmatter 可解析。
- 所有相对链接目标和标题锚点存在。
- 仓库扫描不存在 `ability.md`、Node 旧 Prompt 文件、Workflow、Tool README 等过时链接。
- travel-guide demo 中的资源文件可通过 YAML 校验，并与文档示例字段一致。

### 评审方式

- 第一轮评审：Policy 与 Config。
- 第二轮评审：Ability 与 Node。
- 第三轮评审：Skill、Tool 与 Knowledge。
- 第四轮评审：Prompt、Test、索引和 CLI 联动。

每轮确认后再进入下一轮，避免下层资源依赖尚未稳定的上层字段。
