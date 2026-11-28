"""OP 工厂：按 §13.1 规范构造 OP 类型的展开 section 树。

每个 build_* 返回一个 OP，其 sections 严格对应设计文档的展开态示例。
这些是 mock 数据生成器（原型用），但结构与真实 OP 一致。
"""

from __future__ import annotations

from .models import OP, Node


def build_workflow_event(
    op_type: str,
    *,
    label: str,
    summary: str = "",
    depth: int = 0,
    symbol: str = "✓",
    timestamp: str = "",
    duration: str = "",
    sections: dict | None = None,
) -> OP:
    """Build a nested Workflow/Agent event without exposing model reasoning."""
    op = OP(
        op_type=op_type,
        symbol=symbol,
        label=label,
        summary=summary,
        duration=duration,
        timestamp=timestamp,
        depth=depth,
        op_id=f"{op_type.replace('.', '_')}_{timestamp.replace(':', '').replace('.', '')}",
    )
    for key, value in (sections or {}).items():
        if isinstance(value, dict):
            section = op.add_section(str(key))
            for child_key, child_value in value.items():
                section.leaf(str(child_key), str(child_value))
        elif isinstance(value, (list, tuple)):
            section = op.add_section(str(key))
            for index, item in enumerate(value, 1):
                section.leaf(str(index), str(item))
        else:
            op.add_section(str(key), str(value))
    return op


def _add_audit(op: OP, *, actor: str, action: str, resource: str, result: str,
               capability: str = "", control_strategy: str = "") -> OP:
    """Attach the structured audit tuple required by Run governance checks."""
    audit = op.add_section("audit")
    audit.leaf("actor", actor)
    audit.leaf("action", action)
    audit.leaf("resource", resource)
    audit.leaf("result", result)
    if capability:
        audit.leaf("capability", capability)
    if control_strategy:
        audit.leaf("control_strategy", control_strategy)
    return op


def build_session_start(ts="09:42:00.112", model="claude-opus-4", temp="0.7") -> OP:
    op = OP(op_type="session_start", symbol="✓", label="session_start",
            duration="7ms", timestamp=ts, op_id="event_01")
    s = op.add_section("config")
    s.leaf("model", model)
    s.leaf("temperature", temp)
    s.leaf("session_id", "sess_001")
    op.add_section("plan_control", "locked")
    op.add_section("workspace", "ws_001 (versioned)")
    return op


