"""OP 工厂：按 §13.1 规范构造 OP 类型的展开 section 树。

每个 build_* 返回一个 OP，其 sections 严格对应设计文档的展开态示例。
这些是 mock 数据生成器（原型用），但结构与真实 OP 一致。
"""

from .models import OP, Node


def build_session_start(ts="09:42:00.112", model="claude-opus-4", temp="0.7") -> OP:
    op = OP(op_type="session_start", symbol="✓", label="session_start",
            duration="7ms", timestamp=ts, op_id="event_01")
    s = op.add_section("config")
    s.leaf("model", model)
    s.leaf("temperature", temp)
    s.leaf("session_id", "sess_001")
    op.add_section("plan_control", "locked")
    op.add_section("workspace", "ws_001 (append)")
    return op


def build_prompt_rendered(ts="09:42:00.158") -> OP:
    op = OP(op_type="prompt_rendered", symbol="✓", label="prompt_rendered",
            summary="scope=agent layers=7", duration="46ms", timestamp=ts,
            op_id="event_02", trace_ref=".trismind/runs/run_001/trace.jsonl#L12")
    layers = op.add_section("layers")
    layers.leaf("system", "prompts/system.md           1.2k tokens")
    layers.leaf("user", "prompts/user.md + input     0.8k tokens")
    layers.leaf("knowledge", "industry-overview (3 docs)  2.1k tokens")
    layers.leaf("skill_context", "research_planner schema     0.4k tokens")
    layers.leaf("skill_context", "table_composer schema       0.3k tokens")
    layers.leaf("tool_context", "web_search schema           0.2k tokens")
    layers.leaf("tool_context", "url_fetcher schema          0.1k tokens")
    op.add_section("total_tokens", "5.1k")
    op.add_section("cache_hit", "system + knowledge (3.3k cached)")
    op.add_section("render_time", "46ms")
    return op


def build_knowledge_retrieval(ts="09:42:00.347", query="AI 编程助手 竞品 定位 定价") -> OP:
    op = OP(op_type="knowledge_retrieval", symbol="✓", label="knowledge_retrieval",
            summary="top_k=8 hits=6", duration="189ms", timestamp=ts, op_id="event_03")
    op.add_section("query", f'"{query}"')
    op.add_section("index", "industry-overview (42 docs)")
    hits = op.add_section("hits", " (6)")
    hits.leaf("doc_001", 'score=0.89  "Cursor 是 IDE-native..."')
    hits.leaf("doc_008", 'score=0.84  "GitHub Copilot 生态..."')
    hits.leaf("doc_015", 'score=0.81  "Claude Code 终端 REPL..."')
    hits.leaf("doc_023", 'score=0.76  "定价对比：Cursor $20/mo..."')
    hits.leaf("doc_031", 'score=0.72  "亮点：Cursor multi-edit..."')
    hits.leaf("doc_037", 'score=0.68  "链接：cursor.com..."')
    op.add_section("filtered", "2 docs (score < 0.65)")
    op.add_section("retrieval_time", "189ms")
    return op


