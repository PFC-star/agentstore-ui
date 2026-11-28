# 原型待改清单（文档驱动）

本文件只记录当前文档已经确定、但原型仍需核对或实现的行为。已完成或已被新规范取代的条目不再保留。实现时以 `docs/STYLE.md`、第四章 CLI 文档和资源字段文档为准。

## 输入和校验

- [ ] 所有名称、版本、路径和配置值的输入错误都显示在当前输入框下方，并保留用户已经输入的内容。
- [ ] 输入校验错误不写入普通日志区；修正后错误提示立即消失。
- [ ] Ability、Node、Skill、Tool、MCP、Knowledge、Test、Workspace 和 Session 使用同一套输入错误布局与英文措辞。

## 界面语言

- [ ] 所有用户可见界面文字统一为英文，包括标题、按钮、输入标签、候选说明、确认文字、状态、错误和日志。
- [ ] Demo、空项目模板和所有资源创建模板生成的可见默认内容统一为英文。

## Instructions

- [x] 项目级命令、提示符和目录统一为 `instructions`、`Instructions ▸` 和 `instructions/system.md`。
- [x] Ability 与 Node 的 YAML 字段统一为 `instructions`。
- [ ] 补全、校验、构建、Demo 和迁移代码不再暴露旧版指令名称或旧目录。

## Note 字段

- [x] 快照列表、快照输入和快照记录统一使用 `note`。
- [x] 提交命令使用 `--note "<text>"`，提交记录和错误详情也使用 `note`。
- [ ] 所有用户可见输出不再使用旧提交说明字段名。

## 渐进式输出

- [ ] `validate`、`build`、`submit` 和 `ide` 每完成一个步骤就追加一行输出，不等待整个命令结束后一次性显示。
- [x] 通过状态使用绿色 `✓`，错误状态使用红色 `×`，不使用方框 emoji。
- [x] `build` 只生成并展示 package；项目元数据和资源清单包含在 package 中，不再作为独立产物展示。

## IDE

- [x] `ide` 接受资源目标，不接受用户输入文件路径。
- [x] 支持 `config`、`policy`、`instructions`、`ability.<name>`、`ability.<name>.node.<name>`、`skill.<name>`、`tool.<name>`、`mcp.<name>`、`knowledge.<name>` 和 `test.<name>`。
- [x] 资源目标候选显示在命令提示区，并按当前项目已有资源动态补全。

## 列表和详情

- [x] Workspace、Session、Ability、Node、Skill、Tool、MCP、Knowledge 和 Test 的列表统一使用 `Enter` 打开详情。
- [x] 列表页底部统一显示 `↑↓ select · Enter details · Type to search · Esc close`。
- [x] `Rename` 和 `Delete` 只放在详情页，不在列表页提供独立快捷键。
- [ ] 详情页完成重命名或删除后刷新列表，并保持在原资源管理层级。

## Submit

- [x] `submit` 第一步执行 preflight，再执行校验、构建和上传。
- [x] `--bump patch` 用于兼容修复，`minor` 用于向后兼容的新能力，`major` 用于不兼容变更。
- [x] `--version` 只在需要与既定发布计划精确对齐时使用，并与 `--bump` 互斥。

## 一致性验证

- [ ] 用 Empty project 和 Travel agent Demo 分别走完文档中的创建、编辑、校验、构建、提交前检查和资源详情流程。
- [ ] 为命令候选、输入错误、列表、详情、渐进式输出和确认页建立逐字符快照，覆盖空状态、成功和失败状态。
- [ ] 核对 CLI 自动生成的 YAML、Markdown 和 Python 文件与资源文档示例在字段名、缩进、空格和换行上完全一致。
