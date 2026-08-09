# Findings: DevKit 自定义工具开发体系

**Date**: 2026-06-09  
**Task**: Phase 6 文档补充

---

## 插入点定位

### 目标文档结构
- **文件**: `/Users/amstroy/Downloads/AgentStore/项目管理/devkit产品交互设计.md`
- **总行数**: 4048 行
- **§11 位置**: 第 906 行
- **§11 结束行号**: 第 1097 行
- **§12 开始行号**: 第 1099 行
- **插入位置**: 第 1098 行（§11 和 §12 之间）

### 现有 §11 结构
- §11 标题: "Skill / Tool / Prompt 本地管理"
- §11.1: Skill 模板（`/skill new <name>`）
- §11.2: 工具开发（`/tool new <name>`）
- §11.3: 导入操作
- 需要添加: §11.4-11.9（共 6 个小节）

---

## 参考文档关键信息

### From DEVKIT_REFACTOR_PHASES_4-10_COMPLETION.md (Phase 6)

#### §11.4 @修饰器示例（行 93-102）
```python
@tool(
    name="web_search",
    description="搜索公开信息源",
    capabilities=["web.read"],
    network={"allowed_hosts": ["api.bing.com"], "methods": ["GET"]}
)
def search(query: str, limit: int = 10) -> List[dict]:
    """从类型注解自动生成 input/output schema"""
    pass
```

#### §11.7 policy.yaml 示例（行 116-134）
```yaml
network:
  default: deny
  rules:
    - tool: web_search
      allow: ["api.bing.com"]
      methods: [GET]

workspace:
  read_paths: ["workspace/input/**"]
  write_paths: ["workspace/output/**"]
  allow_overwrite: false

controls:
  default: auto_allow
  high_risk: user_confirm
  forbidden: deny
```

---

## 总纲 V2 核心信息提取

### §6.5 权限语义（行 397-473）
- **§6.5.1**: 权限治理链路
- **§6.5.2**: 能力权限表（agent.plan, workspace.*, web.read, etc.）
- **§6.5.3**: 控制策略（auto_allow, user_confirm, deny）
- **§6.5.4**: 权限策略与权限模式（policy.yaml 示例）
- **§6.5.5**: effective_policy + 风险等级 R0-R4

### 风险等级映射（总纲 V2 §6.5.5）
| 风险等级 | 典型能力权限 | 默认控制 |
|----------|-------------|----------|
| R0 | agent.plan, agent.ask, user.ask | auto_allow |
| R1 | workspace.read, knowledge.read, 受限 web.read | auto_allow + 审计 |
| R2 | workspace.write, data.export, sandbox.execute | 参数范围校验 + 审计 |
| R3 | message.send, content.publish, ticket.create/update | user_confirm |
| R4 | workspace.delete, external.delete, order.*, payment.*, identity.act_as_user | deny 或强确认 |

### 能力权限清单（总纲 V2 §6.5.2）
- **Agent 行为类**: agent.plan, agent.ask
- **资源访问类**: workspace.read/write/delete, web.read, knowledge.read
- **用户交互类**: user.ask, user.confirm
- **执行类**: sandbox.execute
- **外发与发布类**: message.send, content.publish
- **外部业务变更类**: external.create/update/delete
- **工单与任务类**: ticket.create/update/close
- **订单与支付类**: order.*, payment.*
- **数据与身份类**: data.export/import, secret.use, identity.act_as_user

### §6.6 运行能力与运行策略（行 474-478）
- 运行能力档位: basic vs advanced
- 运行策略配置: .trismind/config.toml
- 配置项: 最大时长/成本/token、重试、超时、Trace 级别、plan_control 默认值

### §7.1 plan_control 三档（行 497-507）
- none: 无计划直接执行
- locked: 先产出 plan 摘要（只读）→ 自动执行
- editable: 先产出 plan → 暂停等审阅 → /approve 后执行

---

## 代码示例验证

### 需要验证的 Python 示例
- [ ] @tool 修饰器是否符合实际 API
- [ ] 类型注解 → schema 生成机制
- [ ] 多场景示例（web_search, file_processor, db_query）

### 验证方法
- 读取 `原型/devkit/` 中的实际代码
- 检查 `op_builders.py` 或 `models.py` 中的工具定义

---

## 文档风格要求

### Markdown 格式
- 标题层级：`## §11.4` 或 `### §11.4.1`
- 代码块：使用 ```python / ```yaml 语法高亮
- 列表：统一使用 `-` 或 `1.`
- 表格：使用标准 Markdown 表格

### 内容组织
- 每节开头：简短引言 + 核心概念
- 中间：详细说明 + 示例
- 结尾：最佳实践或注意事项

---

## 关键术语统一

| 术语 | 标准表达 | 避免使用 |
|------|----------|----------|
| 权限能力 | `capabilities` | `permissions` |
| 网络白名单 | `network.allowed_hosts` | `network.whitelist` |
| 工作区路径 | `workspace.read_paths` | `workspace.allowed_paths` |
| 风险等级 | R0-R4 | low/medium/high |
| 运行配置 | `effective_run_config` | `run_settings` |

---

## 发现的问题

_记录在研读文档过程中发现的问题、矛盾或缺失_

---

## 待决策问题

_需要向用户确认或在文档中明确的设计决策_
