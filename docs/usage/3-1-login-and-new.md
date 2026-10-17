---
title: 登录与初始化
description: 一打开 Trismind 时怎么拿账号、怎么从当前目录起一个可跑的 Agent 项目。
---

# 登录与新建项目


## 登录

打开终端，进到你想存放 Agent 项目的位置，启动 DevKit：

```bash
mkdir -p ~/jobs/agents/travel-ppt-agent && cd ~/jobs/agents/travel-ppt-agent
trismind
```

在 `project ▸` 里敲：

```
login
```

浏览器会跳网页登录，完成后回到 Trismind 提示登录成功，帐号钉到本机。

## 初始化项目

在 `project ▸` 里输入：

```
init
```

进入 `init` 向导后会先选模板。一般选 **full** 即可。

| 模板    | 会有                                              | 适用场景                                              |
| ------- | ------------------------------------------------- | ----------------------------------------------------- |
| minimal | `metadata.yaml` + `trismind/` + `test/`            | 只需要一个可调用的 Agent，不要 skill / tool / prompt / node |
| full    | minimal 全部 + `skills/ tools/ prompts/ knowledge/` | 标准 Agent Package，新手默认选这个                       |
| empty   | 仅 `metadata.yaml` + `trismind/`                    | 纯空壳，适合手写一切骨架                                |

确认模板后 DevKit 会直接在当前目录生成骨架。

### 项目目录树

**Agent 的搭建本质是完善这棵目录树里各类资源页**。初始化后大致是这样（full 模板）：

```
travel-ppt-agent/
├── metadata.yaml               # 产品名片
├── trismind/
│   ├── config.yaml             # Agent 主配置
│   └── policy.yaml             # 权限治理
├── prompts/
│   ├── system.md               # 主 Agent 系统提示
│   └── requirements.md         # 主 Agent 需求收集模板
├── skills/
│   └── <skill>/SKILL.md        # 后续用 skill new <name> 建
├── tools/
│   └── <tool>/tool.py + tool.yaml
│   └── mcp/<name>/config.yaml  # MCP 服务配置
├── knowledge/
│   └── retrieval.yaml          # 检索配置
├── nodes/
│   └── <id>/node.yaml          # 子 Agent 定义
├── workflows/
│   └── <id>.yaml               # Workflow 定义
├── workspace/                  # 运行时读写用，跑 run 会建
└── test/
    └── *.test.yaml
```

👉 **每类资源页的详细字段与写法，见 4.3 资源层命令 与第 5 章字段字典**。

---

## 小结

| 命令 | 干了什么 |
|---|---|
| `login` | 绑定开发者帐号 |
| `init` | 把当前目录初始化成 Agent Package |

下一章是 3.2 设计 Agent：真正动手写你的 prompts、skills、tools、nodes、workflows 之前，先想清楚职责拆解 —— 也就是你要拆出**几个 Node / 一条 Workflow / 哪些 skill / tool / policy 红线**。
