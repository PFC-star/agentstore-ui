# 阶段4：高保真原型方案（桌面端优先）

## 1. 原型目标
- 用最小页面集覆盖开发者中心 SaaS + DevKit 的关键流程。
- 可点击跳转，形成端到端可演示链路。
- 覆盖 Happy Path 与关键异常路径（空态/错误态/权限拦截态）。

## 2. 页面清单（MVP）
1. `index.html`：原型导航与流程入口
2. `saas_dashboard.html`：开发者中心工作台
3. `saas_submission_detail.html`：提交与审核详情
4. `saas_feedback_inbox.html`：历史反馈/审核备注查看（仅展示，不做反馈复现）
5. `devkit_terminal.html`：DevKit 命令执行主界面
6. `devkit_check_report.html`：test 结果页（沿用旧文件名）
7. `devkit_submit_result.html`：submit 结果页
8. `state_empty.html`：空态集合
9. `state_error.html`：错误态集合
10. `state_permission_blocked.html`：权限拦截态

## 3. 页面关系（关键链路）
## 3.1 Happy Path
`index -> saas_dashboard -> devkit_terminal -> p05_run_trace_waterfall -> devkit_check_report(test) -> devkit_submit_result(success) -> saas_submission_detail`

## 3.2 更新提交路径
`devkit_terminal(update) -> devkit_check_report(test 可选) -> devkit_submit_result -> saas_submission_detail`

## 3.3 异常路径
- 空态：`state_empty`
- 错误态：`state_error`
- 权限拦截：`state_permission_blocked`

## 4. 状态定义
- 列表状态：加载中 / 空 / 有数据 / 加载失败。
- 流程状态：本地开发 / 运行中 / 测试通过 / 测试失败但可继续 / 已提交 / 审核中 / 需补充 / 已通过。
- 反馈状态：仅作为历史备注/审核备注查看，不设计 replay。
- 权限状态：可访问 / 只读 / 拒绝访问。

## 5. 交互规则
1) 任意页面需可返回首页和上一环节。
2) 关键 CTA（继续流程）在视窗右上或内容区首屏可见。
3) 所有失败态必须给“下一步动作”，避免死路。
4) 权限拦截态必须显示“被拦截原因 + 申请/返回路径”。
5) 页面采用统一布局：顶部导航 + 左侧流程索引 + 主内容区。

## 6. 内容粒度约束
- 原型聚焦流程结构与状态可视，不承诺真实后端数据。
- 不扩展到企业管理员后台详情。
- 不扩展非开发者侧用户任务流。

---

## 阶段4（方案）输出状态
### 完成项
- 页面清单、页面关系、状态定义、交互规则定义完成。

### 未完成项
- HTML 页面实现（下一步立即完成）。

### 风险
- 若后续视觉系统调整，样式需统一替换，但不影响交互骨架。

### 下一步
- 产出原型 HTML 文件并完成可点击联调检查。
