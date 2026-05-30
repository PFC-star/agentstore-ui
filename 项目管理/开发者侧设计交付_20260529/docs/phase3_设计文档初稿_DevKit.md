# 阶段3：设计文档初稿（DevKit，基于V2收敛）

## 1. 文档定位
本稿在 `devkit产品设计文档总纲V2.md` 基础上做 MVP 收敛，用于一期评审与原型落地，不替代未来字段级 CLI 规格。

## 2. DevKit 产品边界
- DevKit 负责：本地工程执行链路（init/run/check/test/bundle/submit/replay）。
- 不负责：正式发布包构建与签名发布（平台 pipeline 负责）。
- 协同对象：开发者中心 SaaS（控制面）、Agent Core（运行面）、治理平台（审核面）。

## 3. 能力清单（MVP）
## 3.1 身份与项目绑定
- 登录鉴权
- 项目绑定
- scope 校验

## 3.2 工程初始化与配置
- 模板工程初始化
- 最小 manifest 生成
- Prompt/Knowledge/Tool/Skill/权限声明配置

## 3.3 本地运行与验证
- 运行 Session
- 查看日志与 trace 摘要
- `check`：静态确定性问题检查
- `test`：样例任务验证

## 3.4 提交链路
- `bundle`：生成 submission bundle
- `submit`：提交审核
- 返回 submission ID 与基础状态

## 3.5 维护复现
- 基于反馈 ticket 进行 replay
- 回归测试
- 更新提交流程

## 4. 关键命令组（原型级）
- `adk login`
- `adk project link`
- `adk init`
- `adk run`
- `adk check`
- `adk test`
- `adk bundle`
- `adk submit`
- `adk feedback replay`

## 5. 关键规则与约束
- 规则 R1：`check` 不通过不得 `bundle`。
- 规则 R2：`test` 关键用例失败禁止提交。
- 规则 R3：自带 provider 配置仅本地有效，不得写入 submission。
- 规则 R4：高风险权限声明缺失一律阻断。
- 规则 R5：运行预算参数必须落在平台允许范围内。

## 6. 异常处理规范（MVP）
- Manifest 缺失：给出缺失项路径与示例修复。
- 工具声明冲突：输出冲突项与建议修复顺序。
- 依赖不合规：阻断并提示替代版本策略。
- 提交失败：保留 bundle 与错误码，允许重试。

## 7. 输出物规范（MVP）
- 本地：运行日志、check/test 报告、bundle 包、错误码。
- 提交后：submission ID、状态链接、时间戳。

## 8. IDE 插件协同（MVP）
- 展示步骤级运行状态。
- 展示 Workspace 文件与 artifact 预览。
- 支持 Kiro 模式联调查看。
- 不承担正式提交流程主入口。

最小假设 C1（显式）：
> MVP 中 IDE 插件默认可选，不作为提审必需环节。

## 9. DevKit MVP 验收标准
- 能从空目录初始化可运行模板。
- 能在 1 次检查中识别权限/manifest 明显缺失问题。
- 能成功生成 bundle 并提交到 SaaS 可见状态。
- 能基于反馈 replay 完成至少一次修复回归。

---

## 阶段3（DevKit）输出状态
### 完成项
- 基于 V2 的 DevKit MVP 收敛稿完成。
- 明确命令组、规则、异常、验收标准。

### 未完成项
- 细粒度参数与错误码表（后续规格文档阶段）。

### 风险
- 未来命令参数命名变更可能影响文档示例，但不影响流程骨架。

### 下一步
- 进入阶段4：页面清单、状态规则、HTML 高保真原型实现。
