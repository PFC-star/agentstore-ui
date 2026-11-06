# shell 命令

## 启动 TrisMind

先进入要使用的目录，再执行：【不细致哈，没有详细解释，第一次读肯定云里雾里，应该是说先创建空目录，链接到### 在空目录创建项目或者进入已有trismind项目的目录 链接到###打开已有trismind项目】


TrisMind 始终使用当前目录，不会自动打开上次使用的项目。【这个删掉，因为下面已经说了】

| 当前目录 | 结果 |【这个删掉，因为下面已经说了】
|---|---|
| 存在 `trismind/config.yaml` | 直接打开已有项目，进入 `project ▸` |
| 目录为空 | 进入项目创建选择区 |
| 目录非空，但没有 `trismind/config.yaml` | 不写入任何内容，提示当前目录不是 TrisMind 项目 |

项目识别只检查 `trismind/config.yaml`。目录中只要存在任意文件或子目录，包括 `.git`、`.DS_Store`、`node_modules`，就不属于空目录。

### 在空目录创建Trismind项目

```bash
mkdir ~/agents/travel-guide
cd ~/agents/travel-guide
trismind
```

空目录执行 `trismind` 后，会出现项目创建选择区：

```text
┌ Create TrisMind project ───────────────────────────────┐
│                                                       │
│  ● Empty project                                      │
│    最简、可运行的项目                   │
│                                                       │
│  ○ Travel agent                                       │
│    包含完整资源的旅游攻略示例                         │
│                                                       │
│  Enter create · Esc cancel                            │
└───────────────────────────────────────────────────────┘
```

这是独立的选择区，不显示普通命令输入框。上下方向键选择项目类型，`Enter` 创建，`Esc` 取消并退出 TrisMind。取消不会写入任何文件。【这个删掉，很奇怪放到这里】
【应该要介绍Empty project  最简、可运行的项目适合您从零开始完善项目，
还有Travel agent等模板生成一套内容完整、可以直接运行的垂类（解释一下）项目，可基于此修改快速搭建您的项目】


创建成功后进入 `project ▸`：

```text
successfully created Empty project
path  ~/agents/travel-guide

project ▸
```
### 打开已有trismind项目

【描述进入到之前已经创建好的项目，例如~/agents/travel-guide，执行trismind，则会启动项目啥的

【这个地方需要举例子哇，命令行
```bash
cd ~/agents/travel-guide
trismind
```】

如果目录非空且不存在t`trismind/config.yaml`TrisMind 不创建或覆盖任何内容，而是退出并提示：】



```text【这个不用写出来，而是融合到上面那句话里面去】
This directory is not a TrisMind project.

Use an empty directory to create a project, or enter an existing
TrisMind project containing trismind/config.yaml.
```

此时可以新建一个空目录，也可以 `cd` 到已有项目后重新执行 `trismind`。【这个删掉】

## 查看版本

【每个命令需要首先说一下大概的含义吧，例如如果想要查看当前trismind版本，则通过执行】
```bash
$ trismind --version
TrisMind DevKit   0.4.2 【补一个显示，是否最新版】
Agent Core        0.8.4
```

| 输出 | 含义 |
|---|---|
| `TrisMind DevKit` | 命令行产品版本 |【补一个说明，是否是最新版 lastest version等，如果不是，则超链接到下面的##升级】
| `Agent Core` | 随产品安装的 Agent 运行时版本 |

该命令不读取项目文件，在任何目录执行结果都相同。打印版本后立即退出。

## 升级


【同理，每个命令需要首先说一下大概的含义吧，例如如果想要升级trismind为最新版本，则通过执行下面，会同时更新devkit和core，且需要说明会默认更新到最新版本，最新版本会兼容之前的版本等等】
```bash
$ trismind upgrade
current  0.4.2 【这个版本log需要向trismind --version那边看齐，同时要有TrisMind DevKit和Agent Core 的upgrade】
latest   0.4.3
upgrading...
done     0.4.2 → 0.4.3
```

`trismind upgrade` 先读取当前版本，再检查远端最新版本：

- 有新版本：下载并替换安装文件，打印升级前后的版本。
- 已是最新版本：打印当前版本和 `already up to date`，不下载文件。
- 检查或下载失败：打印失败阶段和原因，返回非零退出码。【升级问题见[故障排查](4-7-troubleshooting.md#升级)。这个东西放到这一块，你自己组织一下哈】

升级只修改 TrisMind 的安装程序，不修改项目文件、工作区或会话。升级失败时保留原版本，不留下无法启动的半完成安装。

 