def build_skill_call(ts="09:42:02.450", name="research_planner", duration="1.8s") -> OP:
    """skill_call OP（§13.1）。
    """
    op = OP(op_type="skill_call", symbol="✓", label="skill_call",
            summary=name, duration=duration, timestamp=ts, op_id=f"skill_{name}",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L42-L89")
    inputs = op.add_section("inputs")
    inputs.leaf("industry", '"AI 编程助手"')
    inputs.leaf("keywords", '["Cursor", "Copilot", "Claude Code"]')
    inputs.leaf("knowledge_hits", "[doc_001, doc_008, doc_015, ...]")
    sub_ops = op.add_section("sub_ops", " (6)")
    sub_ops.leaf("[09:42:02.520] ▸ tool.web_search", 'q="Cursor AI"      1.2s')
    sub_ops.leaf("[09:42:03.740] ▸ tool.web_search", 'q="GitHub Copilot" 0.9s')
    sub_ops.leaf("[09:42:04.650] ▸ tool.web_search", 'q="Claude Code"    1.1s')
    sub_ops.leaf("[09:42:05.760] ▸ tool.url_fetcher", "cursor.com         0.8s")
    sub_ops.leaf("[09:42:06.580] ▸ tool.url_fetcher", "github.com/...     0.6s")
    sub_ops.leaf("[09:42:07.190] ▸ tool.url_fetcher", "anthropic.com/...  0.7s")
    outputs = op.add_section("outputs")
    outputs.leaf("items_collected", "3")
    outputs.leaf("dedup_applied", "yes (merged 2 duplicate URLs)")
    outputs.leaf("result_summary", '"3 products: Cursor, Copilot, Claude Code"')
    op.add_section("duration", duration)
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_tool_call(ts="09:42:02.520", query="Cursor AI", label="tool.web_search") -> OP:
    """tool_call OP（§13.1）。支持 web_search / url_fetcher 等不同工具。"""
    op = OP(op_type="tool_call", symbol="✓", label=label,
            summary=f'q="{query}"', duration="1.2s", timestamp=ts,
            op_id=f"tool_{ts.replace(':','').replace('.','')}",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L43")

    if "url_fetcher" in label:
        # url_fetcher 工具的展开格式
        req = op.add_section("request")
        req.leaf("url", query)
        req.leaf("method", "GET")
        req.leaf("timeout", "5s")
        resp = op.add_section("response")
        resp.leaf("status", "200 OK")
        resp.leaf("content_type", "text/html; charset=utf-8")
        resp.leaf("body_size", "42 KB")
    else:
        # web_search 工具的展开格式
        req = op.add_section("request")
        req.leaf("endpoint", "https://api.bing.microsoft.com/v7.0/search")
        req.leaf("method", "GET")
        req.leaf("params", f'q="{query}" count=10 mkt=en-US')
        req.leaf("auth", "BING_API_KEY (masked)")
        resp = op.add_section("response")
        resp.leaf("status", "200 OK")
        resp.leaf("hits", "10")
        resp.leaf("top_result", f'{query.split()[0].lower()}.com')
        resp.leaf("body_size", "8.4 KB")

    se = op.add_section("side_effects")
    se.leaf("network", "allowed by policy")
    se.leaf("cost", "$0.002")
    op.add_section("duration", "1.2s")
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_mcp_call(ts="09:42:01.058", failed=True) -> OP:
    sym = "✗" if failed else "✓"
    op = OP(op_type="mcp_call", symbol=sym, label="mcp_call",
            summary="github.create_issue", duration="58ms", timestamp=ts,
            op_id="event_06", trace_ref=".trismind/runs/run_001/trace.jsonl#L67")
    op.add_section("server", "github v1.4.0")
    op.add_section("capability", "issues.create")
    op.add_section("control", "approval_required (policy: external_write)")
    op.add_section("decision", "user_denied (no auth bound)")
    req = op.add_section("request")
    req.leaf("repo", "alice/agent-bench")
    req.leaf("title", '"[Bench] AI 编程助手 竞品对照表"')
    req.leaf("labels", "[bench, auto]")
    req.leaf("body", "(2.1 KB, from ws_001/comparison-table.md)")
    if failed:
        # 完整错误诊断（§13.5）
        diag = op.add_section("diagnosis")
        diag.leaf("error_code", "CONNECTION_REQUIRED")
        diag.leaf("root_cause", "github.default connection not bound")
        diag.leaf("impact", "cannot create issues on GitHub")
        diag.leaf("context", "skill:publish_issue called mcp.github.create_issue")
        auth = op.add_section("auth_event")
        auth.leaf("required_scopes", "[repo.issues.create, repo.read]")
        auth.leaf("bound_account", "(none)")
        auth.leaf("error", "CONNECTION_REQUIRED")
        fix = op.add_section("suggested_fix")
        fix.leaf("immediate", "/mcp auth github")
        fix.leaf("alternative", "/mcp add github (if not installed)")
        fix.leaf("docs", "https://docs.trismind.com/mcp/github")
        op.inline_hint = ["CONNECTION_REQUIRED: github.default not bound",
                          "   → /mcp auth github"]
    else:
        op.add_section("status", "200 OK")
        op.add_section("issue_url", "https://github.com/alice/agent-bench/issues/42")
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_permission_decision(ts="09:42:08.320", choice="y", scope="once") -> OP:
    """permission_decision OP（§13.1 / §13.4）。

    choice: y/a/n/skip, scope: once/session/none.
    """
    denied = choice == "n"
    skipped = choice == "skip"
    symbol = "✗" if denied else "⚠" if skipped else "✓"
    summary = {
        "y": "mcp.github.create_issue  user_approved",
        "a": "mcp.github.create_issue  user_approved",
        "n": "mcp.github.create_issue  user_denied",
        "skip": "mcp.github.create_issue  skipped",
    }.get(choice, "mcp.github.create_issue  user_approved")
    op = OP(op_type="permission_decision", symbol=symbol, label="permission_decision",
            summary=summary, timestamp=ts, op_id="event_07",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L89")
    op.add_section("policy_ref", ".trismind/policy.yaml#L18")
    op.add_section("rule_matched", "external_write → approval_required")
    ps = op.add_section("payload_summary")
    ps.leaf("tool", "mcp.github.create_issue")
    ps.leaf("effect", "network: github.com (write)")
    ps.leaf("repo", "alice/agent-bench")
    ps.leaf("body_size", "2.1 KB")
    user_choice = {
        "y": "allow_once",
        "a": "always_this_session",
        "n": "deny",
        "skip": "skip_interaction",
    }.get(choice, "allow_once")
    op.add_section("user_choice", user_choice)
    op.add_section("scope", f"{scope} (sess_001)" if scope != "none" else "none")
    history = "first approval for this tool in session"
    if choice == "a":
        history = "auto-approval stored for this session"
    elif denied:
        history = "tool call blocked by user decision"
        op.inline_hint = ["user denied mcp.github.create_issue",
                          "   → inspect payload with d before approving"]
    elif skipped:
        history = "interaction skipped; external write not attempted"
        op.inline_hint = ["approval skipped, continuing without GitHub write"]
    op.add_section("history", history)
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_tdc_decision(ts="09:42:09.120") -> OP:
    op = OP(op_type="tdc_decision", symbol="✓", label="tdc_decision",
            summary="output_validation     pass", timestamp=ts, op_id="event_08",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L102")
    op.add_section("constraint_type", "artifact_rules")
    op.add_section("rule_ref", "agent.yaml outputs.table")
    op.add_section("check_result", "pass")
    checks = op.add_section("checks", " (3)")
    checks.leaf("file_exists", "comparison-table.md ✓")
    checks.leaf("format", "markdown ✓")
    checks.leaf("min_size", "> 1KB ✓ (2.1 KB)")
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_file_write(ts="09:42:09.240", filename="comparison-table.md") -> OP:
    op = OP(op_type="file_write", symbol="✓", label="file_write",
            summary=filename, duration="12ms", timestamp=ts, op_id="event_09",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L105")
    op.add_section("path", f"workspace/output/{filename}")
    op.add_section("size", "2.1 KB")
    op.add_section("mode", "create (file did not exist)")
    op.add_section("diff_summary", "+42 lines")
    preview = op.add_section("preview", " (first 5 lines)")
    preview.leaf("│ # 竞品对照表 — AI 编程助手")
    preview.leaf("│")
    preview.leaf("│ | 产品 | 定位 | 定价 | 亮点 | 链接 |")
    preview.leaf("│ | ---- | ---- | ---- | ---- | ---- |")
    preview.leaf("│ | Cursor | IDE-native | $20/mo | Multi-edit | cursor.com |")
    op.add_section("write_time", "12ms")
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_user_interaction(ts="09:42:01.099", waiting=True) -> OP:
    op = OP(op_type="user_interaction", symbol="⏸", label="user_interaction",
            summary="Allow GitHub auth?    (waiting)", timestamp=ts, op_id="event_10")
    op.add_section("prompt", '"Allow GitHub auth (issues:read, issues:write)?"')
    opts = op.add_section("options")
    opts.leaf("y", "Allow once")
    opts.leaf("n", "Deny")
    opts.leaf("a", "Always (this session)")
    opts.leaf("d", "Show full payload")
    op.add_section("timeout", "none (manual input required)")
    op.add_section("default", "(none)")
    op.add_section("context", "mcp.github.create_issue requires auth")
    if waiting:
        op.inline_hint = ["[y] Allow once  [n] Deny  [a] Always for this run"]
    return op


def build_model_output(ts="09:42:29.900", failed=False) -> OP:
    """Agent/model visible output summary.

    This is a prototype-visible output OP, not a real model call.
    """
    symbol = "✗" if failed else "✓"
    summary = "no deliverable generated" if failed else "comparison table ready"
    op = OP(op_type="model_output", symbol=symbol, label="model_output",
            summary=summary, duration="420ms", timestamp=ts, op_id="event_98",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L118")
    op.inline_hint = [
        "final answer: comparison-table.md / metadata.json / summary.txt"
        if not failed else
        "final answer: stopped before external publish"
    ]
    op.add_section("response_type", "final_summary" if not failed else "failure_summary")
    op.add_section("message", (
        "已生成 AI 编程助手竞品对照表，并写入 workspace/output/comparison-table.md"
        if not failed else
        "GitHub issue 未创建，外部写入被拒绝；本地产物未继续发布。"
    ))
    op.add_section("tokens", "output=612 total=4,820" if not failed else "output=96 total=1,340")
    arts = op.add_section("artifacts", " (3)" if not failed else " (0)")
    if not failed:
        arts.leaf("comparison-table.md", "workspace/output/comparison-table.md")
        arts.leaf("metadata.json", "workspace/output/metadata.json")
        arts.leaf("summary.txt", "workspace/output/summary.txt")
    else:
        arts.leaf("(none)", "run stopped before publish result")
    nxt = op.add_section("next")
    if not failed:
        nxt.leaf("/artifacts", "list generated files")
        nxt.leaf("/test new", "freeze this run as a test case")
        nxt.leaf("/submit --bump patch", "submit for review")
    else:
        nxt.leaf("E", "jump to the blocking OP")
        nxt.leaf("T", "open trace for selected OP")
        nxt.leaf("/run --retry", "retry after fixing the issue")
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_assistant_response(ts="09:42:29.900", failed=False) -> OP:
    """Backward-compatible alias for older tests/call sites."""
    return build_model_output(ts=ts, failed=failed)


def build_run_end(ts="09:42:30.580", turn=1, failed=False) -> OP:
    if failed:
        op = OP(op_type="run_end", symbol="✗", label="run_end",
                summary=f"(turn {turn})", duration="errors=2", timestamp=ts,
                op_id="event_99", trace_ref=".trismind/runs/run_001/trace.jsonl#L130")
        op.add_section("status", "failed")
        errs = op.add_section("errors", " (2)")
        errs.leaf("[09:42:15.200] ✗ tool.web_search", "NETWORK_ERROR")
        errs.leaf("[09:42:18.450] ✗ mcp.github.create_issue", "USER_DENIED")
        arts = op.add_section("artifacts", " (0)")
        arts.leaf("(none)", "run failed before final file_write")
        suggested = op.add_section("suggested")
        suggested.leaf("E", "jump to first error")
        suggested.leaf("/diff", "inspect partial changes")
        suggested.leaf("/run --retry", "retry after fixing the issue")
        op.add_section("trace_ref", op.trace_ref)
    else:
        op = OP(op_type="run_end", symbol="✓", label="run_end",
                summary=f"(turn {turn})", duration="18.4s tokens=4,820 cost=$0.06",
                timestamp=ts, op_id="event_99",
                trace_ref=".trismind/runs/run_001/trace.jsonl#L130")
        state = op.add_section("session_state")
        state.leaf("ctx", "31%")
        state.leaf("total_cost", "$0.10 (session累计)")
        state.leaf("approvals", "1 (mcp.github.create_issue)")
        arts = op.add_section("artifacts", " (3)")
        arts.leaf("comparison-table.md", "2.1 KB")
        arts.leaf("metadata.json", "0.4 KB")
        arts.leaf("summary.txt", "0.8 KB")
        suggested = op.add_section("suggested")
        suggested.leaf("/open ws_001/comparison-table.md", "查看产物")
        suggested.leaf("/test new", "为本次输入固化测试")
        suggested.leaf('/run "..."', "换一组输入再跑")
        op.add_section("trace_ref", op.trace_ref)
    return op


def build_warning_op(ts="09:42:15.000", op_type="tool_call", label="tool.web_search") -> OP:
    """构造 ⚠ warning OP（§13.1）：部分成功但有警告。"""
    op = OP(op_type=op_type, symbol="⚠", label=label,
            summary="partial success", duration="2.1s", timestamp=ts,
            op_id="event_warn")
    op.add_section("status", "completed with warnings")
    results = op.add_section("results", " (2/3)")
    results.leaf("hit_1", "cursor.com (200 OK)")
    results.leaf("hit_2", "github.com (200 OK)")
    warnings = op.add_section("warnings", " (1)")
    warnings.leaf("hit_3_timeout", "anthropic.com timed out after 5s")
    op.add_section("recovered", "yes (returned 2/3 results)")
    op.inline_hint = ["⚠ 1/3 requests timed out, returned partial results"]
    return op


# 完整 J1 run trace（用于 /run 演示）
def build_j1_run_trace(prompt: str = "") -> list:
    """构造 J1 旅程的完整 OP 序列。

    skill 调用的 tool 作为外层独立 OP，按时间顺序平铺（非嵌套）。
    """
    return [
        build_session_start(),
        build_prompt_rendered(),
        build_knowledge_retrieval(query=prompt or "AI 编程助手 竞品"),
        # research_planner skill 开始（调用 6 个 tool）
        build_skill_call(ts="09:42:02.450", name="research_planner", duration="1.8s"),
        # skill 内部调用的 tool（外层独立 OP）
        build_tool_call(ts="09:42:02.520", query="Cursor AI"),
        build_tool_call(ts="09:42:03.740", query="GitHub Copilot"),
        build_tool_call(ts="09:42:04.650", query="Claude Code"),
        build_tool_call(ts="09:42:05.760", query="cursor.com", label="tool.url_fetcher"),
        build_tool_call(ts="09:42:06.580", query="github.com/features/copilot", label="tool.url_fetcher"),
        build_tool_call(ts="09:42:07.190", query="anthropic.com/claude-code", label="tool.url_fetcher"),
        # table_composer skill
        build_skill_call(ts="09:42:08.000", name="table_composer", duration="1.0s"),
        build_tdc_decision(),
        build_file_write(),
        build_model_output(),
        build_run_end(),
    ]


def build_rich_j1_trace(prompt: str = "") -> list:
    """构造丰富场景的 J1 run trace（三层结构 + 错误/批准/鉴权）。

    返回 (phases, ops) 元组：
    - phases: [(phase_name, start_idx, end_idx), ...]
    - ops: [OP, OP, ...]
    """
    ops = [
        # Phase 1: Session Setup
        build_session_start(),
        build_prompt_rendered(),

        # Phase 2: Knowledge Retrieval
        build_knowledge_retrieval(query=prompt or "AI 编程助手 竞品"),

        # Phase 3: Research & Data Collection
        build_skill_call(ts="09:42:02.450", name="research_planner", duration="1.8s"),
        build_tool_call(ts="09:42:02.520", query="Cursor AI"),
        build_tool_call(ts="09:42:03.740", query="GitHub Copilot"),
        build_tool_call(ts="09:42:04.650", query="Claude Code"),

        # Phase 4: External Auth Required（鉴权失败场景）
        build_mcp_call(ts="09:42:05.100", failed=True),  # GitHub auth 失败
        build_user_interaction(ts="09:42:05.200", waiting=False),  # 用户批准 (y)
        build_mcp_call(ts="09:42:05.800", failed=False),  # 重试成功

        # Phase 5: Content Fetching（含 warning）
        build_tool_call(ts="09:42:06.100", query="cursor.com", label="tool.url_fetcher"),
        build_warning_op(ts="09:42:06.800", label="tool.url_fetcher"),  # anthropic.com timeout

        # Phase 6: Composition
        build_skill_call(ts="09:42:08.000", name="table_composer", duration="1.0s"),
        build_tdc_decision(),
        build_file_write(),
        build_model_output(),

        # Phase 7: Completion
        build_run_end(),
    ]

    # Phase 分组定义（phase_name, start_idx, end_idx）
    phases = [
        ("Session Setup", 0, 1),
        ("Knowledge Retrieval", 2, 2),
        ("Research & Data Collection", 3, 6),
        ("External Auth Required", 7, 9),
        ("Content Fetching", 10, 11),
        ("Composition", 12, 15),
        ("Completion", 16, 16),
    ]

    return phases, ops
