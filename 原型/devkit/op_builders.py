"""OP 工厂：按 §13.1 规范构造 13 种 OP 类型的展开 section 树。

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


def build_skill_call(ts="09:42:02.450", name="research_planner") -> OP:
    op = OP(op_type="skill_call", symbol="✓", label="skill_call",
            summary=name, duration="1.8s", timestamp=ts, op_id="event_04",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L42-L89")
    inputs = op.add_section("inputs")
    inputs.leaf("industry", '"AI 编程助手"')
    inputs.leaf("keywords", '["Cursor", "Copilot", "Claude Code"]')
    inputs.leaf("knowledge_hits", "[doc_001, doc_008, doc_015, ...]")
    sub = op.add_section("sub_ops", " (6)")
    sub.leaf("[09:42:02.520] ▸ tool.web_search", 'q="Cursor AI"      1.2s')
    sub.leaf("[09:42:03.740] ▸ tool.web_search", 'q="GitHub Copilot" 0.9s')
    sub.leaf("[09:42:04.650] ▸ tool.web_search", 'q="Claude Code"    1.1s')
    sub.leaf("[09:42:05.760] ▸ tool.url_fetcher", "cursor.com         0.8s")
    sub.leaf("[09:42:06.580] ▸ tool.url_fetcher", "github.com/...     0.6s")
    sub.leaf("[09:42:07.190] ▸ tool.url_fetcher", "anthropic.com/...  0.7s")
    outputs = op.add_section("outputs")
    outputs.leaf("items_collected", "3")
    outputs.leaf("dedup_applied", "yes (merged 2 duplicate URLs)")
    outputs.leaf("result_summary", '"3 products: Cursor, Copilot, Claude Code"')
    op.add_section("duration", "1.8s")
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_tool_call(ts="09:42:02.520", query="Cursor AI") -> OP:
    op = OP(op_type="tool_call", symbol="✓", label="tool.web_search",
            summary=f'q="{query}"', duration="1.2s", timestamp=ts, op_id="event_05",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L43")
    req = op.add_section("request")
    req.leaf("endpoint", "https://api.bing.microsoft.com/v7.0/search")
    req.leaf("method", "GET")
    req.leaf("params", 'q="Cursor AI editor" count=10 mkt=en-US')
    req.leaf("auth", "BING_API_KEY (masked)")
    resp = op.add_section("response")
    resp.leaf("status", "200 OK")
    resp.leaf("hits", "10")
    resp.leaf("top_result", 'cursor.com "Cursor - The AI-first Code Editor"')
    resp.leaf("body_size", "8.4 KB")
    se = op.add_section("side_effects")
    se.leaf("network", "api.bing.microsoft.com (allowed by policy)")
    se.leaf("cost", "$0.002 (API call)")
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
    auth = op.add_section("auth_event")
    auth.leaf("required_scopes", "[repo.issues.create, repo.read]")
    auth.leaf("bound_account", "(none)")
    auth.leaf("error", "CONNECTION_REQUIRED")
    op.add_section("suggested_fix", "/mcp auth github")
    op.add_section("trace_ref", op.trace_ref)
    if failed:
        op.inline_hint = ["CONNECTION_REQUIRED: github.default not bound",
                          "   → /mcp auth github"]
    return op


def build_permission_decision(ts="09:42:08.320") -> OP:
    op = OP(op_type="permission_decision", symbol="✓", label="permission_decision",
            summary="mcp.github.create_issue  user_approved", timestamp=ts,
            op_id="event_07", trace_ref=".trismind/runs/run_001/trace.jsonl#L89")
    op.add_section("policy_ref", ".trismind/policy.yaml#L18")
    op.add_section("rule_matched", "external_write → approval_required")
    ps = op.add_section("payload_summary")
    ps.leaf("tool", "mcp.github.create_issue")
    ps.leaf("effect", "network: github.com (write)")
    ps.leaf("repo", "alice/agent-bench")
    ps.leaf("body_size", "2.1 KB")
    op.add_section("user_choice", "allow_once (session scope)")
    op.add_section("scope", "session (sess_001)")
    op.add_section("history", "first approval for this tool in session")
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


def build_run_end(ts="09:42:30.580", turn=1, failed=False) -> OP:
    if failed:
        op = OP(op_type="run_end", symbol="✗", label="run_end",
                summary=f"(turn {turn})", duration="errors=2", timestamp=ts,
                op_id="event_99")
    else:
        op = OP(op_type="run_end", symbol="✓", label="run_end",
                summary=f"(turn {turn})", duration="18.4s tokens=4,820 cost=$0.06",
                timestamp=ts, op_id="event_99")
    return op


# 完整 J1 run trace（用于 /run 演示）
def build_j1_run_trace(prompt: str = "") -> list:
    """构造 J1 旅程的完整 OP 序列。"""
    return [
        build_session_start(),
        build_prompt_rendered(),
        build_knowledge_retrieval(query=prompt or "AI 编程助手 竞品"),
        build_skill_call(name="research_planner"),
        build_tool_call(query="Cursor AI"),
        build_skill_call(ts="09:42:08.000", name="table_composer"),
        build_tdc_decision(),
        build_file_write(),
        build_run_end(),
    ]
