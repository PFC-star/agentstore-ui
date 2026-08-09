# DevKit 原型代码审查 - Findings

**日期**: 2026-06-01  
**审查对象**: `/Users/amstroy/Downloads/AgentStore/原型/devkit_prototype.py` (54KB)  
**目标**: 评估现有代码完整性，界定 MVP 范围，规划补充工作

---

## 1. 整体评估

### 1.1 代码结构 ✓

原型采用 **Textual TUI 框架**，结构清晰：

- **数据模型**: `AppState` 类（用户、项目、session、workspace、资源、提案、提交）
- **UI 组件**: `Topbar`, `Stream`, `Statusbar`, `Input`（四区布局）
- **命令系统**: 23 个已注册命令，基于 `Command` 类和 `Handlers` 类
- **状态持久化**: `~/.devkit_prototype_state.json`

### 1.2 依赖管理 ✓

- 已创建虚拟环境: `原型/venv/`
- 已安装依赖: `textual>=0.47.0`, `rich>=13.7.0`
- 可正常启动（需在虚拟环境中运行）

### 1.3 核心功能覆盖

| 功能域 | 状态 | 说明 |
|--------|------|------|
| 用户认证 | ✓ 完整 | login/logout/register（mock） |
| 项目管理 | ✓ 完整 | new/open/delete/init |
| 环境自检 | ✓ 完整 | doctor（显示 errors/warnings） |
| AI 提案 | ✓ 完整 | ai/apply/discard（mock 提案生成） |
| Agent 执行 | ⚠️ 部分 | run（生成 mock waterfall），但缺少展开交互 |
| 产物查看 | ✓ 完整 | artifacts（列出文件） |
| 测试运行 | ✓ 完整 | test（mock 结果） |
| 提交审核 | ✓ 完整 | submit/review（mock 审核流程） |
| 文件编辑 | ✗ 缺失 | 无 /edit 命令 |
| 改动对比 | ✗ 缺失 | 无 /diff 命令 |
| 资源生成 | ✗ 缺失 | 无 /skill new, /tool new, /prompt new |
| 配置管理 | ✗ 缺失 | 无 /env set, /mcp add, /mcp auth |
| 高级功能 | ✗ 缺失 | 无 /rewind, /resume, /offline |

---

## 2. 已实现的命令（23个）

### 2.1 用户认证（3个）
- `login` - 登录（mock，设置 username 和 is_logged_in）
- `logout` - 登出（清除用户状态）
- `register` - 注册（mock，直接登录）

### 2.2 项目管理（4个）
- `new` - 新建项目（向导：name → path → template）
- `open` - 打开项目（列出最近项目或打开指定项目）
- `delete` - 删除项目（仅从 recent 列表移除）
- `init` - 补齐项目骨架（生成 skills/tools/prompts/tests 目录）

### 2.3 开发流程（9个）
- `doctor` - 环境自检（显示 errors/warnings）
- `ai` - AI 提案（根据 prompt 关键词生成 mock 提案）
- `apply` - 应用 pending 提案（materialize 到文件系统）
- `discard` - 放弃 pending 提案
- `run` - 运行 Agent（生成 mock waterfall trace）
- `artifacts` - 查看产物（列出 artifacts/ 目录）
- `test` - 运行测试用例（mock 结果）
- `submit` - 提交审核（生成 submission 记录）
- `review` - 查看审核状态（显示反馈）

### 2.4 辅助命令（7个）
- `status` - 状态摘要（项目、session、workspace）
- `context` - session ctx/cost（显示上下文和成本）
- `clear` - 清空 stream
- `version` - DevKit 版本
- `help` - 命令清单
- `exit` / `quit` - 退出

---

## 3. 缺失的命令（9个）

### 3.1 J1 旅程必需（5个）

