# 启动与维护命令

本页介绍三个在终端中直接执行的命令：启动 TrisMind、查看版本和升级。它们不需要先进入项目；进入项目后的命令见[命令体系](4-1-command-system.md#项目开发)。

## 启动 TrisMind

`trismind` 负责打开或创建项目。TrisMind 始终以执行命令时所在的目录为准，不会自动打开上次使用的项目。根据目录的当前状态，会出现两种情况：

- **空目录**：进入项目创建流程，选择一个项目模板后创建新项目。见[在空目录创建项目](#在空目录创建项目)。
- **目录非空**
  - **已有 TrisMind 项目**：直接打开这个项目，进入 `project ▸`。见[打开已有项目](#打开已有项目)。
  - **没有 TrisMind 项目**，TrisMind 不创建也不修改任何文件，而是提示当前目录不是 TrisMind 项目，需要换到空目录或已有项目目录后重新执行。


TrisMind 通过 `trismind/config.yaml` 识别项目。目录中只要存在任意文件或子目录，包括 `.git`、`.DS_Store`、`node_modules`，就不属于空目录。

### 在空目录创建项目

先创建一个空目录并进入，再执行 `trismind`：

```bash
mkdir ~/agents/travel-guide
cd ~/agents/travel-guide
trismind
```

目录为空时，TrisMind 打开项目创建选择区：

```text
┌ Create TrisMind project ───────────────────────────────┐
│                                                       │
│  ● Empty project                                      │
│    最简、可运行的项目                                  │
│                                                       │
│  ○ Travel agent                                       │
│    包含完整资源的旅游攻略示例                          │
│                                                       │
│  Enter create · Esc cancel                            │
└───────────────────────────────────────────────────────┘
```

两种模板适用于不同的起点：

- **Empty project**：生成一个最简、可直接运行的项目骨架，包含最基本的配置文件和一个示例 Agent。适合从零开始搭建自己的项目。
- **Travel agent**：生成一套内容完整的旅游攻略 Agent 示例，包含 Ability、Node、Skill、Tool、Knowledge、Prompt 和测试用例。这是一个可以直接运行的垂类项目，即面向旅游规划这一具体业务场景的完整实现，可以在此基础上修改，快速搭建自己的项目。

用上下方向键选择模板，按 `Enter` 创建，按 `Esc` 取消并退出 TrisMind。取消不会写入任何文件。

创建成功后进入 `project ▸`：

```text
successfully created Empty project
path  /Users/alice/agents/travel-guide

project ▸
```

### 打开已有项目

对已经创建过的项目，进入项目目录后再次执行 `trismind` 即可打开：

```bash
cd ~/agents/travel-guide
trismind
```

TrisMind 识别到目录中的 `trismind/config.yaml`，直接打开项目并进入 `project ▸`。打开项目只读取已有文件，不创建、不覆盖任何内容。

如果目录非空但没有 `trismind/config.yaml`，TrisMind 退出并提示：当前目录不是 TrisMind 项目，请换到空目录创建项目，或进入包含 `trismind/config.yaml` 的已有项目。

## 查看版本

如果需要确认当前安装的 TrisMind 版本，执行：

```bash
$ trismind --version
TrisMind DevKit   0.4.2   0.4.3 available
Agent Core        0.8.4
```

| 输出 | 含义 |
|---|---|
| `TrisMind DevKit` | 命令行产品版本。右侧显示最新版本；已是最新时显示 `up to date`，无法联网检查时显示 `not checked` |
| `Agent Core` | 随产品安装的 Agent 运行时版本 |

如果 `TrisMind DevKit` 显示有新版本，可按[升级](#升级)更新。检查最新版本需要联网；

## 升级

如果需要把 TrisMind 更新到最新版本，执行：

```bash
$ trismind upgrade
current  TrisMind DevKit 0.4.2 · Agent Core 0.8.4
latest   TrisMind DevKit 0.4.3 · Agent Core 0.8.5
upgrading...
done     TrisMind DevKit 0.4.2 → 0.4.3
         Agent Core      0.8.4 → 0.8.5
```

`trismind upgrade` 同时更新 TrisMind DevKit 和 Agent Core，两者都升级到最新的可用版本。新版本兼容此前创建的项目，升级后不需要修改项目文件。

命令先读取当前版本，再检查远端最新版本：

- **有新版本**：下载并替换安装文件，打印升级前后各自的版本。
- **已是最新版本**：打印当前版本并提示 `already up to date`，不下载文件。
- **检查或下载失败**：打印失败发生在哪个阶段和失败原因，返回非零退出码：

```text
$ trismind upgrade
current  TrisMind DevKit 0.4.2 · Agent Core 0.8.4
latest   checking failed
error    cannot reach update server
```

升级只修改 TrisMind 的安装程序，不修改项目文件、工作区或会话。升级失败时保留原版本，不会留下无法启动的半完成安装。升级相关的常见问题见[故障排查](4-7-troubleshooting.md#升级)。

## 下一步

打开或创建项目后，TrisMind 进入 `project ▸`，之后的命令都在Trismind输入框中输入。首次进入时通常先登录账号、准备一个工作区，并按需选择编辑器，见[账号、工作区、会话与编辑器](4-3-common-commands.md)。
