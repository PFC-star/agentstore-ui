# DevKit 原型使用指南

## v0.4.2 当前说明

> 本文件已切换到当前原型主路径。历史 `/plan`、`/mcp`、`append/write`、`user_interaction`、`mcp_call` 示例仅保留在标记为 LEGACY 的验证指南中。

## 问题修复总结（2026-06-01）

### 已修复的问题

1. **Rich 样式语法错误** ✓
   - 问题：`MissingStyle: color(#e5eefc)` 导致布局崩溃
   - 修复：改用 Rich 标准颜色名称

2. **输入卡住问题** ✓
   - 问题：按 Esc 进入 NORMAL 模式后输入被禁用
   - 修复：禁用 NORMAL 模式切换，Esc 只用于取消 wizard

3. **Waterfall trace 播放卡住** ✓
   - 问题：`/run` 命令使用定时器播放 trace，导致界面卡住
   - 修复：改为一次性输出所有 trace，不使用定时器

4. **状态持久化问题** ✓
   - 问题：旧状态文件可能导致启动异常
   - 修复：提供重置脚本 `reset_and_test.sh`

## 快速开始

### 1. 重置状态（如果遇到问题）

```bash
cd /Users/amstroy/Downloads/AgentStore/原型
./reset_and_test.sh
```

### 2. 启动原型

```bash
cd /Users/amstroy/Downloads/AgentStore/原型
source venv/bin/activate
python devkit_prototype.py
```

### 3. 首次使用流程

启动后，你会看到欢迎界面：

```
TrisMind DevKit v0.5.1

DevKit 是 TrisMind Agent Store 的本地开发台。三个核心概念：

  Agent      一个可被调用的智能体，定义于 agent.yaml
  Session    一次连续对话的上下文（可恢复）
  Workspace  一次运行的产物目录（可追加或重写）

下一步：
  /login     连接到开发者中心
  /new       新建 Agent 项目
  /help      查看完整命令

-- INSERT --   /cmd  ·  ?ai  ·  @file  ·  !bash  ·  Esc for NORMAL
```

#### 步骤 1：登录

在输入框输入：
```
/login alice
```

你会看到：
```
✓ login.ok

  account    alice@example.com
  online     true

Suggested:
  /new       新建项目
  /open      打开最近项目
```

#### 步骤 2：新建项目

输入：
```
/new
```

系统会启动向导，依次提示输入：

1. **项目名称**：
   ```
   project name ▸ （Enter 接受默认 / Esc 取消）
   ```
   输入：`test-agent`，按 Enter

2. **项目路径**：
   ```
   project path ▸ （Enter 接受默认 / Esc 取消）
   ```
   输入：`~/test-agent`，按 Enter

3. **模板选择**：
   ```
   template ▸ （Enter 接受默认 / Esc 取消）
   ```
   输入：`basic`，按 Enter

完成后会看到：
```
✓ new.done

  test-agent
  ~/test-agent
  template: basic

Suggested:
  /edit agent.yaml   编辑 agent 配置
  ?设计这个 agent    让 AI 帮你设计
  /help             查看更多命令
```

#### 步骤 3：环境自检

输入：
```
/doctor
```

会看到：
```
doctor.check

  ✓ agent.yaml exists
  ✓ skills/ directory
  ✓ tools/ directory
  ⚠ no test cases found

  warnings   1
  errors     0

Suggested:
  /run "<prompt>"   开始运行
  /test new         创建测试用例
```

#### 步骤 4：运行 Agent

输入：
```
/run "hello"
```

会看到 Waterfall trace 输出：
```
run.start
  session    sess_001
  workspace  ws_001 (versioned)
  prompt     hello

[00:00.112] ▸ session_start   7ms
[00:00.158] ✓ prompt_rendered   layers=4 tokens=1.2k
[00:00.347] ✓ knowledge_retrieval   top_k=8 hits=6
[00:01.500] ✓ tool.web_search   hits=8
[00:02.800] ✓ skill.research_report   1.4s
[00:03.000] ✓ artifact.write   workspace/output/report.md  18.4 KB
[00:13.500] ✓ run.done   duration=13.5s  tokens=4,820  cost=$0.06

✓ Run completed

  Artifacts: 1
    workspace/output/comparison-table.md  (2.1 KB)

Suggested:
  /artifacts   查看产物
  /test new    固化测试用例
  /diff        审查改动
```

#### 步骤 5：查看产物

输入：
```
/artifacts
```

会看到：
```
artifacts

  workspace/output/
    comparison-table.md   2.1 KB   2026-06-01 10:30

  total   1 file   2.1 KB

Suggested:
  /test new   固化测试用例
  /diff       审查改动
```

#### 步骤 6：运行测试

输入：
```
/test
```

会看到：
```
test.run

  ✓ test_agent_yaml_valid
  ✓ test_skills_loadable
  ✗ test_output_format
    AssertionError: expected 'markdown' got 'json'

  passed   2
  failed   1

Suggested:
  /edit tests/test_output.py   修复失败的测试
  /run "fix test"              让 AI 修复
```

