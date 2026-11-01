# 第四章 CLI 命令 · 大纲 v2

> 标注用【】写在行内即可。

## 写作思路

- 参考 Claude Code `Commands` / `CLI reference` 的组织方式：先说清命令在哪里执行、怎么识别、怎么读，再给完整参考。
- 不再解释"页面层级""全局层"这类内部概念，改用**命令可用范围**描述（默认全部可用 / 仅项目内 / 仅某资源页内）。
- 命令分三类：**通用命令**、**项目命令**、**资源管理命令**。
- 副作用不单独成章，写在各条命令下面，用叙述句，例如"`new` 会在 `abilities/<id>/nodes/` 下新建 `<node_id>/` 目录"。
- 每条命令统一给出：语法、参数、前置条件、交互、成功后变化、错误、副作用。
- 细节下沉到各资源分册，正文只保留概览与链接。

## 目录结构

```text
docs/cli/
├── 4-1-command-system.md        命令体系
├── 4-2-common-commands.md       通用命令
├── 4-3-project-commands.md      项目命令
├── 4-4-resource-commands.md     资源管理命令（总览 + 导航）
├── resources/
│   ├── ability.md
│   ├── node.md
│   ├── skill.md
│   ├── tool.md
│   ├── mcp.md
│   ├── knowledge.md
│   ├── prompt.md
│   ├── policy.md
│   └── config.md
├── 4-5-run.md                   运行（本轮不写）
└── 4-6-troubleshooting.md       故障排查
```

---

## 4.1 命令体系

写"怎么用命令"，不写具体命令清单。

1. **两种执行环境**
   - 终端命令：`trismind`、`trismind --version`、`trismind upgrade`
   - 进入 TrisMind 后输入的命令

2. **命令分类总表**（本页核心表）

   | 分类 | 作用 | 可用范围 | 详见 |
   |---|---|---|---|
   | 通用命令 | 账号、工作区、会话、编辑器、返回 | 多数位置可用 | 4.2 |
   | 项目命令 | 校验、测试、构建、提交 | 项目内 | 4.3 |
   | 资源管理命令 | 创建与维护 Ability / Node / Skill 等 | 对应资源页内 | 4.4 |

3. **语法约定**
   - `<arg>` 必填、`[arg]` 可选、`<a|b>` 枚举、`--flag <value>` 选项
   - 普通命令直接输入命令名；Run 层命令带 `/`
   - 命令只在输入开头识别，其后为参数

4. **输入前缀**
   - `@path` 引用项目内文件
   - `!command` 在项目目录执行本地命令
   - 已删除 `#memo`

5. **交互与取消**
   - 何时进入选择/确认状态
   - 选项与文本输入的确认、取消
   - 取消后不产生任何修改
   - 命令历史不记录被面板接管的输入

6. **退出**
   - 资源页 `exit` 回到进入前的位置
   - 项目内 `exit` 直接退出 TrisMind
   - `Ctrl+D` 直接退出

7. **读懂一条命令说明**：说明本手册每条命令描述的固定字段含义，便于跳到任意页直接查。

8. **查错入口**：出错时先看 4.6。

---

## 4.2 通用命令

- `help`
- `login`
- `logout`
- `workspace`
- `session`
- `ide`
- `exit`

写作要点：

- 先给一张总表（命令 / 作用 / 可用范围 / 示例）。
- 每条命令展开：语法、无参数行为、交互、结果、错误、副作用。
- Workspace 单独展开子命令：`list`、`new`、`snapshot`、`revert`、`diff`、`delete`；说明三种模式差异，以及回滚、删除这类不可撤回操作的影响范围。
- Session：`list`、`delete`。
- IDE：`ide` 与 `ide <file>`、`status`、`config`。
- 每条命令的错误直接链接到 4.6 对应锚点。

---

## 4.3 项目命令

- `validate`
- `test`
- `build`
- `submit`

`init` 删除。

写作要点：

**validate**

- 校验范围：全项目 / 某类资源 / 单个资源
- 结果分级：error / warning / info
- 明确哪些情况不告警：未使用 MCP、未使用 Skill、未使用 Tool、资源未声明时都不产生 warning
- 明确哪些情况必须报错：声明了引用但目标不存在、字段类型错误、枚举非法、必填缺失、路径越界
- 只有 error 阻止 build，warning 不阻止
- 系统字段的格式规范统一收口，各资源分册只引用不重复

**test**（项目内入口，`test` 页自身命令也在这里写，不进资源分册）

**build**

- 构建前执行的校验
- blocker 与 warning 的处理差异
- 生成哪些文件、覆盖哪些生成目录
- 不会修改哪些源文件

**submit**

- 登录与在线前置条件
- 版本与说明参数
- preflight 项
- 提交后的状态
- 外部副作用与不可撤回说明

---

## 4.4 资源管理命令（总览）

本页只做资源模型与导航，每条资源一个分册。

- 资源清单与目录
- 项目级资源与 Ability 内资源的归属关系
- 资源命令的共同形式：查看、修改、校验、删除
- 共同校验规则链接
- 分册入口表

### 资源与配置文件位置

```text
trismind/
  config.yaml
  policy.yaml
abilities/
  <ability_id>/
    ability.yaml
    ability.md
    nodes/
      <node_id>/
        node.yaml
        prompt.md
        description.md
        dod.md
skills/
  <skill_id>/SKILL.md
tools/
  <tool_id>/tool.py
  mcp/<server>/config.yaml
knowledge/
  retrieval.yaml
  ...
prompts/
  system.md
test/
  *.test.yaml
```

- Node 的配置在所属 Ability 目录下，不再集中存放。
- 不同 Ability 可以对同名 Node 做各自配置。
- Node 可被其它 Ability 按需引入，引入方式与限制在 `node.md` 说明。

### 分册

| 分册 | 内容 |
|---|---|
| `resources/ability.md` | Ability 定义、prompt、入口 Node、能力模式与 Ultra 模式 |
| `resources/node.md` | Node 字段、入口条件、产物依赖、Node 引入 |
| `resources/skill.md` | Skill 目录与命令 |
| `resources/tool.md` | Tool 目录与命令 |
| `resources/mcp.md` | MCP 配置、注册、发现、连接 |
| `resources/knowledge.md` | 知识源与检索配置 |
| `resources/prompt.md` | 主 Agent prompt |
| `resources/policy.md` | 权限策略 |
| `resources/config.md` | 配置读写 |

> 资源分册文件名与真实配置文件名对应：一个文件写一份配置，相近的放同一小目录。

---

## 4.5 运行

本轮不写，也不沿用旧内容。

---

## 4.6 故障排查

- 开头给"症状 → 去哪一节"路由表
- 主体按错误类型分组：命令不可用、字段校验失败、资源引用缺失、构建被阻断、工作区限制、MCP 连接、提交失败
- 每条包含：看到的提示、含义、处理方式、相关命令
- 前面各章的命令错误都链接到这里的锚点

---

## 已确认

1. 第三类命令命名为 **资源管理命令**。
2. 每个 Ability 各自持有 Node，不建立 Node 共享机制。
3. `config` 只提供 `list` / `get` 两种查看方式，不再增加其它查看入口。

---

## 待确认

- 无

