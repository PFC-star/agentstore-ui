### 11.7 权限体系配置模板

权限体系是 DevKit 的核心治理机制，通过 `.trismind/policy.yaml` 配置**默认拒绝 + 显式允许**的安全策略。本节提供完整的配置模板和字段说明，对齐总纲 V2 §6.5 权限语义。

---

#### 11.7.1 权限治理原则

**核心原则**（总纲 V2 §6.5.1）：

```text
能力权限 → 工具权限定义 → 权限策略(policy.yaml) → effective_policy → 运行时强制校验
```

**Default Deny 原则**：
- 所有网络访问默认拒绝，必须显式 allow
- 所有 Workspace 路径默认拒绝，必须显式配置 read_paths / write_paths
- 高风险操作（R3-R4）默认需要用户确认

---

#### 11.7.2 policy.yaml 完整结构

```yaml
# .trismind/policy.yaml

# ==================== 网络治理 ====================
network:
  default: deny                          # 默认拒绝所有网络访问
  rules:
    - tool: web_search                   # 针对特定工具的规则
      allow:                             # 允许的域名白名单
        - api.bing.microsoft.com
        - www.googleapis.com
      methods: [GET]                     # 允许的 HTTP 方法
      
    - tool: api_fetcher
      allow:
        - api.github.com
        - api.openai.com
      methods: [GET, POST]
      
    - tool: "*"                          # 通配符规则（谨慎使用）
      deny:                              # 黑名单（优先级高于 allow）
        - "*.internal.corp"
        - "*.admin.*"

# ==================== Workspace 治理 ====================
workspace:
  read_paths:                            # 可读路径（glob 模式）
    - workspace/input/**
    - workspace/shared/**
    - knowledge/**                       # 知识库路径
  
  write_paths:                           # 可写路径
    - workspace/output/**
    - workspace/temp/**
  
  allow_overwrite: false                 # 是否允许覆盖已有文件
  
  protected_paths:                       # 受保护路径（禁止任何访问）
    - .trismind/**
    - .git/**
    - agent.yaml

# ==================== 控制策略 ====================
controls:
  default: auto_allow                    # 默认控制策略（R0-R1）
  
  # 按风险等级映射控制策略（对齐总纲 V2 §6.5.5）
  risk_levels:
    R0: auto_allow                       # agent.plan, agent.ask, user.ask
    R1: auto_allow                       # workspace.read, knowledge.read, 受限 web.read
    R2: auto_allow                       # workspace.write, data.export, sandbox.execute
    R3: user_confirm                     # message.send, content.publish, ticket.create
    R4: deny                             # workspace.delete, order.*, payment.*
  
  # 按能力权限覆盖策略（细粒度控制）
  overrides:
    workspace.delete: deny               # 禁止删除 workspace 文件
    payment.pay: deny                    # 禁止支付操作
    message.send: user_confirm           # 发送消息需确认
    external.update: user_confirm        # 更新外部对象需确认
    
  # 批准作用域（详见交互设计 §13.1A）
  approval_scope:
    default: once                        # 默认单次批准
    low_risk: tool@session               # 低风险可会话级批准
    high_risk: once                      # 高风险强制单次批准

# ==================== 工具特定策略 ====================
tools:
  web_search:
    max_calls_per_session: 50            # 单 session 最多调用次数
    rate_limit: 10/min                   # 速率限制
    
  url_fetcher:
    max_response_size: 10MB              # 最大响应体积
    timeout: 30s
    
  file_processor:
    max_files: 100                       # 单次最多处理文件数
    max_file_size: 50MB

# ==================== 审计与日志 ====================
audit:
  level: standard                        # none / standard / detailed
  
  # 需要详细审计的能力权限
  detailed_capabilities:
    - message.send
    - content.publish
    - external.create
    - external.update
    - external.delete
    - data.export
    - workspace.delete
  
  # Trace 保留策略
  trace:
    retention_days: 30
    include_payloads: true               # 是否记录完整 payload
    redact_secrets: true                 # 是否脱敏凭据

# ==================== 合规与红线 ====================
compliance:
  region: [US, EU, CN]                   # 支持的地区
  data_residency: EU                     # 数据驻留要求
  
  # 红线约束（对齐总纲 V2 §6.7 TDC）
  redlines:
    - type: pii_exposure                 # 禁止暴露 PII
      action: block
    - type: unsafe_code_execution        # 禁止执行不安全代码
      action: block
    - type: unauthorized_data_export     # 禁止未授权数据导出
      action: block
```

---

#### 11.7.3 字段说明

##### network 字段

| 字段路径 | 类型 | 必填 | 默认值 | 说明 |
|----------|------|------|--------|------|
| `network.default` | enum | ✓ | `deny` | 默认策略：`allow` / `deny` |
| `network.rules[]` | List[object] | ✓ | - | 规则列表（按顺序匹配） |
| `network.rules[].tool` | string | ✓ | - | 工具 ID（支持 `"*"` 通配符） |
| `network.rules[].allow` | List[string] | - | - | 允许的域名列表（支持通配符如 `*.github.com`） |
| `network.rules[].deny` | List[string] | - | - | 禁止的域名列表（优先级高于 allow） |
| `network.rules[].methods` | List[enum] | - | `[GET]` | 允许的 HTTP 方法 |