#### 步骤 7：提交审核

输入：
```
/submit
```

会看到：
```
submit.start

  version ▸ （Enter 接受默认 / Esc 取消）
```

输入版本号（如 `0.1.0`），按 Enter

```
  note ▸ （Enter 接受默认 / Esc 取消）
```

输入提交说明（如 `初始版本`），按 Enter

```
✓ submit.done

  submission   sub_001
  version      0.1.0
  queue        std (预计 4-8h)

Suggested:
  /review --watch   实时查看审核进度
```

#### 步骤 8：查看审核状态

输入：
```
/review
```

会看到：
```
Review: sub_001

  project    test-agent
  version    0.1.0
  status     pending_review
  submitted  2026-06-01 10:35

Suggested:
  /review --watch   自动刷新
```

## 其他常用命令

### AI 提案

有三种方式触发 AI 提案：

1. 使用 `/ai` 命令：
   ```
   /ai "设计一个竞品分析 agent"
   ```

2. 使用 `?` 前缀：
   ```
   ?设计一个竞品分析 agent
   ```

3. 直接输入文本（INSERT 模式）：
   ```
   设计一个竞品分析 agent
   ```

AI 会生成提案，然后你可以：
- `/apply` - 应用提案
- `/discard` - 放弃提案
- 按 `Esc` - 放弃提案

### 查看状态

```bash
/status    # 查看完整状态
/context   # 查看 session ctx/cost
/help      # 查看所有命令
/version   # 查看版本
```

### 清空屏幕

```bash
/clear     # 清空 stream
```

### 退出

```bash
/exit      # 退出
# 或按 Ctrl+C
```

## 键盘快捷键

- `Enter` - 提交命令
- `Esc` - 取消 wizard / 放弃 pending proposal
- `Shift+Tab` - 切换 PLAN 模式（只读浏览）
- `Ctrl+C` - 退出

## 界面说明

### Topbar（顶部状态条）

显示两行信息：

**第一行**：
- 项目名称（青色）
- Session ID
- Workspace ID 和模式
- 审核状态（如果有）

**第二行**：
- 在线状态（绿色 Online / 红色 Offline）
- 账号信息
- IDE 连接状态
- Context 使用百分比
- 累计成本

### Stream（消息流）

显示所有命令输出和系统消息。

### Statusbar（底部状态条）

显示当前模式和提示：
- `-- INSERT --`（绿色）：输入模式
- `-- PLAN --`（黄色）：只读浏览模式

### Inputbar（输入框）

显示提示符 `devkit ▸` 和输入框。

## 故障排除

### 问题：界面卡住，无法输入

**解决方法**：
1. 按 `Ctrl+C` 退出
2. 运行重置脚本：
   ```bash
   ./reset_and_test.sh
   ```
3. 重新启动原型

### 问题：Wizard 无法取消

**解决方法**：
- 按 `Esc` 取消 wizard
- 如果无效，按 `Ctrl+C` 退出，重新启动

### 问题：命令没有反应

**检查**：
1. 确保在 INSERT 模式（底部显示绿色 `-- INSERT --`）
2. 确保命令以 `/` 开头（如 `/login`）
3. 检查是否满足命令的前置条件（如 `/run` 需要先登录和打开项目）

### 问题：Rich 样式错误

**已修复**：v0.5.1 版本已修复所有样式错误。如果仍有问题：
```bash
pip install --upgrade rich textual
```

## 测试脚本

### 测试启动

```bash
python test_startup.py
```

应该看到：
```
✓ 模块加载成功
✓ 没有语法错误
✓ Rich 样式语法正确

可以运行: python devkit_prototype.py
```

### 自动化测试

```bash
python auto_test.py
```

应该看到：
```
=== DevKit 原型自动化测试 ===

✓ 模块加载
✓ AppState 创建
✓ 状态保存
✓ 状态加载
✓ 项目添加
✓ 项目查询

结果: 6 通过, 0 失败

✓ 所有测试通过！原型可以正常使用。
```

## 注意事项

1. **所有数据都是 mock**：除了状态持久化，其他操作不会真实修改文件系统
2. **Waterfall 只有折叠态**：目前只能看到 OP 序列，无法展开查看详情
3. **NORMAL 模式暂时禁用**：避免输入卡住问题
4. **状态持久化**：状态保存在 `~/.devkit_prototype_state.json`

## 下一步开发

参见 `.plans/devkit-prototype-260601/findings.md`：

- **Phase 1**：补充 /edit, /skill new, /tool new, /prompt new, /diff 命令
- **Phase 2**：补充 /rewind, /resume 命令
- **Phase 3**：配置管理、离线模式、命令补全 UI

## 反馈

如有问题，请查看：
- `README.md` - 基础说明
- `.plans/devkit-prototype-260601/findings.md` - 详细分析
- `.plans/devkit-prototype-260601/task_plan.md` - 开发计划
