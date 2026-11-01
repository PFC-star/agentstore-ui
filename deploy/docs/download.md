---
title: 下载与安装
description: 下载 TrisMind DevKit 0.6.1 wheel 与源码发布包，安装成 trismind 命令。
hide:
  - toc
---

# 下载与安装

当前版本 **0.6.1**。公网演示 <https://devkit.amstroy.com.co/> 运行的是同一个 wheel 包。

## 下载文件

| 文件 | 用途 |
| --- | --- |
| [trismind_devkit-0.6.1-py3-none-any.whl](https://amstroy.com.co/download/trismind_devkit-0.6.1-py3-none-any.whl) | 直接安装的 Python wheel |
| [trismind-devkit-0.6.1.tar.gz](https://amstroy.com.co/download/trismind-devkit-0.6.1.tar.gz) | 源码发布包，含 `install.sh`、文档与 wheel |
| [SHA256SUMS](https://amstroy.com.co/download/SHA256SUMS) | 两个产物的校验和 |

校验：

```bash
curl -fsSLO https://amstroy.com.co/download/SHA256SUMS
shasum -a 256 -c SHA256SUMS
```

## 安装 wheel（推荐）

```bash
curl -fsSLO https://amstroy.com.co/download/trismind_devkit-0.6.1-py3-none-any.whl
uv tool install ./trismind_devkit-0.6.1-py3-none-any.whl
trismind --version
```

没有 `uv` 时，也可以用 `pipx install ./trismind_devkit-0.6.1-py3-none-any.whl`，或在一个独立虚拟环境中 `pip install`。

## 安装源码发布包

```bash
curl -fsSLO https://amstroy.com.co/download/trismind-devkit-0.6.1.tar.gz
tar xzf trismind-devkit-0.6.1.tar.gz
cd trismind-devkit-0.6.1
bash install.sh
trismind --version
```

`install.sh` 会创建 `~/.local/share/trismind/venv`，并在 `~/.local/bin/trismind` 建立命令入口。如果 `~/.local/bin` 不在 `PATH`，按脚本提示加入 shell 配置。

## 启动

安装完成后，在空目录生成并打开旅游攻略 Demo：

```bash
mkdir -p ~/agents/travel-demo && cd ~/agents/travel-demo
trismind demo
```

在空目录创建最小项目：

```bash
mkdir -p ~/agents/my-agent && cd ~/agents/my-agent
trismind
```

打开已有项目：

```bash
cd ~/agents/travel-demo
trismind
```

启动规则、Demo 生成和迁移说明见[快速开始](GETTING-STARTED.md)与[安装成 trismind 命令](INSTALL-PACKAGE.md)。