| 命令 | 用途 | J1 步骤 | 优先级 |
|------|------|---------|--------|
| `/edit <file>` | 打开文件编辑 | 步骤 4 | **P0** |
| `/skill new <name>` | 生成 skill 骨架 | 步骤 5 | **P0** |
| `/tool new <name>` | 生成 tool 骨架 | 步骤 5 | **P0** |
| `/prompt new <name>` | 生成 prompt 骨架 | 步骤 5 | **P0** |
| `/diff` | 显示改动对比 | 步骤 15 | **P1** |

### 3.2 J2 旅程必需（2个）

| 命令 | 用途 | J2 步骤 | 优先级 |
|------|------|---------|--------|
| `/rewind` | 回滚最近操作 | 步骤 7 | **P1** |
| `/resume` | 恢复中断的 session | 步骤 9 | **P1** |

### 3.3 配置管理（2个）

| 命令 | 用途 | 优先级 |
|------|------|--------|
| `/env set <key> <value>` | 设置环境变量 | **P2** |
| `/mcp add/auth` | MCP 配置和鉴权 | **P2** |

---

## 4. Waterfall 展开功能缺失

### 4.1 当前实现
- ✓ 生成 mock OP 序列（session_start, prompt_rendered, skill_call, tool_call, file_write, run_end）
- ✓ 显示时间戳、状态符号、简要信息
- ✗ **缺少展开/折叠交互**
- ✗ **缺少 j/k 导航**
- ✗ **缺少 E/W 快捷键跳转错误/警告**
- ✗ **缺少详情显示**（fix_hint, trace_ref, 参数等）

### 4.2 需要补充（根据 §13）
1. **8 种 OP 的完整展开结构**
   - session_start: session_id, workspace, plan_control
   - prompt_rendered: 完整 prompt 文本
   - skill_call: 参数、返回值、耗时
   - tool_call: 参数、返回值、耗时
   - file_write: 文件路径、diff
   - error: 错误信息、fix_hint、trace_ref
   - warning: 警告信息、fix_hint
   - run_end: 总耗时、ctx/cost

2. **交互逻辑**
   - j/k: 上下移动光标
   - Enter: 展开/折叠当前 OP
   - E: 跳转到下一个 error
   - W: 跳转到下一个 warning
   - q: 退出 Waterfall 浏览模式

---

## 5. MVP 范围建议

### 5.1 MVP 目标
**让 J1 旅程的核心流程完全可交互**，确保用户可以：
1. 登录 → 新建项目 → 编辑 agent.yaml
2. 生成 skill/tool/prompt 骨架
3. 运行 /doctor 自检
4. 运行 /run 并查看 Waterfall
5. 查看 artifacts 和运行 /test
6. 提交审核并查看反馈

### 5.2 MVP 包含的功能（Phase 1）

#### 必须实现（P0）
- [x] 用户认证（login/logout/register）
- [x] 项目管理（new/open/delete/init）
- [ ] **文件编辑（/edit）** - 调用 $EDITOR 或 IDE
- [ ] **资源生成（/skill new, /tool new, /prompt new）** - 生成骨架文件
- [x] 环境自检（/doctor）
- [x] Agent 执行（/run）
- [ ] **Waterfall 展开** - 支持 j/k 导航、Enter 展开/折叠
- [x] 产物查看（/artifacts）
- [x] 测试运行（/test）
- [x] 提交审核（/submit）
- [x] 查看反馈（/review）

#### 建议实现（P1）
- [ ] **改动对比（/diff）** - 显示文件改动
- [ ] **回滚操作（/rewind）** - 回滚最近的文件改动
- [ ] **恢复 session（/resume）** - 恢复中断的 session

#### 后续迭代（P2）
- [ ] 配置管理（/env set, /mcp add, /mcp auth）
- [ ] 离线模式（/offline）
- [ ] Plan 编辑模式（editable 档）
- [ ] 多轮 prompt 支持
- [ ] 命令补全下拉菜单
- [ ] 参数提示和自动完成

### 5.3 MVP 不包含的功能
- AI 辅助功能（已在 v0.4 中取消）
- 真实的 Agent 推理逻辑（使用 mock）
- 真实的网络请求（使用 mock）
- 真实的 IDE 集成（使用 mock 或调用外部编辑器）
- 真实的 MCP 鉴权流程（使用 mock）