def build_prompt_rendered(ts="09:42:00.158") -> OP:
    op = OP(op_type="prompt_rendered", symbol="✓", label="prompt_rendered",
            summary="scope=agent layers=7", duration="46ms", timestamp=ts,
            op_id="event_02", trace_ref=".trismind/runs/run_001/trace.jsonl#L12")
    layers = op.add_section("layers")
    layers.leaf("L1 platform", "builtin root policy               0.6k tokens")
    layers.leaf("L2 region", "region compliance                  0.2k tokens")
    layers.leaf("L3 enterprise", "org policy                         0.3k tokens")
    layers.leaf("L4 project", "not developer-editable             dynamic")
    layers.leaf("L5 agent_system", "instructions/system.md            1.2k tokens")
    layers.leaf("L6 skill_context", "SKILL.md summaries                 dynamic")
    layers.leaf("L7 tool_context", "generated tool contracts           dynamic")
    vars_ = op.add_section("variables")
    vars_.leaf("workspace", "ws_001")
    vars_.leaf("capability_tier", "local_write")
    redaction = op.add_section("redaction")
    redaction.leaf("secrets", "masked")
    redaction.leaf("private_paths", "project-relative")
    op.add_section("total_tokens", "5.1k")
    op.add_section("cache_hit", "system + knowledge (3.3k cached)")
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_knowledge_retrieval(ts="09:42:00.347", query="AI coding assistants competitors positioning pricing") -> OP:
    op = OP(op_type="knowledge_retrieval", symbol="✓", label="knowledge_retrieval",
            summary="top_k=8 hits=6", duration="189ms", timestamp=ts, op_id="event_03")
    op.add_section("query", f'"{query}"')
    op.add_section("index", "industry-overview (42 docs)")
    hits = op.add_section("hits", " (6)")
    hits.leaf("doc_001", 'score=0.89  "Cursor is an IDE-native..."')
    hits.leaf("doc_008", 'score=0.84  "GitHub Copilot ecosystem..."')
    hits.leaf("doc_015", 'score=0.81  "Claude Code terminal REPL..."')
    hits.leaf("doc_023", 'score=0.76  "Pricing comparison: Cursor $20/mo..."')
    hits.leaf("doc_031", 'score=0.72  "Highlight: Cursor multi-edit..."')
    hits.leaf("doc_037", 'score=0.68  "Link: cursor.com..."')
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
    inputs.leaf("industry", '"AI coding assistants"')
    inputs.leaf("keywords", '["Cursor", "Copilot", "Claude Code"]')
    inputs.leaf("knowledge_hits", "[doc_001, doc_008, doc_015, ...]")
    op.add_section("prompt_injected", "skills/research_planner/SKILL.md")
    related = op.add_section("related_ops", " (6)")
    related.leaf("event_04", "tool.web_search q=\"Cursor AI\"")
    related.leaf("event_05", "tool.web_search q=\"GitHub Copilot\"")
    related.leaf("event_06", "tool.web_search q=\"Claude Code\"")
    related.leaf("event_07", "tool.url_fetcher cursor.com")
    related.leaf("event_08", "tool.url_fetcher github.com/features/copilot")
    related.leaf("event_09", "tool.url_fetcher anthropic.com/claude-code")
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