**匹配规则**：
1. 按顺序遍历 rules
2. 匹配第一个符合 tool 的规则
3. 检查域名是否在 allow 且不在 deny
4. 检查 HTTP 方法是否在 methods

##### workspace 字段

| 字段路径 | 类型 | 必填 | 默认值 | 说明 |
|----------|------|------|--------|------|
| `workspace.read_paths` | List[string] | ✓ | - | 可读路径（glob 模式） |
| `workspace.write_paths` | List[string] | ✓ | - | 可写路径 |
| `workspace.allow_overwrite` | boolean | - | `false` | 是否允许覆盖已有文件 |
| `workspace.protected_paths` | List[string] | - | - | 受保护路径（禁止任何访问） |

**Glob 模式支持**：
- `workspace/input/**` - 递归匹配所有子目录和文件
- `workspace/output/*.md` - 仅匹配该目录下的 .md 文件
- `workspace/**/data.json` - 匹配所有子目录下的 data.json

##### controls 字段

| 字段路径 | 类型 | 必填 | 默认值 | 说明 |
|----------|------|------|--------|------|
| `controls.default` | enum | - | `auto_allow` | 默认控制策略：`auto_allow` / `user_confirm` / `deny` |
| `controls.risk_levels` | object | - | - | 按风险等级映射策略（R0-R4） |
| `controls.overrides` | object | - | - | 按能力权限覆盖策略（优先级最高） |
| `controls.approval_scope` | object | - | - | 批准作用域配置 |

**风险等级映射**（对齐总纲 V2 §6.5.5）：

| 风险等级 | 典型能力权限 | 推荐策略 |
|----------|-------------|----------|
| R0 | agent.plan, agent.ask, user.ask | auto_allow |
| R1 | workspace.read, knowledge.read, 受限 web.read | auto_allow |
| R2 | workspace.write, data.export, sandbox.execute | auto_allow（带审计） |
| R3 | message.send, content.publish, ticket.create | user_confirm |
| R4 | workspace.delete, order.*, payment.*, identity.act_as_user | deny |

---

#### 11.7.4 场景化配置示例

##### 场景 1：纯本地文件处理 Agent

```yaml
# .trismind/policy.yaml（本地文件处理）
network:
  default: deny                          # 完全禁止网络访问
  rules: []

workspace:
  read_paths:
    - workspace/input/**
  write_paths:
    - workspace/output/**
  allow_overwrite: false

controls:
  default: auto_allow
  risk_levels:
    R0: auto_allow
    R1: auto_allow
    R2: auto_allow
    R3: deny                             # 禁止外发
    R4: deny

tools:
  file_processor:
    max_files: 1000
    max_file_size: 100MB
```

##### 场景 2：Web 研究 Agent（只读）

```yaml
# .trismind/policy.yaml（Web 研究）
network:
  default: deny
  rules:
    - tool: web_search
      allow:
        - api.bing.com
        - www.googleapis.com
      methods: [GET]
    
    - tool: url_fetcher
      allow:
        - "*"                            # 允许访问任意公开 URL
      deny:
        - "*.internal.*"
        - "localhost"
        - "127.0.0.*"
      methods: [GET]

workspace:
  read_paths:
    - workspace/**
  write_paths:
    - workspace/output/**
    - workspace/cache/**
  allow_overwrite: false

controls:
  default: auto_allow
  risk_levels:
    R0: auto_allow
    R1: auto_allow
    R2: auto_allow
    R3: user_confirm                     # 外发需确认
    R4: deny

audit:
  level: detailed
  detailed_capabilities:
    - web.read
    - data.export
```

##### 场景 3：高风险业务操作 Agent

```yaml
# .trismind/policy.yaml（业务操作）
network:
  default: deny
  rules:
    - tool: crm_api
      allow:
        - api.salesforce.com
      methods: [GET, POST, PUT]
    
    - tool: notification_sender
      allow:
        - api.sendgrid.com
      methods: [POST]

workspace:
  read_paths:
    - workspace/**
  write_paths:
    - workspace/output/**
    - workspace/logs/**
  allow_overwrite: true                  # 允许覆盖日志

controls:
  default: user_confirm                  # 默认需确认
  risk_levels:
    R0: auto_allow
    R1: auto_allow
    R2: user_confirm
    R3: user_confirm                     # 强制确认
    R4: deny
  
  overrides:
    external.create: user_confirm
    external.update: user_confirm
    external.delete: deny                # 禁止删除
    message.send: user_confirm
  
  approval_scope:
    default: once                        # 高风险强制单次
    low_risk: tool@session

tools:
  crm_api:
    max_calls_per_session: 100
    rate_limit: 10/min
  
  notification_sender:
    max_calls_per_session: 50

audit:
  level: detailed
  detailed_capabilities:
    - external.create
    - external.update
    - message.send
  trace:
    retention_days: 90                   # 延长保留期
    include_payloads: true
```

