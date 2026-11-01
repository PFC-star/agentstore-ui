---
title: run 层命令
description: 运行 Agent 时（角标 sess(XXX) ▸）可用的命令，唯一带 / 前缀的层，含调试键位。
---

# run 层命令

run 层是唯一用 `/` 前缀的层：

| 命令 | 描述 | 示例 |
|---|---|---|
| `/help` | 列出 run 层命令 | `/help` |
| `/mode` | 切换运行模式（auto / specialized） | `/mode specialized` |
| `/switch` | 切换会话 | `/switch` |
| `/exit` | 结束本次运行，退回 project 层 | `/exit` |

## 输入前缀

在 run 层输入 prompt 时，可用前缀引用外部内容：

| 前缀 | 作用 | 示例 |
|---|---|---|
| `@file` | 引用文件内容 | `@brief.pdf 整理要点` |
| `!bash` | 执行本地命令并取输出 | `!ls -la` |
| `#memo` | 记一条会话备忘 | `#memo 客户偏好落地页` |

## 调试

运行中按 `F9` 进入调试。调试期间角标仍是 `sess(XXX) ▸`，不变化：

| 键位 | 作用 |
|---|---|
| `F9` | 设置断点 / 进入调试 |
| `F10` | 单步跳过（step over） |
| `F11` | 单步进入（step into） |
| `Shift+F5` | 退出调试 |

> TODO：何时进入、如何退出的完整流程，待补充。