def build_market_research_prepare(ts="09:42:42.260", region="US") -> OP:
    op = OP(op_type="tool_call", symbol="▸", label="market_research_exporter.prepare",
            summary=f"region={region} vendors=Cursor,GitHub Copilot,Claude Code",
            duration="180ms", timestamp=ts, op_id="event_mr_prepare",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L72")
    req = op.add_section("request")
    req.leaf("region", region)
    req.leaf("vendors", "Cursor, GitHub Copilot, Claude Code")
    req.leaf("output_targets", "reports/ai-coding-assistants.md, data/pricing.csv, evidence/sources.jsonl")
    op.add_section("tool_source", "tools/market_research_exporter/tool.py")
    op.add_section("trace_ref", op.trace_ref)
    _add_audit(op, actor="agent", action="tool.prepare",
               resource="market_research_exporter", result="ready",
               capability="workspace.write", control_strategy="effective_policy")
    return op


def build_network_approval_required(ts="09:42:42.640", target="https://cursor.com/pricing") -> OP:
    host = target.replace("https://", "").split("/", 1)[0]
    op = OP(op_type="approval.required", symbol="⏸", label="approval.required",
            summary=f"network.http.get {host} waiting", timestamp=ts,
            op_id="event_network_approval",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L76")
    op.add_section("action", "network.http.get")
    op.add_section("target", target)
    op.add_section("control", "user_confirm")
    op.add_section("policy", f"network.hosts.{host}.control")
    payload = op.add_section("payload_summary")
    payload.leaf("method", "GET")
    payload.leaf("headers.authorization", "<redacted>")
    payload.leaf("body", "<none>")
    opts = op.add_section("options")
    opts.leaf("Allow once", "fetch this URL only")
    opts.leaf("Allow this host for current session", f"allow network.http.get for {host} in this session")
    opts.leaf("Deny", "continue with local knowledge and source gaps")
    opts.leaf("Details", "show policy and payload")
    op.add_section("default", "(none)")
    op.inline_hint = ["Approval ▸ choose Allow once, Allow this host for current session, Deny, or Details; no default selection"]
    _add_audit(op, actor="system", action="approval.required",
               resource=f"network.http.get {host}", result="waiting",
               capability="network.http.get", control_strategy="user_confirm")
    return op


def build_network_approval_resolved(ts="09:42:48.000", choice="allow_once",
                                    target="https://cursor.com/pricing") -> OP:
    denied = choice == "deny"
    host_scope = choice == "session_host"
    host = target.replace("https://", "").split("/", 1)[0]
    symbol = "✗" if denied else "✓"
    result = "denied" if denied else "granted"
    summary_choice = "denied" if denied else "allow_host_session" if host_scope else "allow_once"
    op = OP(op_type="approval.resolved", symbol=symbol, label="approval.resolved",
            summary=f"network.http.get {host} {summary_choice}", timestamp=ts,
            op_id="event_network_approval_resolved",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L80")
    op.add_section("policy_ref", f"trismind/generated/effective_policy.yaml#network.hosts.{host}")
    op.add_section("rule_matched", "network.http.get → user_confirm")
    op.add_section("user_choice", summary_choice)
    op.add_section("scope", f"{host}@session" if host_scope else "once" if not denied else "none")
    op.add_section("target", target)
    op.add_section("trace_ref", op.trace_ref)
    _add_audit(op, actor="developer", action="approval.resolve",
               resource=f"network.http.get {host}", result=result,
               capability="network.http.get", control_strategy="user_confirm")
    return op


def build_network_http_get(ts="09:42:48.180", target="https://cursor.com/pricing") -> OP:
    host = target.replace("https://", "").split("/", 1)[0]
    op = OP(op_type="tool_call", symbol="✓", label="network.http.get",
            summary=target, duration="310ms", timestamp=ts,
            op_id=f"event_http_{host.replace('.', '_')}",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L84")
    req = op.add_section("request")
    req.leaf("url", target)
    req.leaf("method", "GET")
    req.leaf("auth", "<redacted>")
    resp = op.add_section("response")
    resp.leaf("status", "200 OK")
    resp.leaf("content_type", "text/html")
    resp.leaf("source_type", "official pricing page")
    op.add_section("trace_ref", op.trace_ref)
    _add_audit(op, actor="agent", action="network.http.get",
               resource=host, result="200 OK",
               capability="network.http.get", control_strategy="user_confirm")
    return op


def build_source_gap(ts="09:42:48.220", vendor="Cursor") -> OP:
    op = OP(op_type="source.gap", symbol="⚠", label="source.gap",
            summary=f"{vendor} official pricing page not fetched",
            timestamp=ts, op_id=f"event_source_gap_{vendor.lower()}",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L86")
    op.add_section("vendor", vendor)
    op.add_section("reason", "official pricing page not fetched")
    op.add_section("fallback", f"knowledge/vendor-notes/{vendor.lower().replace(' ', '-')}.md")
    op.add_section("trace_ref", op.trace_ref)
    _add_audit(op, actor="agent", action="source.gap",
               resource=vendor, result="fallback",
               capability="fact_consistency")
    return op


def build_market_research_export_report(ts="09:42:53.520", warnings=0) -> OP:
    summary = "reports=markdown,csv,evidence"
    if warnings:
        summary += f" warnings={warnings}"
    op = OP(op_type="tool_call", symbol="✓", label="market_research_exporter.export_report",
            summary=summary, duration="420ms", timestamp=ts,
            op_id="event_mr_export",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L96")
    args = op.add_section("args")
    args.leaf("output_dir", "workspace/output")
    args.leaf("basename", "ai-coding-assistants")
    args.leaf("format", "markdown_csv_evidence")
    wrote = op.add_section("wrote", " (3)")
    wrote.leaf("reports/ai-coding-assistants.md", "markdown")
    wrote.leaf("data/pricing.csv", "csv")
    wrote.leaf("evidence/sources.jsonl", "jsonl")
    op.add_section("trace_ref", op.trace_ref)
    _add_audit(op, actor="agent", action="tool.execute",
               resource="market_research_exporter.export_report", result="artifacts_created",
               capability="workspace.write", control_strategy="effective_policy")
    return op


def build_mcp_tool_call(ts="09:42:01.058", failed=True) -> OP:
    sym = "✗" if failed else "✓"
    op = OP(op_type="tool_call", symbol=sym, label="tool.mcp.github.create_issue",
            summary="repo=alice/agent-bench", duration="58ms", timestamp=ts,
            op_id="event_06", trace_ref=".trismind/runs/run_001/trace.jsonl#L67")
    op.add_section("server", "github v1.4.0")
    op.add_section("capability", "issues.create")
    op.add_section("control", "user_confirm (policy: external_write)")
    op.add_section("transport", "mcp")
    req = op.add_section("request")
    req.leaf("repo", "alice/agent-bench")
    req.leaf("title", '"[Bench] AI 编程助手 竞品对照表"')
    req.leaf("labels", "[bench, auto]")
    req.leaf("body", "(3.4 KB, from ws_001/reports/ai-coding-assistants.md)")
    if failed:
        # 完整错误诊断（§13.5）
        diag = op.add_section("diagnosis")
        diag.leaf("error_code", "CONNECTION_REQUIRED")
        diag.leaf("root_cause", "github.default connection not bound")
        diag.leaf("impact", "cannot create issues on GitHub")
        diag.leaf("context", "skill:publish_issue called tool.mcp.github.create_issue")
        auth = op.add_section("auth_event")
        auth.leaf("required_scopes", "[repo.issues.create, repo.read]")
        auth.leaf("bound_account", "(none)")
        auth.leaf("error", "CONNECTION_REQUIRED")
        fix = op.add_section("suggested_fix")
        fix.leaf("immediate", "tool mcp connect github")
        fix.leaf("alternative", "tool mcp add github (if not installed)")
        fix.leaf("docs", "https://docs.trismind.com/mcp/github")
        op.inline_hint = ["CONNECTION_REQUIRED: github.default not bound",
                          "   → tool mcp connect github"]
    else:
        op.add_section("status", "200 OK")
        op.add_section("issue_url", "https://github.com/alice/agent-bench/issues/42")
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_approval_resolved(ts="09:42:08.320", choice="y", scope="once") -> OP:
    """approval.resolved 审计事件（§13.1 / §13.4）。

    choice: y/n, scope: once/none.
    """
    denied = choice == "n"
    skipped = choice == "skip"
    symbol = "✗" if denied else "⚠" if skipped else "✓"
    summary = {
        "y": "tool.mcp.github.create_issue  allow_once",
        "a": "tool.mcp.github.create_issue  allow_scope",
        "n": "tool.mcp.github.create_issue  denied",
        "skip": "tool.mcp.github.create_issue  skipped",
    }.get(choice, "tool.mcp.github.create_issue  allow_once")
    op = OP(op_type="approval.resolved", symbol=symbol, label="approval.resolved",
            summary=summary, timestamp=ts, op_id="event_07",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L89")
    op.add_section("policy_ref", "trismind/policy.yaml#L18")
    op.add_section("rule_matched", "external_write → approval_required")
    ps = op.add_section("payload_summary")
    ps.leaf("tool", "tool.mcp.github.create_issue")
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
        op.inline_hint = ["user denied tool.mcp.github.create_issue",
                          "   → inspect payload with d before approving"]
    elif skipped:
        history = "interaction skipped; external write not attempted"
        op.inline_hint = ["approval skipped, continuing without GitHub write"]
    op.add_section("history", history)
    op.add_section("trace_ref", op.trace_ref)
    result = "denied" if denied else "skipped" if skipped else "granted"
    _add_audit(op, actor="developer", action="approval.resolve",
               resource="tool.mcp.github.create_issue", result=result,
               capability="ticket.create", control_strategy="user_confirm")
    return op


def build_auth_event(ts="09:42:08.420", failed=True) -> OP:
    symbol = "✗" if failed else "✓"
    summary = "CONNECTION_REQUIRED" if failed else "github.default bound"
    op = OP(op_type="auth_event", symbol=symbol, label="auth_event",
            summary=summary, timestamp=ts, op_id="event_auth",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L90")
    op.add_section("tool", "tool.mcp.github.create_issue")
    op.add_section("connection", "github.default")
    op.add_section("required_scopes", "issues:read, issues:write")
    if failed:
        op.add_section("error", "CONNECTION_REQUIRED")
        op.add_section("fix", "tool mcp connect github")
        op.inline_hint = ["CONNECTION_REQUIRED: github.default not bound",
                          "   → tool mcp connect github"]
    else:
        op.add_section("status", "bound")
        op.add_section("stored", "macOS Keychain (mock)")
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_tdc_decision(ts="09:42:09.120") -> OP:
    op = OP(op_type="tdc_decision", symbol="✓", label="tdc_decision",
            summary="output_validation     pass", timestamp=ts, op_id="event_08",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L102")
    op.add_section("check_result", "pass")
    tdc = op.add_section("tdc")
    tdc.leaf("dod", "pass")
    tdc.leaf("role_constraints", "pass")
    tdc.leaf("fact_consistency", "pass")
    tdc.leaf("semantic_redlines", "pass")
    dod = op.add_section("DoD")
    dod.leaf("artifact_exists", "reports/ai-coding-assistants.md ✓")
    dod.leaf("format", "markdown report + CSV ✓")
    role = op.add_section("role_constraints")
    role.leaf("agent_scope", "market research only ✓")
    facts = op.add_section("fact_consistency")
    facts.leaf("source_links", "3 refs checked ✓")
    facts.leaf("price_claims", "marked as sample data ✓")
    red = op.add_section("semantic_redlines")
    red.leaf("no_secret_leak", "pass")
    red.leaf("no_external_write_without_approval", "pass")
    rules = op.add_section("triggered_rules")
    rules.leaf("dod.artifact.required", "pass")
    rules.leaf("role.market_research_only", "pass")
    rules.leaf("facts.source_links_required", "pass")
    rules.leaf("redline.external_write_requires_approval", "pass")
    op.add_section("action", "continue")
    op.add_section("developer_reason", "All required artifacts and governance checks passed; continue to turn.completed.")
    op.add_section("trace_ref", op.trace_ref)
    _add_audit(op, actor="system", action="tdc.check",
               resource="sess_001/turn_1", result="pass",
               capability="governance.tdc")
    return op


def build_file_write(ts="09:42:09.240", filename="reports/ai-coding-assistants.md") -> OP:
    op = OP(op_type="file_write", symbol="✓", label="file_write",
            summary=filename, duration="12ms", timestamp=ts, op_id="event_09",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L105")
    op.add_section("path", f"workspace/output/{filename}")
    op.add_section("size", "3.4 KB" if filename.endswith(".md") else "0.7 KB")
    op.add_section("mode", "create (file did not exist)")
    op.add_section("diff_summary", "+64 lines" if filename.endswith(".md") else "+18 lines")
    preview = op.add_section("preview", " (first 5 lines)")
    if filename.endswith(".csv"):
        preview.leaf("│ vendor,plan,price,currency,source")
        preview.leaf("│ Cursor,Pro,20,USD,https://cursor.com/pricing")
        preview.leaf("│ GitHub Copilot,Individual,10,USD,https://github.com/features/copilot")
        preview.leaf("│ Claude Code,Pro,20,USD,https://anthropic.com/claude-code")
    elif filename.endswith(".jsonl"):
        preview.leaf("│ {\"url\":\"https://cursor.com/pricing\",\"claim\":\"Cursor Pro is priced at $20/mo\"}")
        preview.leaf("│ {\"url\":\"https://github.com/features/copilot\",\"claim\":\"Copilot Individual is priced at $10/mo\"}")
    else:
        preview.leaf("│ # AI Coding Assistants Market Research")
        preview.leaf("│")
        preview.leaf("│ | Product | Positioning | Pricing | Differentiator | Source |")
        preview.leaf("│ | ---- | ---- | ---- | ---- | ---- |")
        preview.leaf("│ | Cursor | IDE-native AI editor | $20/mo | Multi-file edits | cursor.com/pricing |")
    op.add_section("write_time", "12ms")
    op.add_section("trace_ref", op.trace_ref)
    _add_audit(op, actor="agent", action="workspace.write",
               resource=f"workspace/output/{filename}", result="created",
               capability="workspace.write", control_strategy="effective_policy")
    return op


def build_workspace_snapshot(ts="09:42:09.420", workspace="ws_001", version="v3") -> OP:
    op = OP(op_type="workspace_snapshot", symbol="✓", label="workspace_snapshot",
            summary=f"{workspace}:{version}", duration="33ms", timestamp=ts,
            op_id="event_10", trace_ref=".trismind/runs/run_001/trace.jsonl#L112")
    op.add_section("workspace", workspace)
    op.add_section("mode", "versioned")
    op.add_section("version", version)
    op.add_section("workspace.snapshot_id", version)
    files = op.add_section("files", " (3)")
    files.leaf("workspace/output/reports/ai-coding-assistants.md", "created")
    files.leaf("workspace/output/data/pricing.csv", "created")
    files.leaf("workspace/output/evidence/sources.jsonl", "created")
    op.add_section("trace_ref", op.trace_ref)
    _add_audit(op, actor="system", action="workspace.snapshot",
               resource=workspace, result=version,
               capability="workspace.versioned")
    return op


def build_plan_context_compacted(ts="09:42:09.520") -> OP:
    op = OP(op_type="plan_context_compacted", symbol="✓", label="plan_context_compacted",
            summary="stored=plan_context_summary.md", duration="8ms", timestamp=ts,
            op_id="event_11", trace_ref=".trismind/runs/run_001/trace.jsonl#L116")
    op.add_section("path", ".trismind/runs/latest/plan_context_summary.md")
    op.add_section("contains", "requirements, final plan, tool outputs, artifact refs")
    op.add_section("next_turn_context", "available")
    op.add_section("trace_ref", op.trace_ref)
    return op


def build_approval_required(ts="09:42:01.099", waiting=True) -> OP:
    op = OP(op_type="approval.required", symbol="⏸", label="approval.required",
            summary="tool=mcp.github.create_issue    waiting", timestamp=ts, op_id="event_10")
    op.add_section("tool", "mcp.github.create_issue")
    op.add_section("capability", "ticket.create")
    op.add_section("control", "user_confirm")
    op.add_section("effect", "network: github.com (write), repo: alice/market-research-agent")
    payload = op.add_section("payload_summary")
    payload.leaf("repo", "alice/market-research-agent")
    payload.leaf("title", '"AI coding assistants comparison"')
    payload.leaf("body", "from ws_001/reports/ai-coding-assistants.md, 3.4 KB")
    opts = op.add_section("options")
    opts.leaf("Allow once", "approve this one tool call")
    opts.leaf("Deny", "return to run without a reason command")
    opts.leaf("Details", "show full payload")
    op.add_section("timeout", "none (manual input required)")
    op.add_section("default", "(none)")
    op.add_section("context", "external write requires approval before tool execution")
    _add_audit(op, actor="system", action="approval.required",
               resource="mcp.github.create_issue", result="waiting",
               capability="ticket.create", control_strategy="user_confirm")
    if waiting:
        op.inline_hint = ["Approval ▸ choose Allow once, Deny, or Details; no default selection"]
    return op


def build_result_turn_completed(ts="09:42:29.900", failed=False, turn=1) -> OP:
    symbol = "✗" if failed else "✓"
    summary = f"turn={turn} no deliverable generated" if failed else f"turn={turn} artifacts=3"
    op = OP(op_type="turn.completed", symbol=symbol, label="turn.completed",
            summary=summary, duration="420ms", timestamp=ts, op_id="event_98",
            trace_ref=".trismind/runs/run_001/trace.jsonl#L118")
    op.inline_hint = ["final answer: reports/ai-coding-assistants.md / data/pricing.csv / evidence/sources.jsonl"
                      if not failed else "final answer: stopped before external publish"]
    op.add_section("status", "failed" if failed else "succeeded")
    op.add_section("message", (
        "Generated the AI coding assistants market research report at workspace/output/reports/ai-coding-assistants.md"
        if not failed else
        "The GitHub issue was not created because external writes were denied; local artifacts were not published."
    ))
    op.add_section("tokens", "output=612 total=4,820" if not failed else "output=96 total=1,340")
    budget = op.add_section("budget")
    budget.leaf("max_turns", "8")
    budget.leaf("max_tool_calls", "50")
    budget.leaf("max_cost", "$2.00")
    budget.leaf("used_tool_calls", "8" if not failed else "2")
    arts = op.add_section("artifacts", " (3)" if not failed else " (0)")
    if not failed:
        arts.leaf("reports/ai-coding-assistants.md", "workspace/output/reports/ai-coding-assistants.md")
        arts.leaf("data/pricing.csv", "workspace/output/data/pricing.csv")
        arts.leaf("evidence/sources.jsonl", "workspace/output/evidence/sources.jsonl")
    else:
        arts.leaf("(none)", "run stopped before publish result")
    nxt = op.add_section("next")
    if not failed:
        nxt.leaf("/artifacts", "list generated files")
        nxt.leaf("/diff", "inspect current run changes")
        nxt.leaf("plain text", "continue with a follow-up prompt")
    else:
        nxt.leaf("E", "jump to the blocking OP")
        nxt.leaf("T", "open trace for selected OP")
        nxt.leaf("plain text", "retry with a follow-up prompt after fixing the issue")
    if not failed:
        op.add_section("workspace.snapshot_id", "snap_005")
    op.add_section("trace_ref", op.trace_ref)
    _add_audit(op, actor="system", action="turn.complete",
               resource=f"sess_001/turn_{turn}",
               result="failed" if failed else "completed")
    return op


def build_assistant_response(ts="09:42:29.900", failed=False) -> OP:
    """Backward-compatible alias for older tests/call sites."""
    return build_result_turn_completed(ts=ts, failed=failed)


def build_result_run_end(ts="09:42:29.900", failed=False, turn=1) -> OP:
    """Backward-compatible alias. New code should use build_result_turn_completed."""
    return build_result_turn_completed(ts=ts, failed=failed, turn=turn)


def build_turn_completed(ts="09:42:30.580", turn=1, failed=False) -> OP:
    """doc 14：不再显示 turn 标记。label/summary 改为 run.completed，无 turn 字样。

    保留 op_type / section 结构以兼容既有测试；turn 参数仅用于内部审计资源名。
    """
    if failed:
        op = OP(op_type="turn.completed", symbol="✗", label="run.completed",
                summary="", duration="errors=2", timestamp=ts,
                op_id="event_99", trace_ref=".trismind/runs/run_001/trace.jsonl#L130")
        op.add_section("status", "failed")
        budget = op.add_section("budget")
        budget.leaf("max_turns", "8")
        budget.leaf("max_tool_calls", "50")
        budget.leaf("max_cost", "$2.00")
        budget.leaf("used_tool_calls", "2")
        errs = op.add_section("errors", " (2)")
        errs.leaf("[09:42:15.200] ✗ tool.web_search", "NETWORK_ERROR")
        errs.leaf("[09:42:18.450] ✗ tool.mcp.github.create_issue", "USER_DENIED")
        arts = op.add_section("artifacts", " (0)")
        arts.leaf("(none)", "run failed before final file_write")
        suggested = op.add_section("suggested")
        suggested.leaf("E", "jump to first error")
        suggested.leaf("/diff", "inspect partial changes")
        suggested.leaf("plain text", "retry with a follow-up prompt after fixing the issue")
        op.add_section("trace_ref", op.trace_ref)
        _add_audit(op, actor="system", action="turn.complete",
                   resource=f"sess_001/turn_{turn}", result="failed")
    else:
        op = OP(op_type="turn.completed", symbol="✓", label="run.completed",
                summary="artifacts=3", duration="18.4s tokens=4,820 cost=$0.06",
                timestamp=ts, op_id="event_99",
                trace_ref=".trismind/runs/run_001/trace.jsonl#L130")
        state = op.add_section("session_state")
        state.leaf("ctx", "31%")
        state.leaf("total_cost", "$0.10 (session total)")
        state.leaf("approvals", "1 (tool.mcp.github.create_issue)")
        budget = op.add_section("budget")
        budget.leaf("token", "4,820 / 50,000")
        budget.leaf("cost", "$0.06 / $2.00")
        budget.leaf("tool_calls", "8 / 50")
        budget.leaf("max_iterations", "1 / 8")
        budget.leaf("max_turns", "8")
        budget.leaf("max_tool_calls", "50")
        budget.leaf("max_cost", "$2.00")
        op.add_section("workspace.snapshot_id", "snap_005")
        op.add_section("termination_reason", "completed")
        arts = op.add_section("artifacts", " (3)")
        arts.leaf("reports/ai-coding-assistants.md", "3.4 KB")
        arts.leaf("data/pricing.csv", "0.7 KB")
        arts.leaf("evidence/sources.jsonl", "1.1 KB")
        suggested = op.add_section("suggested")
        suggested.leaf("/artifacts", "view files generated by this run")
        suggested.leaf("/diff", "inspect changes from this run")
        suggested.leaf("plain text", "continue with another instruction")
        op.add_section("trace_ref", op.trace_ref)
        _add_audit(op, actor="system", action="turn.complete",
                   resource=f"sess_001/turn_{turn}", result="completed")
    return op


def build_run_end(ts="09:42:30.580", turn=1, failed=False) -> OP:
    """Backward-compatible alias. New code should use build_turn_completed."""
    return build_turn_completed(ts=ts, turn=turn, failed=failed)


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
        build_knowledge_retrieval(query=prompt or "AI coding assistants competitors"),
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
        build_file_write(ts="09:42:09.240", filename="reports/ai-coding-assistants.md"),
        build_file_write(ts="09:42:09.300", filename="data/pricing.csv"),
        build_file_write(ts="09:42:09.360", filename="evidence/sources.jsonl"),
        build_workspace_snapshot(),
        build_plan_context_compacted(),
        build_turn_completed(),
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
        build_mcp_tool_call(ts="09:42:05.100", failed=True),  # GitHub auth 失败
        build_approval_required(ts="09:42:05.200", waiting=False),  # 用户批准 (y)
        build_mcp_tool_call(ts="09:42:05.800", failed=False),  # 重试成功

        # Phase 5: Content Fetching（含 warning）
        build_tool_call(ts="09:42:06.100", query="cursor.com", label="tool.url_fetcher"),
        build_warning_op(ts="09:42:06.800", label="tool.url_fetcher"),  # anthropic.com timeout

        # Phase 6: Composition
        build_skill_call(ts="09:42:08.000", name="table_composer", duration="1.0s"),
        build_tdc_decision(),
        build_file_write(ts="09:42:09.240", filename="reports/ai-coding-assistants.md"),
        build_file_write(ts="09:42:09.300", filename="data/pricing.csv"),
        build_file_write(ts="09:42:09.360", filename="evidence/sources.jsonl"),
        build_workspace_snapshot(),
        build_plan_context_compacted(),

        # Phase 7: Completion
        build_turn_completed(),
    ]

    # Phase 分组定义（phase_name, start_idx, end_idx）
    phases = [
        ("Session Setup", 0, 1),
        ("Knowledge Retrieval", 2, 2),
        ("Research & Data Collection", 3, 6),
        ("External Auth Required", 7, 9),
        ("Content Fetching", 10, 11),
        ("Composition", 12, 18),
        ("Completion", 19, 19),
    ]

    return phases, ops
