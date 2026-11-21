# Findings & Decisions

## Requirements

- 细致检索 `docs/cli/` 下 4.1–4.5 文档与原型不一致之处。
- 先完成大体了解和证据收集，再提供执行计划；第二轮按用户确认项修改代码与文档并继续细查。

## Research Findings

- 目标文档为 `docs/cli/4-1-command-system.md`、`4-2-shell-commands.md`、`4-3-common-commands.md`、`4-4-project-commands.md`、`4-5-resource-commands.md`。
- 当前原型的主实现为 `原型/devkit`；`原型/devkit/commands/canonical.py` 明确称其服务于 4.1–4.5。
- `原型/devkit/tests/test_document_contract.py` 与 `test_canonical.py` 是后续核验的优先证据。
- 当前命令事实源是 `原型/devkit/core/spec.py:323` 起的 `CATALOG`，而非 `原型/README.md` / `USAGE.md`；后二者仍混入 `/login`、`/new` 等历史斜杠命令，README 也自称“旧版原型的历史说明”。
- 初步发现文档把多个删除操作写成命令，但 canonical catalog 将删除/重命名设计为 `list` 全屏页的快捷键动作；这是需逐章核对的高风险差异类别。
- 4.1–4.5 的 `run` 属于入口/占位契约，真正 Run 运行态明确由 4.6 和 legacy handler 负责，审计中会避免将 4.6 行为计入本次范围。
- 已在 `原型/` 执行 `PYTHONPATH=. python -m unittest devkit.tests.test_document_contract devkit.tests.test_canonical`：97 项全部通过（约 2 秒）。这确认原型内部契约彼此一致，但不能证明文档样例和描述均已同步。
- `test_canonical.py` 还覆盖了文档未显式列入 4.2 的入口能力：`trismind <path>`、`trismind .`、`--no-init` 和 `demo --setup-only`；需判断为文档遗漏还是有意不公开。
- 已核实列表页实现：`Enter` 与 `Ctrl+V` 都会打开详情，`Ctrl+R` 重命名、`Ctrl+D` 删除；与 4.3 的通用列表说明一致。资源章对多数资源没有重复写出 `Ctrl+R`，但原型已普遍支持重命名，属于功能说明遗漏而不是实现缺失。
- 确认 Workspace 是机器级共享、Session 才按项目过滤，且任何项目都可绑定现有工作区；这与 4.3 的设计意图一致。
- 明确的可见矛盾候选：Knowledge 的命令目录摘要仍称“Copy project files into a Knowledge base”，但服务实现、文档与测试均采用“原地引用，不复制”；`add` 时未给源路径的交互提示又写“inside the project”，但服务和文档均允许项目外绝对路径。
- 确认 MCP 文档第 481 行的“必须以 HTTP 开头”与原型严格只接受 `https://` 相冲突；同段的表格、示例和原型均为 HTTPS，应修正文案为 HTTPS。
- 更正首轮 P0 表述：MCP `add` 已明确支持选择 Remote HTTPS 或 Local stdio，不能将 MCP add 整体判为缺失。仍需在第二轮分别核验 remote headers/auth、local env、discovered tool enable 是否有其他可达入口。
- Tool 的 registry help 摘要称 `list` 列出 local Tools 与 MCP，实际 `_list_items(SCOPE_TOOL)` 仅返回 local Tools，文档正确地要求在 MCP 页 list；应修正 help 文案。
- 用户确认本轮实施方向：Knowledge 改正 Copy 文案；Knowledge 路径应支持项目外绝对路径；MCP 文档改为 HTTPS；Tool `list` 与文档对齐；忽略 P3。
- 第二轮定点核验确认：Tool `list` 不应改成混合展示。`docs/cli/4-5-resource-commands.md:412-423` 明确将本地 Tool 与 MCP 列表分到两个 scope；`tool_service.list_tools()` 返回两组数据只是服务层能力。正确修复是把 `core/spec.py` 的 Tool `list` 摘要改为仅列本地 Tool。
- Knowledge 正文已经明确“原地引用、不复制”并允许项目外绝对路径；偏差仅在命令摘要与缺省路径时的交互提示。
- 新发现：Knowledge handler 支持缺省 name/path 后逐步询问，但 registry 原先将 `<name> <path>` 都标为 required，解析阶段会阻断 handler，导致交互提示成为不可达代码。已决定将用法改为 `add [name] [path]`，并在 4.5 补充省略参数的交互说明。
- 第二轮逐段扫描发现：4.5 各资源页及 4.4 Test 页的“进入后可以使用”清单普遍漏写 `validate`，但 registry 在 Ability、Node、Skill、Tool、MCP、Knowledge、Prompt、Policy、Config、Test 十个资源 scope 都公开该命令，且 4.4 本身说明资源位置可以执行 validate。这是系统性的文档遗漏；Workspace、Session、IDE 不属于 `RESOURCE_SCOPES`，不应补 validate。
- 进一步发现功能候选：4.4 声明在 `Tool ▸` 省略 target 的 `validate` 校验“全部本地 Tool 和 MCP 服务器”，但精确 scope handler `tool_validate()` 当前只调用 `tool_service.validate_tools()`。需核验统一 `validate_scope(SCOPE_TOOL)` 是否已经包含 MCP，再决定修复入口。
- 已确认统一 `validate_scope(SCOPE_TOOL)` 会同时遍历本地 Tool 和 MCP，因此具备文档所需行为。另发现各资源精确 `validate` spec 与统一 `validate` 同名，部分专用 handler 读取 `name` 而 spec 参数叫 `target`；若分发器使用精确 handler，可能导致资源页指定 target 被忽略。下一步核验 dispatch 的实际 handler 选择。
- 调用链核验结果：registry 中所有资源级 `validate` spec 的 handler 都是统一的 `validate`，因此资源页指定 target 与 Tool+MCP 合并校验均按文档工作；`ability_validate()`、`tool_validate()` 等专用方法当前是未被 registry 使用的遗留代码，不计为现行原型偏差。
- 修正后的 canonical/document-contract 回归为 99/99 通过。
- MCP P0 重新定性：`add` 的 Remote HTTPS / Local stdio 选择明确支持；service/config 层也支持 `headers`、`auth`、`env` 和 tool `enabled` 字段，并有测试覆盖凭据环境变量与显式启用。因此不再把这些能力整体判为缺失。CLI add 交互只采集 URL/command，其余字段需通过生成后的 `config.yaml` 配置。
- MCP 仍有原型边界与 CLI 文档描述不一致：文档称 `connect` 会 OAuth/打开浏览器并握手、`discover` 会连接服务器读取清单；service 文件明确说明两者是 deterministic prototype，不打开 socket，connect 只校验环境变量并写 connected，discover 使用原型 catalog。需作为单独差异说明，不与 Remote/Local add 混为 P0。
- 新发现：4.4 的 validate 文档声称“只有新增和修改过的文件会重新检查”，但 `_validate_project_cached()` 仅在完全无变更时复用整份 summary；只要存在任意变更，就重新执行 `validate_project(layout)` 全量校验。输出中的 changed/reused 是指纹比较统计，并非逐文件校验缓存。应修正文档为“无变更时整体验证结果复用”，除非后续要实现真正增量校验。
- 新发现：4.4 submit 步骤写“自上次成功构建后没有改动时复用产物”，但 canonical `submit()` 每次都会调用 `build_service.prepare_build(layout)`，submit service 内也会重新 prepare；没有命中已有 manifest/package 的复用分支。应删除“复用产物”承诺，保留“校验结果可在完全无变更时复用”。
- Policy/Config 的 list/get/set、点号 key、候选全量校验和失败不写入已与 service 实现对齐。Config 对已有字段使用 `coerce_like` 保持类型；Policy 依赖完整 policy validator 约束字段值，未发现新的明确偏差。
- 第三轮发现并修正 4.1 的 Test 操作总表漏写 `validate`；4.4 的 Test 章节及 registry 均已列出。
- 第三轮确认 4.2 的升级承诺与现行入口有差异：文档说 DevKit 和 Agent Core 均升级至最新；`cli.py` 的升级命令只查 `trismind-devkit` 包并升级该包，`AGENT_CORE_VERSION = VERSION`，成功输出把 Core 写为旧值到旧值。当前无法据此保证独立 Core 升级或版本兼容性，需决定以目标产品契约实现升级，或收窄文档承诺。
- 4.3 的登录同样存在原型边界：`services/auth.py` 构造 `.local` 原型 URL，浏览器打开可尝试，但 callback 和账号授权均为模拟。与 MCP connect/discover 一样，应在原型能力边界清单说明，避免误判真实平台联通。

## Technical Decisions

| Decision | Rationale |
|---|---|
| 以可执行入口、canonical 层与测试三者交叉验证 | 单看 handlers 会混入未分发和遗留功能，无法证明用户可达行为。 |

## Issues Encountered

| Issue | Resolution |
|---|---|
| 无 | — |

## Resources

- `docs/plans/2026-10-24-cli-chapter-four-redesign.md`
- `原型/README.md`
- `原型/devkit/commands/canonical.py`
- `原型/devkit/tests/test_document_contract.py`
- `原型/devkit/tests/test_canonical.py`