---

## 6. 实现策略

### 6.1 Phase 1: J1 核心流程（1-2 天）

**目标**: 让 J1 旅程的 17 个步骤完全可交互

#### Step 1: 补充缺失的命令（4-6 小时）
1. 实现 `/edit <file>` - 调用 `$EDITOR` 或 `open -a "Visual Studio Code"`
2. 实现 `/skill new <name>` - 生成 `skills/<name>.py` 骨架
3. 实现 `/tool new <name>` - 生成 `tools/<name>.py` 骨架
4. 实现 `/prompt new <name>` - 生成 `prompts/<name>.md` 骨架
5. 实现 `/diff` - 显示 git diff 或文件改动对比

#### Step 2: 完善 Waterfall 展开（4-6 小时）
1. 实现 8 种 OP 的完整展开结构
2. 实现 j/k 导航、Enter 展开/折叠
3. 实现 E/W 快捷键跳转错误/警告
4. 显示 fix_hint、trace_ref 等详情

#### Step 3: 测试 J1 旅程（2-3 小时）
1. 完整跑通 J1 的 17 个步骤
2. 验证所有命令的交互逻辑
3. 验证状态持久化
4. 修复发现的 bug

### 6.2 Phase 2: J2 基础反馈处理（1 天）

**目标**: 让 J2 旅程的反馈处理流程可交互

#### Step 1: 补充 J2 必需命令（3-4 小时）
1. 实现 `/rewind` - 回滚最近的文件改动
2. 实现 `/resume` - 恢复中断的 session
3. 增强 `/review` - 显示详细的反馈信息
4. 增强 `/submit --bump` - 支持版本号递增

#### Step 2: 测试 J2 旅程（2-3 小时）
1. 完整跑通 J2 的 13 个步骤
2. 验证反馈处理流程
3. 验证回滚和恢复机制
4. 修复发现的 bug

### 6.3 Phase 3: 高级功能（后续迭代）

- 离线模式（/offline）
- 配置管理（/env, /mcp）
- Plan 编辑模式
- 命令补全 UI
- 参数提示

---

## 7. 技术实现建议

### 7.1 /edit 命令实现

**方案 A: 调用外部编辑器（推荐）**
```python
def edit(self, args: str = ""):
    if not args:
        self.error("用法: /edit <file>")
        return
    
    file_path = os.path.join(self.app.state.current_project["path"], args)
    if not os.path.exists(file_path):
        self.error(f"文件不存在: {args}")
        return
    
    editor = os.environ.get("EDITOR", "vim")
    self.app.exit()  # 退出 TUI
    os.system(f'{editor} "{file_path}"')
    # 用户编辑完成后，重新启动 TUI 或提示用户重启
```

**方案 B: TUI 内嵌编辑器**
- 使用 Textual 的 `TextArea` 组件
- 实现基础的编辑功能（光标移动、插入、删除）
- 实现保存和退出

**建议**: MVP 使用方案 A，后续迭代考虑方案 B

### 7.2 资源生成命令实现

```python
def skill_new(self, args: str = ""):
    if not args:
        self.error("用法: /skill new <name>")
        return
    
    name = args.strip()
    skill_path = os.path.join(
        self.app.state.current_project["path"],
        "skills",
        f"{name}.py"
    )
    
    if os.path.exists(skill_path):
        self.error(f"Skill 已存在: {name}")
        return
    
    # 生成骨架
    skeleton = f'''"""
Skill: {name}
Description: TODO
"""

def execute(context):
    """
    执行 skill 逻辑
    
    Args:
        context: 执行上下文
    
    Returns:
        执行结果
    """
    # TODO: 实现 skill 逻辑
    pass
'''
    
    os.makedirs(os.path.dirname(skill_path), exist_ok=True)
    with open(skill_path, "w") as f:
        f.write(skeleton)
    
    self.success(f"已生成 skill: skills/{name}.py")
```

