"""Run scope command checks for the latest interaction design.

Run:
  python -m devkit.tests.test_run_scope_commands
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod

state_mod.STATE_FILE = Path(tempfile.gettempdir()) / "devkit_run_scope_test_state.json"
if state_mod.STATE_FILE.exists():
    state_mod.STATE_FILE.unlink()

from devkit.app import DevKitApp
from devkit.style import strip_ansi
from devkit.ui.statusbar import render_statusbar
from devkit.ui.topbar import render_topbar
from devkit.ui.stream import render_plan
from devkit.ui.waterfall import render_op
from devkit import op_builders

_fails = []


def check(cond, msg):
    if cond:
        print(f"  ✓ {msg}")
    else:
        print(f"  ✗ FAIL: {msg}")
        _fails.append(msg)


def all_text(app):
    lines = []
    for m in app.stream.messages:
        if m.op:
            lines.append(render_op(m.op))
            # J5 之后折叠态首行只显示 label + 状态符号；summary/section 内容仅在展开态可见。
            # 测试关注的是"用户展开后能看到的语义"，故把 summary 与 section 值一并纳入断言文本。
            if m.op.summary:
                lines.append(m.op.summary)
            for node in m.op.sections:
                if node.value:
                    lines.append(f"{node.key} {node.value}")
        elif m.plan:
            lines.append(render_plan(m.plan))
        elif m.text:
            lines.append(m.text)
    return strip_ansi("\n".join(lines))


class FakeReadchar:
    def __init__(self, *keys):
        self.keys = list(keys)

    def readkey(self):
        if not self.keys:
            raise AssertionError("FakeReadchar exhausted")
        return self.keys.pop(0)


def fresh_run_app():
    root = Path(tempfile.gettempdir()) / "devkit_run_scope_project"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    (root / "metadata.yaml").write_text("name: market-research-agent-demo\n", encoding="utf-8")
    app = DevKitApp()
    app.state.current_project = "market-research-agent-demo"
    app.state.project_path = str(root)
    app.state.current_scope = "project"
    app.state.current_page = "Project"
    app.state.current_session = None
    app.state.current_workspace = None
    app.state.plan_control = "none"
    app.state.approval_behavior = "confirm"
    app.state.capability_tier = "auto"
    app.state.run_state = "idle"
    app.state.save()
    return app


def collect_editable_requirements(app, details="目标=竞品研究；范围=AI coding assistants；输出=Markdown 报告和 CSV；验收=引用完整"):
    app.dispatch(details)


def check_approval_panel():
    app = fresh_run_app()
    app.state.plan_control = "none"
    app.state.approval_behavior = "confirm"
    app.state.save()
    app.dispatch('/run --plan none "create github issue for market research report"')
    text = all_text(app)
    check(app.state.run_state == "waiting_approval", "approval.required enters waiting_approval")
    check(app.pending_wait_block is not None, "approval.required creates pending wait block")
    check(app._prompt_label() == "Approval", "approval wait owns Approval prompt")
    check("Approval ▸" in text and "○ Allow once" in text and "○ Deny" in text and "○ Details" in text,
          "Approval panel shows picker options")
    check("y = Allow once" not in text and "n = Deny" not in text and "d = Show" not in text,
          "Approval panel does not show y/n/d command hints")
    check("no option is preselected" in text, "Approval panel states no default selection")

    app.dispatch("Details")
    text = all_text(app)
    check(app.pending_wait_block is not None, "Details keeps approval pending")
    check(app._prompt_label() == "Approval", "Details returns to Approval prompt")
    check("approval.payload" in text, "Details shows approval payload")

    app.dispatch("Deny")
    text = all_text(app)
    check(app.pending_wait_block is None, "Deny clears approval wait block")
    check(app.state.run_state == "waiting_prompt", "Deny returns to run waiting prompt")
    check("approval.reason" not in text.lower(), "Deny does not ask for a reason command")


def check_choice_panel():
    app = fresh_run_app()
    app.state.plan_control = "none"
    app.state.approval_behavior = "confirm"
    app.state.save()
    app.dispatch('/run --plan none "研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV"')
    text = all_text(app)
    check(app.state.run_state == "waiting_approval", "no-plan market research skips user.ask and pauses on approval")
    check(app.pending_wait_block is not None and app.pending_wait_block.get("kind") == "market_research_network_approval",
          "no-plan market research creates network approval wait block")
    check(app._prompt_label() == "Approval", "no-plan market research owns Approval prompt")
    check("query.scoped" in text and "auto/global" in text,
          "no-plan market research scopes region automatically")
    check("Choice ▸" not in text and "user.ask" not in text,
          "no-plan market research does not show Choice panel")
    check("Execution plan" not in text and "Plan ▸" not in text and "Editor ▸" not in text,
          "no-plan market research does not create an editable plan")
    check("market_research_exporter.prepare" in text and "approval.required" in text,
          "no-plan market research prepares exporter and asks approval")

    app.dispatch("Deny")
    text = all_text(app)
    check(app.pending_wait_block is None, "No-plan network Deny clears wait block")
    check(app.state.run_state == "waiting_prompt", "No-plan network Deny continues to waiting prompt")
    check("source.gap" in text and "network_denied" not in text, "No-plan Deny records source gap without reason command")
    check("market_research_exporter.export_report" in text, "No-plan Deny fallback still exports report")
    check("reports/ai-coding-assistants.md" in text and "data/pricing.csv" in text and "evidence/sources.jsonl" in text,
          "No-plan Deny fallback writes market research artifacts")

    allow_app = fresh_run_app()
    allow_app.state.plan_control = "none"
    allow_app.state.approval_behavior = "confirm"
    allow_app.state.save()
    allow_app.dispatch('/run --plan none "研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV"')
    text = all_text(allow_app)
    check(allow_app.state.run_state == "waiting_approval", "No-plan direct prompt pauses for network approval")
    check("query.scoped" in text and "auto/global" in text,
          "No-plan direct prompt records automatic global scope")
    allow_app.dispatch("Allow once")
    text = all_text(allow_app)
    check(allow_app.pending_wait_block is not None, "First Allow once opens next network approval wait")
    check(allow_app.pending_wait_block.get("target") == "https://github.com/features/copilot/plans",
          "First Allow once advances approval target to GitHub")
    check(allow_app.state.run_state == "waiting_approval", "First Allow once keeps run paused for next approval")
    check("approval.resolved" in text and "allow_once" in text, "Allow once records approval")
    check("network.http.get" in text and "https://cursor.com/pricing" in text,
          "Allow once fetches official pricing page")
    check("https://github.com/features/copilot/plans" in text and "Approval ▸" in text,
          "First Allow once renders second Approval page")

    allow_app.dispatch("Allow this host for current session")
    text = all_text(allow_app)
    check(allow_app.pending_wait_block is None, "Second host approval clears network approval wait")
    check(allow_app.state.run_state == "waiting_prompt", "Second host approval completes run to waiting prompt")
    check("allow_host_session" in text, "Second approval records host session scope")
    check("https://github.com/features/copilot/plans" in text and "https://anthropic.com/claude-code" in text,
          "Second approval fetches remaining official pricing pages")
    check("market_research_exporter.export_report" in text, "Host approval exports market research report")

    app = fresh_run_app()
    app.state.plan_control = "editable"
    app.state.approval_behavior = "all"
    app.state.capability_tier = "advanced"
    app.state.save()
    app.dispatch('/run --plan editable "研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV"')
    text = all_text(app)
    check(app.state.run_state == "waiting_user", "editable market research prompt pauses on user.ask")
    check(app.pending_wait_block is not None, "editable user.ask creates pending wait block")
    # doc 14 L2：选项在下方交互区 footer（option_list），不再在瀑布流打字幕
    ol = app.pending_wait_block.get("option_list", [])
    labels = [o[1] for o in ol]
    check("US" in labels and "EU" in labels and "Global" in labels and "Custom" in labels,
          "Editable Choice panel shows region options（footer）")
    check(app.pending_wait_block.get("index", 0) == 0, "Choice 面板默认停在第一项")

    app.dispatch("Custom")
    text = all_text(app)
    check(app.pending_wait_block is not None, "Custom keeps wait block for text input")
    check(app._prompt_label() == "Input", "Custom opens Input prompt")
    check("Input ▸" in text and "Pricing region or market scope" in text,
          "Input panel asks for market scope")

    app.dispatch("")
    text = all_text(app)
    check(app.pending_wait_block is not None, "Empty custom input keeps wait block")
    check(app._prompt_label() == "Input", "Empty custom input stays on Input prompt")
    check("input.validation_failed" in text and "value is required for Custom" in text,
          "Empty custom input shows validation failure")

    app.dispatch("EU public sector")
    text = all_text(app)
    check(app.pending_wait_block is None, "Editable custom answer clears wait block")
    check(app.state.run_state == "waiting_user" and app._prompt_label() == "Requirement",
          "Editable custom answer opens requirement collection")
    check(app.pending_plan is None, "Editable custom answer does not create plan before requirements")
    check("query.rewritten" in text and "EU public sector" in text,
          "Custom answer rewrites query and records selected scope")
    check("Requirement ▸" in text and "variables.default_region=EU public sector" in text,
          "Editable custom answer carries selected scope into requirements")
    collect_editable_requirements(app, "目标=比较定价定位差异；输出=Markdown 报告和 CSV；验收=含引用和证据日志")
    text = all_text(app)
    check(app.state.run_state == "plan_review", "Editable requirements generate plan review")
    check(app.pending_plan is not None, "Editable requirements create pending plan")
    check("requirement.collected" in text and "plan.generated" in text,
          "Editable requirements are collected before plan generation")
    check("based_on   variables.default_region=EU public sector" in text,
          "Editable plan records custom selected scope")

    us_app = fresh_run_app()
    us_app.state.plan_control = "editable"
    us_app.state.approval_behavior = "all"
    us_app.state.capability_tier = "advanced"
    us_app.state.save()
    us_app.dispatch('/run --plan editable "研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV"')
    us_app.dispatch("US")
    text = all_text(us_app)
    check(us_app.state.run_state == "waiting_user" and us_app._prompt_label() == "Requirement",
          "US choice opens editable requirement collection")
    check("query.scoped" in text and "US public pricing pages" in text,
          "US choice records US-specific query scope")
    collect_editable_requirements(us_app, "目标=US 公开定价对比；输出=Markdown+CSV；验收=官方来源")
    text = all_text(us_app)
    check(us_app.state.run_state == "plan_review", "US requirements open editable plan review")
    check("plan.generated" in text and "based_on   variables.default_region=US" in text,
          "US requirements generate editable plan")

    eu_app = fresh_run_app()
    eu_app.state.plan_control = "editable"
    eu_app.state.approval_behavior = "all"
    eu_app.state.capability_tier = "advanced"
    eu_app.state.save()
    eu_app.dispatch('/run --plan editable "研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV"')
    eu_app.dispatch("EU")
    eu_text = all_text(eu_app)
    check(eu_app.state.run_state == "waiting_user" and eu_app._prompt_label() == "Requirement",
          "EU choice opens editable requirement collection")
    check("query.rewritten" in eu_text and "EU procurement, VAT, public sector terms" in eu_text,
          "EU choice records EU-specific query rewrite")
    check("US-only enterprise discounts" in eu_text,
          "EU choice excludes US-only assumptions")
    collect_editable_requirements(eu_app, "目标=EU 采购语境定价对比；输出=Markdown+CSV；验收=标注来源缺口")
    eu_text = all_text(eu_app)
    check(eu_app.state.run_state == "plan_review", "EU requirements open editable plan review")
    check("plan.generated" in eu_text and "based_on   variables.default_region=EU" in eu_text,
          "EU requirements generate editable plan")

    global_app = fresh_run_app()
    global_app.state.plan_control = "editable"
    global_app.state.approval_behavior = "all"
    global_app.state.capability_tier = "advanced"
    global_app.state.save()
    global_app.dispatch('/run --plan editable "研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV"')
    global_app.dispatch("Global")
    global_text = all_text(global_app)
    check(global_app.state.run_state == "waiting_user" and global_app._prompt_label() == "Requirement",
          "Global choice opens editable requirement collection")
    check("query.rewritten" in global_text and "global comparable public pricing" in global_text,
          "Global choice records global-specific query rewrite")
    check("single-region assumptions" in global_text,
          "Global choice excludes single-region assumptions")
    collect_editable_requirements(global_app, "目标=全球可比公开定价；输出=Markdown+CSV；验收=统一口径")
    global_text = all_text(global_app)
    check(global_app.state.run_state == "plan_review", "Global requirements open editable plan review")
    check("plan.generated" in global_text and "based_on   variables.default_region=Global" in global_text,
          "Global requirements generate editable plan")


def check_confirm_wait_block():
    app = fresh_run_app()
    app.state.plan_control = "none"
    app.state.approval_behavior = "confirm"
    app.state.save()
    app.dispatch('/run --plan none "Confirm before continuing with optional report update"')
    text = all_text(app)
    check(app.state.run_state == "waiting_user", "confirm prompt pauses on user.ask")
    check(app.pending_wait_block is not None and app.pending_wait_block.get("kind") == "user_confirm",
          "confirm prompt creates generic user_confirm wait block")
    check(app._prompt_label() == "Confirm", "user_confirm owns Confirm prompt")
    check("Confirm ▸" in text and "○ Yes" in text and "○ No" in text,
          "Confirm page shows yes/no picker")
    check("no option is preselected" in text, "Confirm page states no default selection")
    check("/approve" not in text.split("Confirm ▸")[-1] and "/reject" not in text.split("Confirm ▸")[-1],
          "Confirm page does not expose approval slash commands")

    app.dispatch("Maybe")
    text = all_text(app)
    check(app.pending_wait_block is not None, "Invalid confirm answer keeps wait block")
    check(app._prompt_label() == "Confirm", "Invalid confirm answer stays on Confirm prompt")
    check("confirm.invalid" in text and "Choose: Yes · No" in text,
          "Invalid confirm answer shows expected choices")

    app.dispatch("Esc")
    text = all_text(app)
    check(app.pending_wait_block is not None, "Esc keeps Confirm wait block")
    check("run.paused" in text and "page       Confirm" in text,
          "Esc keeps run paused on Confirm page")

    app.dispatch("No")
    text = all_text(app)
    check(app.pending_wait_block is None, "No clears Confirm wait block")
    check(app.state.run_state == "waiting_prompt", "No returns to Run prompt")
    check("selected   No" in text and "optional step skipped" in text,
          "No branch records skipped optional step")

    yes_app = fresh_run_app()
    yes_app.state.plan_control = "none"
    yes_app.state.approval_behavior = "confirm"
    yes_app.state.save()
    yes_app.dispatch('/run --plan none "Confirm before continuing with optional report update"')
    yes_app.dispatch("Yes")
    yes_text = all_text(yes_app)
    check(yes_app.pending_wait_block is None, "Yes clears Confirm wait block")
    check(yes_app.state.run_state == "waiting_prompt", "Yes completes back to Run prompt")
    check("selected   Yes" in yes_text and "confirmed; continue Waterfall" in yes_text,
          "Yes branch records confirmation")
    check("run.completed" in yes_text and "reports/ai-coding-assistants.md" in yes_text,
          "Yes branch continues Waterfall and writes artifacts")


def check_plan_panel():
    locked_app = fresh_run_app()
    locked_app.dispatch('/run --plan locked "研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV"')
    text = all_text(locked_app)
    check(locked_app.state.run_state == "plan_review", "locked run pauses on Plan review")
    check(locked_app.pending_plan is not None and locked_app.pending_plan.control == "locked",
          "locked run creates locked pending plan")
    # M1：locked Plan 的接受/对话修改动作移到下方交互区 footer 小面板
    panel = locked_app.pending_plan_panel
    panel_labels = [opt[1] for opt in (panel or {}).get("options", [])]
    check(panel is not None and "接受并执行" in panel_labels and "对话修改" in panel_labels,
          "locked Plan shows accept/other information actions")
    check("auto-executing" not in text,
          "locked Plan render no longer says auto-executing")
    check("Start execution · Regenerate plan" not in text.split("Plan ▸")[-1],
          "locked Plan does not show editable Plan actions")
    locked_app.dispatch("Other information")
    check(locked_app._prompt_label() == "Input", "locked Other information opens Input prompt")
    locked_app.dispatch("也比较企业安全能力，并保持 CSV 字段顺序稳定")
    text = all_text(locked_app)
    check("plan.feedback.received" in text and "plan_feedback_not_user_ask" in text,
          "locked feedback is recorded as plan conversation, not user.ask")
    check(locked_app.state.run_state == "plan_review", "locked feedback returns to Plan review")
    check(any(step.type == "refine" for step in locked_app.pending_plan.steps),
          "locked feedback updates plan draft")
    locked_app.dispatch("Accept and execute")
    text = all_text(locked_app)
    check("plan.accepted" in text and "plan_feedback_not_user_ask" in text,
          "locked Accept and execute records plan acceptance")
    check("Choice ▸" not in text.split("plan.accepted")[-1],
          "locked Accept and execute does not enter user.ask Choice")
    check(locked_app.state.run_state == "waiting_approval", "locked accepted run pauses for tool approval")
    check(locked_app.pending_wait_block is not None and locked_app.pending_wait_block.get("kind") == "market_research_network_approval",
          "locked accepted run still requires tool approval")
    check("query.scoped" in text and "current plan mode uses automatic scope" in text,
          "locked accepted run uses auto scope instead of model question")

    app = fresh_run_app()
    app.dispatch('/run --plan editable --approval all "继续同一份报告，但补充 Windsurf 和 Qodo，并检查 CSV 字段顺序"')
    text = all_text(app)
    check(app.state.run_state == "waiting_user" and app._prompt_label() == "Requirement",
          "editable run enters Requirement collection before Plan")
    check(app.pending_plan is None, "editable run does not create pending plan before requirements")
    check("Requirement ▸" in text and "requirement_phase" in text,
          "editable run renders Requirement page")
    collect_editable_requirements(app, "目标=继续报告；范围=补充 Windsurf 和 Qodo；输出=保持 CSV 字段顺序；验收=可执行计划")
    text = all_text(app)
    check(app.state.run_state == "plan_review", "editable requirements enter Plan review")
    check(app.pending_plan is not None, "editable requirements create pending plan")
    check(app._prompt_label() == "Plan", "Plan review owns Plan prompt")
    check("Plan ▸" in text and "Start execution" in text and "Other information" in text and "e Editor" in text,
          "Plan panel shows panel actions")
    plan_panel = text.split("Plan ▸")[-1]
    check("Regenerate plan" not in plan_panel and "i/a insert" not in plan_panel and "dd delete" not in plan_panel,
          "Plan review omits regenerate/insert/delete actions")
    check("s step" not in plan_panel and "c continue" not in plan_panel,
          "Plan review does not show execution controls before approval")
    status = strip_ansi(render_statusbar(app.state))
    check("i/a insert" not in status and "s step" not in status and "c continue" not in status,
          "Plan statusbar omits insert and execution controls before approval")
    # M2：Plan 动作提示行已从状态栏移除，统一走下方交互区 footer 小面板
    check("Start execution" not in status and "Other information" not in status,
          "Plan statusbar no longer duplicates review actions (moved to interaction footer)")

    before = len(app.stream.messages)
    app.dispatch("/approve")
    delta = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("command.blocked" in delta and "scope=run" in delta, "/approve remains blocked during Plan review")

    app.dispatch("Other information")
    check(app._prompt_label() == "Input", "editable Other information opens Input prompt")
    n_feedback = len(app.pending_plan.steps)
    app.dispatch("保持 CSV 字段顺序稳定，并补充企业安全能力对比")
    text = all_text(app)
    check("plan.feedback.received" in text and "conversation_feedback" in text,
          "editable feedback is recorded as plan conversation")
    check(len(app.pending_plan.steps) == n_feedback + 1 and app.pending_plan.steps[-1].type == "refine",
          "editable feedback updates plan draft")

    selected_before = app.pending_plan.selected_step
    app.dispatch("j")
    check(app.pending_plan.selected_step == selected_before + 1, "Plan j moves selected step down")
    app.dispatch("k")
    check(app.pending_plan.selected_step == selected_before, "Plan k moves selected step up")

    editor_app = fresh_run_app()
    editor_app.dispatch('/run --plan editable "Review plan editor behavior"')
    collect_editable_requirements(editor_app, "目标=review plan editor behavior；输出=editable plan；验收=editor can open plan.yaml")
    editor_app.dispatch("e")
    pending_editor = editor_app.state.pending_editor or {}
    check(editor_app.state.current_page == "Editor", "Plan e enters built-in Editor page")
    check(editor_app._prompt_label() == "Editor", "Plan editor owns Editor prompt")
    check(pending_editor.get("file", "").startswith(".trismind/sessions/") and pending_editor.get("file", "").endswith("/plan.yaml"),
          "Plan e opens session-scoped plan.yaml")
    check("Editor ▸ .trismind/sessions/" in all_text(editor_app), "Plan e renders Editor panel")
    editor_app.dispatch("j")
    check((editor_app.state.pending_editor or {}).get("cursor", 0) == 1,
          "Plan editor j moves cursor down")
    editor_app.dispatch("k")
    check((editor_app.state.pending_editor or {}).get("cursor", 0) == 0,
          "Plan editor k moves cursor up")
    editor_app.dispatch("k")
    check((editor_app.state.pending_editor or {}).get("cursor", 0) == 0,
          "Plan editor k stops at first line")
    editor_app.handler.cmd_ex("wq")
    check(editor_app.state.current_scope == "run" and editor_app.state.current_page == "Run",
          "Plan editor :wq returns to Run Plan scope")
    check(editor_app._prompt_label() == "Plan", "Plan editor returns to Plan prompt")

    for removed in ("i", "Regenerate plan", "dd"):
        before = len(app.stream.messages)
        app.dispatch(removed)
        delta = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
        check("plan.action.removed" in delta, f"Plan {removed} is removed from editable review")

    app.dispatch("s")
    check("plan.not_approved" in all_text(app), "Plan s is blocked before approval")

    app.dispatch("Start execution")
    check(app.state.plan_phase == "approved", "Plan Start execution approves plan")
    check(app.state.run_state == "plan_paused", "Approved plan waits for execution controls")
    post_approval = all_text(app).split("plan.approved")[-1]
    check("s step current" in post_approval and "c continue from current" in post_approval,
          "Approved plan shows s/c execution controls")
    approved_plan = strip_ansi(render_plan(app.pending_plan))
    check("Plan ▸ s" in approved_plan and "Plan ▸ c" in approved_plan and "Start execution" not in approved_plan,
          "Approved Plan render switches from approval actions to s/c controls")
    check("i/a insert" not in approved_plan and "Regenerate plan" not in approved_plan,
          "Approved Plan render omits removed insert/regenerate actions")
    status = strip_ansi(render_statusbar(app.state))
    # M2：s/c 执行控制在 Plan 面板（render_plan）内展示，状态栏不再重复
    check("i/a insert" not in status,
          "Approved Plan statusbar omits insert controls (s/c live in the Plan panel)")
    before = len(app.stream.messages)
    app.dispatch("Other information")
    delta = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("plan.frozen" in delta and app._prompt_label() == "Plan",
          "Approved Plan rejects conversational edits")
    before = len(app.stream.messages)
    app.dispatch("e")
    delta = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("plan.frozen" in delta and app.state.current_page == "Run",
          "Approved Plan rejects editor edits")
    app.dispatch("s")
    check(app.state.run_state == "plan_paused", "Plan s pauses after one approved step")
    check("plan.step.running" in all_text(app), "Plan s emits step running after approval")

    app.dispatch("c")
    check(app.pending_plan is None, "Plan c clears pending plan after continuing")
    check(app.state.run_state == "waiting_prompt", "Plan c continues run to waiting prompt")

    app2 = fresh_run_app()
    app2.dispatch('/run --plan editable "Review execution plan behavior"')
    collect_editable_requirements(app2, "目标=review execution plan behavior；输出=editable plan；验收=s/c controls")
    app2.dispatch("Start execution")
    check(app2.pending_plan is not None, "Plan Start execution keeps approved plan for s/c")
    check(app2.state.run_state == "plan_paused", "Plan Start execution enters approved execution control")
    app2.pending_plan.selected_step = 3
    app2.dispatch("c")
    text = all_text(app2)
    check("plan.continue" in text and "step       3" in text,
          "Plan c reports the selected start step")
    check("title      " in text,
          "Plan c reports the selected step title")

    flow_app = fresh_run_app()
    flow_app.dispatch('/run --plan editable --approval all "研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV"')
    text = all_text(flow_app)
    check(flow_app.state.run_state == "waiting_user" and flow_app.pending_wait_block is not None,
          "editable pricing flow asks model question before plan")
    check(flow_app.pending_plan is None, "editable pricing flow does not create plan before answer")
    check(bool(flow_app.pending_wait_block.get("option_list")),
          "editable pre-plan question uses no-default Choice panel（footer）")
    flow_app.dispatch("US")
    text = all_text(flow_app)
    check(flow_app.state.run_state == "waiting_user" and flow_app._prompt_label() == "Requirement",
          "editable answer opens requirement collection before Plan")
    check(flow_app.pending_plan is None, "editable answer does not create plan before requirements")
    check("Requirement ▸" in text and "variables.default_region=US" in text,
          "editable requirement records answered region")
    collect_editable_requirements(flow_app, "目标=AI coding assistants 定价定位差异；范围=US；输出=Markdown 报告和 CSV；验收=证据日志")
    text = all_text(flow_app)
    check(flow_app.state.run_state == "plan_review", "editable requirements create Plan review")
    check(flow_app.pending_plan is not None and flow_app.pending_plan.control == "editable",
          "editable requirements create editable plan")
    check("requirement.collected" in text and "plan.generated" in text and "variables.default_region=US" in text,
          "editable plan records answered region and collected requirements")
    flow_app.dispatch("Other information")
    check(flow_app._prompt_label() == "Input", "editable plan conversation opens Input")
    flow_app.dispatch("增加企业安全能力，并确保 CSV 字段顺序稳定")
    check(any(step.type == "refine" for step in flow_app.pending_plan.steps),
          "editable plan conversation modifies plan")
    flow_app.dispatch("s")
    check("plan.not_approved" in all_text(flow_app), "editable flow blocks step before approval")
    flow_app.dispatch("e")
    check(flow_app._prompt_label() == "Editor", "editable flow supports editor modification before approval")
    flow_app.handler.cmd_ex("wq")
    check(flow_app._prompt_label() == "Plan", "editable flow editor returns to Plan")
    flow_app.dispatch("Start execution")
    check(flow_app.state.plan_phase == "approved", "editable flow approves plan before execution")
    flow_app.dispatch("s")
    check(flow_app.state.run_state == "plan_paused", "editable flow can execute one focused step after approval")
    flow_app.dispatch("c")
    text = all_text(flow_app)
    check(flow_app.state.run_state == "waiting_approval", "editable continue pauses for tool approval")
    check(flow_app.pending_wait_block is not None and flow_app.pending_wait_block.get("kind") == "market_research_network_approval",
          "editable continue opens market research approval")
    check("Approval ▸" in text and "network.http.get" in text,
          "editable continue displays Approval page")
    flow_app.dispatch("Allow once")
    check(flow_app.state.run_state == "waiting_approval", "editable first approval pauses for second tool approval")
    flow_app.dispatch("Allow this host for current session")
    text = all_text(flow_app)
    check(flow_app.state.run_state == "waiting_prompt", "editable approval flow completes to waiting prompt")
    check("run.completed" in text and "reports/ai-coding-assistants.md" in text,
          "editable approval flow ends with artifacts")


def check_waterfall_artifacts():
    app = fresh_run_app()
    app.dispatch('/run --plan none "Compare AI coding assistants positioning and export a market report"')
    text = all_text(app)
    check("run.completed" in text, "Waterfall ends with run.completed（doc 14 无 turn）")
    check("run_end" not in text, "Waterfall does not expose legacy run_end")
    check("market_research_exporter.prepare" in text, "Waterfall prepares market research exporter")
    check("market_research_exporter.export_report" in text, "Waterfall exports via market research exporter")
    for legacy_tool in ("tool.web_search", "tool.url_fetcher", "table_composer"):
        check(legacy_tool not in text, f"Waterfall omits legacy {legacy_tool}")
    for artifact in (
        "reports/ai-coding-assistants.md",
        "data/pricing.csv",
        "evidence/sources.jsonl",
    ):
        check(artifact in text, f"Waterfall exposes {artifact}")
    for legacy in ("comparison-table.md", "metadata.json", "summary.txt"):
        check(legacy not in text, f"Waterfall hides legacy {legacy}")

    app.dispatch("/artifacts")
    artifact_text = all_text(app).split("Workspace Artifacts")[-1]
    check("reports/ai-coding-assistants.md" in artifact_text, "/artifacts lists report")
    check("data/pricing.csv" in artifact_text, "/artifacts lists CSV")
    check("evidence/sources.jsonl" in artifact_text, "/artifacts lists evidence")
    check("comparison-table.md" not in artifact_text, "/artifacts omits legacy comparison table")

    app.dispatch("/diff")
    diff_text = all_text(app).split("run.diff")[-1]
    check("workspace/output/reports/ai-coding-assistants.md" in diff_text, "/diff lists report path")
    check("workspace/output/data/pricing.csv" in diff_text, "/diff lists CSV path")
    check("workspace/output/evidence/sources.jsonl" in diff_text, "/diff lists evidence path")


def check_multiturn_mode_inheritance():
    locked_app = fresh_run_app()
    locked_app.dispatch('/run --plan locked --approval confirm "Initial market report"')
    locked_app.dispatch("Accept and execute")
    before = len(locked_app.stream.messages)
    locked_app.dispatch("Add a team-size column to the report")
    delta = all_text(locked_app)
    check("╌" in delta, "follow-up prompt emits a faint round divider (doc 14 无 turn)")
    check(locked_app.state.plan_control == "locked" and locked_app.state.approval_behavior == "confirm",
          "follow-up prompt keeps locked/confirm mode")
    new_messages = locked_app.stream.messages[before:]
    check(any(m.plan and m.plan.control == "locked" for m in new_messages),
          "locked follow-up shows a Plan before execution")
    check(locked_app.state.run_state == "plan_review", "locked follow-up waits for plan accept or feedback")
    locked_app.dispatch("Accept and execute")
    check(locked_app.state.run_state == "waiting_prompt", "locked follow-up completes after acceptance")

    editable_app = fresh_run_app()
    editable_app.dispatch('/run --plan none "Initial market report"')
    editable_app.dispatch("/mode")
    editable_app.dispatch("set plan=editable")
    editable_app.dispatch("set approval=all")
    editable_app.dispatch("")
    before = len(editable_app.stream.messages)
    editable_app.dispatch("Continue the report with Windsurf and Qodo")
    delta = all_text(editable_app)
    check("╌" in delta, "editable follow-up emits a faint round divider (doc 14 无 turn)")
    check(editable_app.state.plan_control == "editable" and editable_app.state.approval_behavior == "all",
          "editable follow-up keeps editable/all mode")
    check(editable_app.state.run_state == "waiting_user" and editable_app._prompt_label() == "Requirement",
          "editable follow-up enters Requirement collection")
    check(editable_app.pending_plan is None, "editable follow-up does not create pending plan before requirements")
    new_messages = editable_app.stream.messages[before:]
    check(any("Requirement ▸" in strip_ansi(m.text or "") for m in new_messages),
          "editable follow-up renders Requirement block")
    collect_editable_requirements(editable_app, "目标=继续报告；范围=补充 Windsurf 和 Qodo；输出=更新 Markdown 和 CSV；验收=字段稳定")
    check(editable_app.state.run_state == "plan_review", "editable follow-up requirements enter Plan review")
    check(editable_app.pending_plan is not None, "editable follow-up requirements create pending plan")
    new_messages = editable_app.stream.messages[before:]
    check(any(m.plan and m.plan.control == "editable" for m in new_messages),
          "editable follow-up renders editable Plan block after requirements")
    check("turn.completed" not in "\n".join(strip_ansi(m.text or "") for m in new_messages),
          "editable follow-up waits instead of completing immediately")


def check_run_normal_mode():
    app = fresh_run_app()
    app.dispatch('/run --plan none "Compare AI coding assistants positioning and export a market report"')
    app.stream.add_op(op_builders.build_source_gap(ts="09:42:55.000", vendor="TestVendor"))
    app.stream.add_op(op_builders.build_mcp_tool_call(ts="09:42:56.000", failed=True))
    app.render = lambda *args, **kwargs: None
    nav = app.stream.navigable_ops()
    check(bool(nav), "NORMAL mode has navigable Waterfall items")

    app._switch_mode("NORMAL")
    app.cursor_msg_idx = nav[0]
    app._normal_loop(FakeReadchar("j"))
    check(app.cursor_msg_idx == nav[1], "NORMAL j moves to next Waterfall item")
    app._normal_loop(FakeReadchar("k"))
    check(app.cursor_msg_idx == nav[0], "NORMAL k moves to previous Waterfall item")

    expandable = next(i for i in nav if app.stream.messages[i].op and app.stream.messages[i].op.sections)
    app.cursor_msg_idx = expandable
    app._normal_loop(FakeReadchar("\n"))
    check(app.stream.messages[expandable].op.expanded, "NORMAL Enter expands selected OP")
    app._normal_loop(FakeReadchar("c"))
    check(not app.stream.messages[expandable].op.expanded, "NORMAL c collapses selected OP")

    app.cursor_msg_idx = nav[0]
    # M3：E 键改为 Shift+Enter（定位下一个错误并展开）
    app._normal_loop(FakeReadchar("\x1b[13;2u"))
    err = app.stream.messages[app.cursor_msg_idx].op
    check(err and err.is_error and err.expanded, "NORMAL Shift+Enter jumps to next error and expands it")
    app._normal_loop(FakeReadchar("W"))
    warn = app.stream.messages[app.cursor_msg_idx].op
    check(warn and warn.is_warning and warn.expanded, "NORMAL W jumps to next warning and expands it")

    before = len(app.stream.messages)
    # M3：T 键改为 Ctrl+O（打开所在 trace）
    app._normal_loop(FakeReadchar("\x0f"))
    trace_delta = all_text(app).splitlines()[before:]
    check("trace.open" in "\n".join(trace_delta) or "trace.open" in all_text(app),
          "NORMAL Ctrl+O opens nearest trace")

    app._do_search("tool")
    check(len(app.search_matches) >= 2, "NORMAL /pattern search records matches")
    first_match = app.cursor_msg_idx
    app._normal_loop(FakeReadchar("n"))
    check(app.cursor_msg_idx != first_match, "NORMAL n moves to next search match")
    app._normal_loop(FakeReadchar("N"))
    check(app.cursor_msg_idx == first_match, "NORMAL N moves to previous search match")

    app.state.plan_control = "locked"
    app.state.approval_behavior = "confirm"
    app.state.pending_mode = None
    app.state.edit_mode = "NORMAL"
    app._normal_loop(FakeReadchar("P"))
    app._normal_loop(FakeReadchar("A"))
    check(app.state.edit_mode == "NORMAL", "Shift+P/A do not leave NORMAL mode")
    check(app.state.plan_control == "locked" and app.state.approval_behavior == "confirm",
          "Shift+P/A do not mutate plan or approval mode")
    check(app.state.pending_mode is None, "Shift+P/A do not open Mode picker")

    app._normal_loop(FakeReadchar(":"))
    app.ex_buffer = "diff"
    app._normal_loop(FakeReadchar("\n"))
    check("run.diff" in all_text(app), "NORMAL :diff opens run diff")

    app._switch_mode("NORMAL")
    app._normal_loop(FakeReadchar(":"))
    app.ex_buffer = "open-trace"
    app._normal_loop(FakeReadchar("\n"))
    check("trace.open" in all_text(app), "NORMAL :open-trace opens trace")

    app._switch_mode("NORMAL")
    app._normal_loop(FakeReadchar(":"))
    app.ex_buffer = "next-error"
    app._normal_loop(FakeReadchar("\n"))
    check("error.focus" in all_text(app), "NORMAL :next-error jumps to an error")

    app._switch_mode("NORMAL")
    app._normal_loop(FakeReadchar(":"))
    app.ex_buffer = "write normal/trace.json"
    app._normal_loop(FakeReadchar("\n"))
    trace_path = Path(app.state.project_path) / ".trismind" / "runs" / "normal" / "trace.json"
    check(trace_path.exists(), "NORMAL :write creates nested trace path")
    check("trace exported" in all_text(app), "NORMAL :write reports export")

    app._switch_mode("NORMAL")
    app._normal_loop(FakeReadchar(":"))
    app.ex_buffer = "q"
    app._normal_loop(FakeReadchar("\n"))
    check(app.state.edit_mode == "INSERT", "NORMAL :q returns to INSERT")

    app._switch_mode("NORMAL")
    app.cursor_msg_idx = expandable
    app.stream.messages[expandable].op.expanded = True
    app._normal_loop(FakeReadchar("\x1b"))
    check(app.state.edit_mode == "INSERT", "NORMAL Esc returns to INSERT")
    # doc 14 K3：Esc 干净退回 INSERT，不再顺带折叠光标 op（用 c 折叠）


def main():
    print("=" * 60)
    print("run scope command checks")
    print("=" * 60)

    app = fresh_run_app()
    app.dispatch("/run")
    check(app.state.run_state == "waiting_prompt", "/run without prompt enters Run waiting_prompt")
    check(app.state.current_scope == "run", "/run switches current scope to run")
    check(app._prompt_label().startswith("run:"), "prompt label is run:<session>")
    setup_text = all_text(app)
    check("run.setup" in setup_text, "/run without prompt emits run.setup")
    # doc 14 I1/G1 + N1：不再打印伪 picker，也不再往瀑布流打"改模式用 /mode"提示
    check("session.started" in setup_text, "/run setup 显示 session.started 摘要")
    check("改模式用 /mode" not in setup_text, "/run setup 不再往瀑布流打改模式提示（N1）")
    check("plan_control   none" in setup_text, "/run setup 默认 no-plan")
    check("mode_source" in setup_text, "/run setup records mode source")
    # 图47：不再往瀑布流打"等待输入 prompt..."提示（改由输入框占位提示承载）
    check(app.state.run_state == "waiting_prompt",
          "/run setup enters waiting_prompt state after session.started")

    no_plan_app = fresh_run_app()
    no_plan_app.dispatch("/run")
    no_plan_app.dispatch("研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV")
    no_plan_text = all_text(no_plan_app)
    check("╌" in no_plan_text or "query.scoped" in no_plan_text,
          "no-plan prompt goes straight to Waterfall (doc 14 无 turn/trigger 回显)")
    check("query.scoped" in no_plan_text and "approval.required" in no_plan_text,
          "no-plan market research goes directly to Waterfall plus approval")
    check("Choice ▸" not in no_plan_text and "user.ask" not in no_plan_text,
          "no-plan market research does not ask model questions")
    check("Execution plan" not in no_plan_text and "Plan ▸" not in no_plan_text and "Editor ▸" not in no_plan_text,
          "no-plan market research does not create or edit a plan")

    stale_app = fresh_run_app()
    stale_session = stale_app.state.new_session()
    stale_app.state.plan_control = "editable"
    stale_app.state.approval_behavior = "all"
    stale_app.state.capability_tier = "advanced"
    stale_app.state.run_state = "idle"
    stale_app.state.current_scope = "project"
    stale_app.state.save()
    stale_app.dispatch(f"/run --session {stale_session}")
    stale_setup = all_text(stale_app)
    check(stale_app.state.plan_control == "none" and stale_app.state.run_structure == "automatic",
          "/run --session does not inherit stale editable mode（doc 14：state 重置为 none/auto）")
    stale_app.dispatch("研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV")
    stale_prompt = all_text(stale_app)
    check(stale_app.state.plan_control == "none",
          "prompt after resumed session uses no-plan by default (doc 14 无 trigger 回显)")

    app.dispatch("/help")
    help_text = all_text(app).split("TrisMind DevKit Help · run scope")[-1]
    for allowed in ("plain text", "/help", "/mode", "/artifacts", "/diff", "/exit"):
        check(allowed in help_text, f"{allowed} appears in Run help")
    for forbidden in ("/login", "/submit", "/test", "/approve", "/approval", "/reject", "/skip", "/back", "/run --end"):
        check(forbidden not in help_text, f"{forbidden} is absent from Run help")

    suggestions = {c.text for c in app.registry.suggest("/")}
    check({"/help", "/mode", "/artifacts", "/diff", "/exit"}.issubset(suggestions),
          "Run completion includes only Run command surface")
    for forbidden in ("/login", "/submit", "/test", "/approve", "/approval", "/reject", "/skip", "/run"):
        check(forbidden not in suggestions, f"{forbidden} hidden from Run completion")

    session_before = app.state.current_session
    for blocked in ("/submit", "/test", "/approve", "/approval", "/reject", "/skip", '/run "another prompt"'):
        before = len(app.stream.messages)
        app.dispatch(blocked)
        delta = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
        check("command.blocked" in delta and "scope=run" in delta, f"{blocked} is blocked in Run scope")
        check(app.state.current_session == session_before, f"{blocked} does not create or switch sessions")

    status = strip_ansi(render_statusbar(app.state))
    for forbidden_hint in ("/test", "/submit", "/run --end", "/skip", "/approve"):
        check(forbidden_hint not in status, f"{forbidden_hint} hidden from Run statusbar")

    app.dispatch("/mode all")
    check("mode.arg.invalid" in all_text(app), "/mode rejects direct values")

    app.dispatch("/mode")
    check(app.state.pending_mode is not None, "/mode opens Mode picker")
    check(app._prompt_label() == "Mode", "Mode picker owns the prompt")
    mode_text = all_text(app).split("Mode ▸")[-1]
    check("Model capability" in mode_text and "basic" in mode_text and "advanced" in mode_text and "auto" in mode_text,
          "Mode picker shows model capability choices")
    app.dispatch("set plan=editable")
    check(app.state.plan_control == "none", "Mode picker does not apply plan before Enter")
    app.dispatch("set approval=all")
    app.dispatch("set capability=advanced")
    check(app.state.capability_tier == "auto", "Mode picker does not apply capability before Enter")
    app.dispatch("")
    check(app.state.pending_mode is None, "Mode picker closes after Enter")
    check(app.state.plan_control == "editable", "Mode picker applies plan_control")
    check(app.state.approval_behavior == "all", "Mode picker applies approval behavior")
    check(app.state.capability_tier == "advanced", "Mode picker applies capability tier")
    check(app.state.run_mode_source == "explicit /mode", "Mode picker records mode source")
    check("mode_source    explicit /mode" in all_text(app), "Mode update output shows mode source")
    # doc 14 I1：plan/approval/capability 从 Topbar 挪到底部 mode chip
    from devkit.ui.statusbar import render_mode_chip_line
    chip = strip_ansi(render_mode_chip_line(app.state))
    check("plan:editable" in chip and "approval:all" in chip and "capability:advanced" in chip,
          "mode chip 显示 plan/approval/capability")

    cap_app = fresh_run_app()
    cap_app.dispatch('/run --capability 普通 "inspect capability alias"')
    cap_text = all_text(cap_app)
    check("capability_tier" in cap_text and "basic" in cap_text,
          "/run --capability accepts 普通 alias as basic")
    check("mode_source" in cap_text and "explicit /run flags" in cap_text,
          "/run --capability records explicit run flag mode source")
    check("trigger" in cap_text and "no_plan_prompt" in cap_text,
          "/run default trigger is no_plan_prompt")

    session_to_keep = app.state.current_session
    app.dispatch("/exit")
    # doc 14 G6：退出用交互区小面板（pending_exit），不再是 pending_delete 文本
    check(app.pending_exit is not None, "/exit opens session delete confirmation")
    check((app.pending_exit or {}).get("kind") == "session", "/exit 弹会话退出面板")
    app.dispatch("n")   # 文本回退：n=保留会话
    exit_text = all_text(app).split("run.exited")[-1]
    check(app.state.run_state == "idle" and app.state.current_scope == "project", "/exit leaves Run scope")
    check("run.exited" in all_text(app), "/exit emits run.exited")
    check(session_to_keep in app.state.sessions, "/exit keeps session by default")
    check("snapshot   snap_005" in exit_text, "/exit reports snapshot")
    check("workspace.snapshot_id snap_005" in exit_text, "/exit reports structured snapshot id")
    check("artifacts  3" in exit_text, "/exit reports artifact count")

    app.dispatch("/session list")
    session_text = all_text(app)
    check("Session List" in session_text and session_to_keep in session_text,
          "project scope /session list shows kept session")
    app.dispatch(f"/session delete {session_to_keep}")
    check(app.state.pending_delete is not None, "/session delete opens confirmation")
    check("session.delete.confirm" in all_text(app), "/session delete asks for confirmation")
    app.dispatch("y")
    check(session_to_keep not in app.state.sessions, "/session delete y removes session")
    check("session.deleted" in all_text(app), "/session delete emits deletion result")

    delete_app = fresh_run_app()
    delete_app.dispatch("/run")
    session_to_delete = delete_app.state.current_session
    delete_app.dispatch("/exit")
    delete_app.dispatch("y")
    delete_text = all_text(delete_app)
    check(session_to_delete not in delete_app.state.sessions, "/exit with y deletes session")
    check("session_deleted true" in delete_text, "/exit records deleted session")
    check("trace      .trismind/runs/latest/trace.jsonl" in exit_text, "/exit reports trace")
    for field in ("audit.actor developer", "audit.action run.exit", "audit.result exited_to_project"):
        check(field in exit_text, f"/exit reports {field}")
    check("next       project scope" in exit_text, "/exit reports project next scope")

    check_approval_panel()
    check_choice_panel()
    check_confirm_wait_block()
    check_plan_panel()
    check_waterfall_artifacts()
    check_multiturn_mode_inheritance()
    check_run_normal_mode()

    if _fails:
        print("\nFAILURES:")
        for f in _fails:
            print(" -", f)
        raise SystemExit(1)
    print("\nAll run scope checks passed.")


if __name__ == "__main__":
    main()
