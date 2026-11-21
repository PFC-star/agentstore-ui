---
title: 安装
description: 安装 TrisMind DevKit 0.6.2 并启动 Demo。
hide:
  - toc
---

# 安装 TrisMind DevKit

```bash
curl -fsSLO https://amstroy.com.co/download/trismind_devkit-0.6.2-py3-none-any.whl
uv tool install ./trismind_devkit-0.6.2-py3-none-any.whl
trismind version
```

输出应为：

```text
TrisMind DevKit   0.6.2   not checked
Agent Core        0.6.2
```

右侧 `not checked` 表示当前未联网检查最新版本；联网且已是最新时显示 `up to date`，有更新时显示最新版本号和 `available`。版本输出规则见 [4.2 shell 命令](cli/4-2-shell-commands.md#查看版本)。

如果机器上已有旧版本，可以加 `--force`：

```bash
uv tool install --force ./trismind_devkit-0.6.2-py3-none-any.whl
```

## 启动 Demo

```bash
mkdir -p ~/agents/travel-demo && cd ~/agents/travel-demo
trismind demo
```