### 7.3 Waterfall 展开实现

**数据结构**:
```python
class WaterfallView:
    def __init__(self, ops: List[Dict]):
        self.ops = ops
        self.cursor = 0
        self.expanded = set()  # 已展开的 OP 索引
    
    def render(self) -> List[str]:
        lines = []
        for i, op in enumerate(self.ops):
            # 渲染折叠状态
            prefix = "▶" if i not in self.expanded else "▼"
            cursor = "→" if i == self.cursor else " "
            lines.append(f"{cursor} {prefix} {op['summary']}")
            
            # 渲染展开内容
            if i in self.expanded:
                for detail in op.get("details", []):
                    lines.append(f"    {detail}")
        
        return lines
    
    def on_key(self, key: str):
        if key == "j":
            self.cursor = min(self.cursor + 1, len(self.ops) - 1)
        elif key == "k":
            self.cursor = max(self.cursor - 1, 0)
        elif key == "enter":
            if self.cursor in self.expanded:
                self.expanded.remove(self.cursor)
            else:
                self.expanded.add(self.cursor)
        elif key == "e":
            # 跳转到下一个 error
            for i in range(self.cursor + 1, len(self.ops)):
                if self.ops[i]["kind"] == "error":
                    self.cursor = i
                    break
        elif key == "w":
            # 跳转到下一个 warning
            for i in range(self.cursor + 1, len(self.ops)):
                if self.ops[i]["kind"] == "warning":
                    self.cursor = i
                    break
```

### 7.4 /diff 命令实现

```python
def diff(self, args: str = ""):
    proj_path = self.app.state.current_project["path"]
    
    # 使用 git diff
    result = subprocess.run(
        ["git", "diff"],
        cwd=proj_path,
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        self.error("无法获取 diff")
        return
    
    if not result.stdout:
        self.info("没有改动")
        return
    
    # 显示 diff（使用 Rich 的语法高亮）
    from rich.syntax import Syntax
    syntax = Syntax(result.stdout, "diff", theme="monokai")
    self.app.stream.write(syntax)
```

---

## 8. 测试计划

### 8.1 J1 旅程测试清单

- [ ] 步骤 1: `/login alice` - 登录成功
- [ ] 步骤 2: `/new` - 新建项目向导（name → path → template）
- [ ] 步骤 3: 项目激活，Topbar 显示项目信息
- [ ] 步骤 4: `/edit agent.yaml` - 打开编辑器，编辑后保存
- [ ] 步骤 5: `/skill new greeting`, `/tool new fetch`, `/prompt new system` - 生成骨架
- [ ] 步骤 6: `/doctor` - 显示 warnings（缺少 tests）
- [ ] 步骤 7: `/run "帮我写个问候函数"` - 生成 Waterfall trace
- [ ] 步骤 8: 浏览 Waterfall（j/k 导航、Enter 展开）
- [ ] 步骤 9: `/artifacts` - 列出产物文件
- [ ] 步骤 10: `/test` - 运行测试（失败）
- [ ] 步骤 11: `/edit tests/test_greeting.py` - 修复测试
- [ ] 步骤 12: `/test` - 测试通过
- [ ] 步骤 13: `/diff` - 查看改动
- [ ] 步骤 14: `/doctor` - 无 errors/warnings
- [ ] 步骤 15: `/submit` - 提交审核
- [ ] 步骤 16: `/review` - 查看审核状态（pending）
- [ ] 步骤 17: `/review` - 查看审核结果（approved）

### 8.2 J2 旅程测试清单

