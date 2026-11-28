---
title: 安装、登录与初始化项目
description: 安装 DevKit、绑定账号、把当前目录初始化成一个可跑的 Agent 项目。
---

# 安装、登录与初始化项目

## 安装

打开终端，运行对应系统的命令。安装过程不显示进度，完成后新开一个终端窗口验证。

**macOS / Linux / WSL**：

```bash
curl -fsSL https://agent-store.local/install.sh | bash
```

**Windows PowerShell**（提示符显示 `PS C:\`）：

```powershell
irm https://agent-store.local/install.ps1 | iex
```

**Windows CMD**（提示符显示 `C:\`，没有 `PS`）：

```bat
curl -fsSL https://agent-store.local/install.cmd -o install.cmd && install.cmd && del install.cmd
```

> 如果 PowerShell 里提示 `The token '&&' is not a valid statement separator`，说明你在 PowerShell 里用了 CMD 命令；如果 CMD 里提示 `'irm' is not recognized`，说明你在 CMD 里用了 PowerShell 命令。

安装完成后，打开一个新终端窗口，验证安装是否成功：

```bash
trismind --version
```

该命令会打印一个版本号

## 登录

进到你想存放 Agent 项目的位置，启动 DevKit：

```bash
mkdir -p ~/jobs/agents/travel-guide && cd ~/jobs/agents/travel-guide
trismind
```

在 `project ▸` 里输入：

```
login
```

浏览器跳转网页登录，完成后回到 Trismind，提示登录成功，账号绑定到本机。

## 初始化项目

在 `project ▸` 里输入：

```
init
```

进入向导后先选模板，一般选 **full** 即可。

| 模板 | 会生成 | 适用场景 |
|---|---|---|
| minimal | `trismind/` + 一个基础 Ability + `test/` + `workspace/` | 只要一个可调用的 Agent，不要额外 Skill、Tool 和 Knowledge |
| full | minimal 全部 + `skills/`、`tools/`、`instructions/`、`knowledge/` | 标准 Agent Package，默认选这个 |
| empty | 仅 `trismind/config.yaml` 和 `trismind/policy.yaml` | 空壳，手写资源骨架 |

确认模板后，DevKit 在当前目录生成骨架。

### 项目目录树

Agent 的搭建就是完善这棵目录树里各类资源页。初始化后（full 模板）大致如下：

```
travel-guide/
├── trismind/
│   ├── config.yaml             # 主配置，含 metadata（产品名片）
│   └── policy.yaml             # 权限治理
├── instructions/
│   └── system.md               # Manager Agent 角色和行为
├── abilities/
│   └── <ability-name>/
│       ├── ability.yaml        # Ability 定义、Node 清单和执行规则
│       └── nodes/
│           └── <node-name>/node.yaml
├── skills/
│   └── <skill-name>/SKILL.md   # 进入 Skill 页后 new <name> 创建
├── tools/
│   ├── local/<tool-name>/
│   │   └── tool.py             # Tool 入口、schema 和运行限制
│   └── mcp/<server-name>/config.yaml
├── knowledge/<knowledge-name>/
│   └── retrieval.yaml          # 当前 Knowledge 的检索配置
└── test/
    └── *.test.yaml
```

> 每类资源页的字段与写法见 [第 4 章 CLI 命令](../cli/4-5-resource-commands.md) 与 [资源页总目录](../resources/index.md)。

---



下一章 [3.2 设计 Agent](3-2-design-agent.md)：真正写 Ability、Node、Skill、Tool 和 Instructions 之前，先想清楚职责拆解。