---

#### 11.7.5 effective_policy 合成规则

**合成输入**（总纲 V2 §6.5.5）：
1. 平台安全底线（最高优先级，不可覆盖）
2. 企业组织上限（企业管理员配置）
3. 开发者声明（`.trismind/policy.yaml`）
4. 当前 Workspace 上下文
5. 当前运行上下文（session、mode）

**合成规则**：
- **禁止优先于允许**：任一层级的 `deny` 覆盖所有层级的 `allow`
- **上层优先于下层**：平台 > 企业 > 开发者
- **范围取交集**：allowed_hosts 取所有层级的交集
- **阈值取更严格值**：timeout、max_calls 取最小值
- **工具启用 ≠ 参数放行**：tool 在 `agent.yaml` 中启用，不代表其所有参数都放行
- **鉴权有效 ≠ 动作授权**：凭据配置正确，不代表该动作被授权
- **高风险动作必须审计**：R3-R4 操作强制进入 Trace

**示例**：

```text
平台底线:
  network.deny: ["*.internal.*", "localhost"]
  controls.R4: deny

企业上限:
  network.allow: ["api.bing.com", "api.github.com", "*.googleapis.com"]
  controls.R3: user_confirm

开发者声明:
  network.allow: ["api.bing.com", "api.openai.com", "evil.com"]
  controls.R3: auto_allow

effective_policy:
  network.allow: ["api.bing.com"]        # 取交集，排除 evil.com
  network.deny: ["*.internal.*", "localhost"]
  controls.R3: user_confirm              # 上层优先
  controls.R4: deny
```

---

#### 11.7.6 验证与调试

##### 验证配置文件

```text
devkit ▸ /doctor

[10:50:10] ▸ doctor.checking   policy.yaml

[10:50:11] ✓ policy.valid
            network rules      3 rules
            workspace paths    read: 2, write: 1
            controls           4 overrides

[10:50:11] ⚠ policy.warnings
            - tool "web_search" 声明 network.allowed_hosts 为空
            - workspace.write_paths 包含根目录 "workspace/**"（建议收窄）
```

##### 测试权限规则

```text
devkit ▸ /policy test web_search --host api.bing.com --method GET

[10:51:05] ✓ policy.test   ALLOW
            tool      web_search
            host      api.bing.com
            method    GET
            rule      network.rules[0]

devkit ▸ /policy test web_search --host evil.com --method GET

[10:51:20] ✗ policy.test   DENY
            tool      web_search
            host      evil.com
            method    GET
            reason    host not in allowed_hosts
```

##### 查看 effective_policy

```text
devkit ▸ /policy show --effective

[10:52:10] ✓ effective_policy

合成来源:
  - 平台底线（builtin）
  - 企业策略（org_12345）
  - 项目策略（.trismind/policy.yaml）

网络规则（合成后）:
  web_search:
    allow: [api.bing.com]
    methods: [GET]
    (来源: 项目策略 ∩ 企业策略)

控制策略（合成后）:
  R3: user_confirm  (来源: 企业策略，覆盖项目的 auto_allow)
  R4: deny          (来源: 平台底线，不可覆盖)
```

---

#### 11.7.7 常见错误与解决方案

| 错误 | 原因 | 解决方案 |
|------|------|----------|
| `NETWORK_DENIED` | 访问的域名不在 allowed_hosts | 在 policy.yaml 中添加域名到 network.rules[].allow |
| `WORKSPACE_PATH_DENIED` | 读写路径不在 read_paths / write_paths | 添加路径到 workspace.read_paths 或 write_paths |
| `CAPABILITY_REQUIRED` | 工具需要的能力权限未授予 | 在 tool.yaml 中声明 permissions.required_capabilities |
| `APPROVAL_REQUIRED` | 操作触发 user_confirm | 正常流程，等待用户批准（或调整 controls.overrides） |
| `POLICY_CONFLICT` | 多层策略冲突 | 使用 `/policy show --effective` 查看合成结果 |

---

#### 11.7.8 最佳实践

##### 1. 最小权限原则

**不推荐**：

```yaml
workspace:
  read_paths: ["**"]                     # 过于宽松
  write_paths: ["**"]
```

**推荐**：

```yaml
workspace:
  read_paths:
    - workspace/input/**
    - knowledge/docs/**
  write_paths:
    - workspace/output/**
```

##### 2. 显式 > 隐式

**不推荐**：依赖默认值，不写 network.rules

**推荐**：显式列出所有需要的域名

```yaml
network:
  default: deny
  rules:
    - tool: web_search
      allow: [api.bing.com]              # 显式列出
      methods: [GET]
```

##### 3. 分层治理

- **平台层**：定义不可突破的安全底线（如禁止访问内网）
- **企业层**：定义组织级上限（如允许的外部 API 范围）
- **项目层**：定义具体 Agent 需要的权限（最小化）

##### 4. 审计高风险操作

对 R3-R4 操作，始终启用详细审计：

```yaml
audit:
  level: detailed
  detailed_capabilities:
    - message.send
    - external.update
    - workspace.delete
```

---