- [ ] 步骤 1: `/review` - 查看反馈（1 blocker, 2 suggestions）
- [ ] 步骤 2: `/edit skills/greeting.py` - 修复 blocker
- [ ] 步骤 3: 模拟网络中断（设置 is_online = False）
- [ ] 步骤 4: `/ide vscode` - 连接 IDE（mock）
- [ ] 步骤 5: 离线编辑文件
- [ ] 步骤 6: `/test` - 离线测试
- [ ] 步骤 7: `/rewind` - 回滚改动
- [ ] 步骤 8: 重新编辑
- [ ] 步骤 9: `/resume` - 恢复 session（网络恢复）
- [ ] 步骤 10: `/test` - 测试通过
- [ ] 步骤 11: `/diff` - 查看改动
- [ ] 步骤 12: `/submit --bump` - 提交 v0.1.1
- [ ] 步骤 13: `/review --watch` - 实时查看审核进度

---

## 9. 风险和注意事项

### 9.1 技术风险
1. **TUI 框架限制**: Textual 可能不支持某些复杂交互（如内嵌编辑器）
2. **外部编辑器调用**: 调用外部编辑器会退出 TUI，需要处理状态恢复
3. **状态持久化**: 需要确保所有状态变更都正确保存到 JSON 文件

### 9.2 用户体验风险
1. **Mock 数据的真实感**: 需要确保 mock 数据足够真实，不会让用户感到困惑
2. **错误处理**: 需要提供清晰的错误提示和恢复建议
3. **性能**: 大量 OP 的 Waterfall 可能导致渲染性能问题

### 9.3 范围蔓延风险
1. **功能过度设计**: 避免在 MVP 阶段实现过多高级功能
2. **完美主义陷阱**: 避免在细节上花费过多时间
3. **需求变更**: 需要与用户保持沟通，及时调整范围

---

## 10. 下一步行动

### 立即执行（今天）
1. ✅ 完成 findings 文档
2. [ ] 与用户确认 MVP 范围
3. [ ] 开始实现 Phase 1 Step 1（补充缺失的命令）

### 本周完成
1. [ ] 完成 Phase 1（J1 核心流程）
2. [ ] 完成 Phase 2（J2 基础反馈处理）
3. [ ] 完成测试和 bug 修复

### 后续迭代
1. [ ] Phase 3（高级功能）
2. [ ] UI 优化和性能调优
3. [ ] 文档完善

---

## 附录: 命令清单对比

| 命令 | 已实现 | J1 需要 | J2 需要 | 优先级 |
|------|--------|---------|---------|--------|
| login | ✓ | ✓ | - | P0 |
| logout | ✓ | - | - | P0 |
| register | ✓ | - | - | P0 |
| new | ✓ | ✓ | - | P0 |
| open | ✓ | - | - | P0 |
| delete | ✓ | - | - | P1 |
| init | ✓ | - | - | P1 |
| edit | ✗ | ✓ | ✓ | **P0** |
| doctor | ✓ | ✓ | - | P0 |
| ai | ✓ | - | - | P2 |
| apply | ✓ | - | - | P2 |
| discard | ✓ | - | - | P2 |
| run | ✓ | ✓ | - | P0 |
| artifacts | ✓ | ✓ | - | P0 |
| test | ✓ | ✓ | ✓ | P0 |
| submit | ✓ | ✓ | ✓ | P0 |
| review | ✓ | ✓ | ✓ | P0 |
| diff | ✗ | ✓ | ✓ | **P1** |
| skill new | ✗ | ✓ | - | **P0** |
| tool new | ✗ | ✓ | - | **P0** |
| prompt new | ✗ | ✓ | - | **P0** |
| env set | ✗ | - | - | P2 |
| mcp add | ✗ | - | - | P2 |
| mcp auth | ✗ | - | - | P2 |
| rewind | ✗ | - | ✓ | **P1** |
| resume | ✗ | - | ✓ | **P1** |
| offline | ✗ | - | ✓ | P2 |
| status | ✓ | - | - | P1 |
| context | ✓ | - | - | P1 |
| clear | ✓ | - | - | P1 |
| version | ✓ | - | - | P1 |
| help | ✓ | - | - | P0 |
| exit/quit | ✓ | - | - | P0 |

**优先级说明**:
- **P0**: MVP 必须实现
- **P1**: MVP 建议实现
- **P2**: 后续迭代实现
