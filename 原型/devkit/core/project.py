"""Project detection, canonical templates and demo generation.

The shell entry point uses these functions before the TUI starts.  They are
also reused by the ``init``-less startup path and by tests.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .result import CommandError, ErrorCode
from .text import slugify
from .txn import FileTransaction
from .yamlio import dump_yaml

MARKER_REL = Path("trismind") / "config.yaml"
# Entries that mean "this looks like a TrisMind project" even when the marker
# is missing.  Initialization must never run on top of these.
PROJECT_HINTS = (
    "trismind", ".trismind", "abilities", "nodes", "skills", "tools",
    "knowledge", "instructions", "test", "workflows", "metadata.yaml",
)


@dataclass
class ProjectDetection:
    kind: str                 # existing | empty | nonempty | missing
    root: Path
    has_marker: bool
    entry_count: int


def detect_project(root: Path) -> ProjectDetection:
    root = Path(root).expanduser().resolve()
    if not root.exists():
        return ProjectDetection("missing", root, False, 0)
    if not root.is_dir():
        return ProjectDetection("nonempty", root, False, 1)
    has_marker = (root / MARKER_REL).is_file()
    entries = list(os.scandir(root))
    if has_marker:
        return ProjectDetection("existing", root, True, len(entries))
    if not entries:
        return ProjectDetection("empty", root, False, 0)
    names = {entry.name for entry in entries}
    if any(hint in names for hint in PROJECT_HINTS):
        return ProjectDetection("project_like", root, False, len(entries))
    return ProjectDetection("nonempty", root, False, len(entries))


def project_name(root: Path, config: Optional[dict] = None) -> str:
    if config:
        metadata = config.get("metadata") if isinstance(config, dict) else None
        if isinstance(metadata, dict) and metadata.get("name"):
            return str(metadata["name"])
        if config.get("name"):
            return str(config["name"])
    return (slugify(Path(root).name).replace("-", "_") or "trismind_project")


# ---------------------------------------------------------------------------
# Canonical templates
# ---------------------------------------------------------------------------

def minimal_project_files(name: str) -> dict[str, str]:
    """Exactly the runnable minimal tree from docs/cli/4-2-shell-commands.md."""
    ability_id = "general"
    node_id = "respond"
    config = {
        "metadata": {
            "name": name,
            "display_name": name.replace("_", " ").title(),
            "description": f"{name} is a TrisMind project.",
        },
        "model_tiers": {
            "fast": {
                "provider": "anthropic",
                "model": "claude-haiku-4-5",
                "max_output_tokens": 4000,
            },
            "normal": {
                "provider": "anthropic",
                "model": "claude-sonnet-4-6",
                "max_output_tokens": 8000,
            },
            "advanced": {
                "provider": "anthropic",
                "model": "claude-opus-4-8",
                "max_output_tokens": 16000,
            },
        },
        "main_agent": {
            "model": {
                "provider": "anthropic",
                "model": "claude-opus-4-8",
            },
        },
        "run": {
            "default_ability": ability_id,
            "default_plan_control": "none",
            "default_workspace_mode": "versioned",
            "default_capability_tier": "normal",
            "limits": {
                "max_duration": "30m",
                "max_tool_calls": 50,
            },
        },
    }
    policy = {
        "default": "user_confirm",
        "capabilities": {
            "agent.plan": "allow",
            "user.ask": "allow",
            "knowledge.read": "allow",
            "workspace.read": "allow",
            "workspace.write": "user_confirm",
            "workspace.delete": "deny",
            "web.read": "user_confirm",
            "ticket.create": "user_confirm",
            "sandbox.execute": "deny",
            "external.delete": "deny",
        },
        "network": {
            "default": "deny",
            "allow_hosts": [],
            "deny_hosts": ["169.254.169.254", "localhost", "127.0.0.1"],
        },
    }
    ability = {
        "name": ability_id,
        "description": "Default Ability. It contains a minimal respond Node.",
        "entry": node_id,
        "nodes": [
            {"name": node_id, "description": "Answer the user's request."}
        ],
        "instructions": "Call respond to answer the user's request clearly and concisely.",
    }
    node = {
        "name": node_id,
        "description": "Answer the user's request using the project instructions.",
        "instructions": "Answer the user's request clearly and concisely. Ask for clarification when required information is missing.",
        "requirements": "",
        "dod": "Return a clear answer that addresses the user's request.",
        "skills": [],
        "tools": [],
        "knowledge": [],
    }
    return {
        "trismind/config.yaml": dump_yaml(config),
        "trismind/policy.yaml": dump_yaml(policy),
        "abilities/general/ability.yaml": dump_yaml(ability),
        "abilities/general/nodes/respond/node.yaml": dump_yaml(node),
        "instructions/system.md": (
            "# Manager Agent\n\n"
            "Understand the user's goal, select the most suitable Ability, and prepare the final response.\n"
        ),
        "test/basic.test.yaml": dump_yaml({
            "id": "basic",
            "name": "Basic smoke test",
            "input": "hello",
            "expect_contains": "hello",
        }),
    }


def demo_project_files(name: str = "Travel Guide") -> dict[str, str]:
    """The runnable travel-planning demo required by chapter 4.2."""
    files = minimal_project_files(slugify(name) or "travel-guide-agent")
    ability_id = "guide_planning"
    ability = {
        "name": ability_id,
        "description": "Collect the trip brief and generate a day-by-day itinerary.",
        "entry": "collect_info",
        "nodes": [
            {"name": "collect_info",
             "description": "Ask for destination, dates, budget and preferences."},
            {"name": "generate_itinerary",
             "description": "Produce a day-by-day itinerary with sources and budget."},
        ],
        "instructions": "Call collect_info first, then generate_itinerary after requirements are complete.",
    }
    collect = {
        "name": "collect_info",
        "description": "Ask the user for the information required to plan the trip.",
        "instructions": "Ask concise questions for destination, travel dates, party size, budget and interests. Do not invent missing facts.",
        "requirements": "Destination, travel dates, party size and budget are required.",
        "dod": "All required trip information is present or explicitly marked missing.",
        "skills": [],
        "tools": ["weather_query"],
        "knowledge": ["travel_guides"],
    }
    generate = {
        "name": "generate_itinerary",
        "description": "Generate a day-by-day itinerary that satisfies the DoD.",
        "instructions": "Produce a day-by-day itinerary using the travel guides and weather tool. Cite every factual claim.",
        "requirements": "A complete trip brief is required.",
        "dod": "Every day has activities, the total is within budget and destination facts cite sources.",
        "skills": ["plan_itinerary"],
        "tools": ["weather_query"],
        "knowledge": ["travel_guides"],
    }
    knowledge_config = {
        "name": "travel_guides",
        "sources": [
            {
                "path": "source/guides",
                "type": "directory",
                "format": "markdown",
            },
        ],
        "retrieval": {
            "top_k": 10,
            "score_threshold": 0.75,
            "retrieval_mode": "hybrid",
            "max_chunks": 5,
        },
    }
    demo = dict(files)
    demo.update({
        "trismind/config.yaml": dump_yaml({
            "metadata": {
                "name": "travel_guide_agent",
                "display_name": "Travel Guide Agent",
                "description": "A travel planning agent demo.",
            },
            "model_tiers": {
                "fast": {
                    "provider": "anthropic",
                    "model": "claude-haiku-4-5",
                    "max_output_tokens": 4000,
                },
                "normal": {
                    "provider": "anthropic",
                    "model": "claude-sonnet-4-6",
                    "max_output_tokens": 8000,
                },
                "advanced": {
                    "provider": "anthropic",
                    "model": "claude-opus-4-8",
                    "max_output_tokens": 16000,
                },
            },
            "main_agent": {
                "model": {
                    "provider": "anthropic",
                    "model": "claude-opus-4-8",
                },
            },
            "run": {
                "default_ability": ability_id,
                "default_plan_control": "none",
                "default_workspace_mode": "versioned",
                "default_capability_tier": "advanced",
                "limits": {"max_duration": "30m", "max_tool_calls": 50},
            },
        }),
        f"abilities/{ability_id}/ability.yaml": dump_yaml(ability),
        f"abilities/{ability_id}/nodes/collect_info/node.yaml": dump_yaml(collect),
        f"abilities/{ability_id}/nodes/generate_itinerary/node.yaml": dump_yaml(generate),
        "skills/plan_itinerary/SKILL.md": (
            "---\n"
            "name: plan_itinerary\n"
            "description: Turn a trip brief into a balanced day-by-day itinerary.\n"
            "---\n\n"
            "# Plan itinerary\n\n"
            "1. Group attractions by area to minimise travel.\n"
            "2. Leave buffer time between activities.\n"
            "3. Keep a daily budget note.\n"
        ),
        "skills/plan_itinerary/templates/itinerary.md": (
            "# {{destination}} itinerary\n\n"
            "## Day {{day}}\n\n- Morning:\n- Afternoon:\n- Evening:\n"
        ),
        "tools/local/weather_query/tool.py": (
            "from typing import Any\n\nfrom devkit.decorators import tool\n\n\n"
            "@tool(\n"
            '    name="weather_query",\n'
            '    description="Query a destination forecast.",\n'
            '    input_schema={"type": "object", "properties": {"query": {"type": "string", "description": "Destination and date."}}, "required": ["query"]},\n'
            '    output_schema={"type": "object", "properties": {"ok": {"type": "boolean", "description": "Whether the query succeeded."}}, "required": ["ok"]},\n'
            '    capabilities=["web.read"],\n    timeout="30s",\n    max_retries=0,\n)\n'
            "def run(query: str) -> dict[str, Any]:\n"
            '    return {"ok": True}\n'
        ),
        "instructions/system.md": (
            "# Manager Agent\n\n"
            "You manage the travel planning Ability. Pick the workflow that fits "
            "the request and never fabricate destination facts.\n"
        ),
        "source/guides/kyoto.md": (
            "# Kyoto\n\n"
            "- Fushimi Inari is best visited early morning.\n"
            "- Arashiyama is reachable by the JR Sagano line.\n"
        ),
        "source/guides/tokyo.md": (
            "# Tokyo\n\n"
            "- Shinjuku Gyoen is closed on Mondays.\n"
            "- The Yamanote line loops through major districts.\n"
        ),
        "knowledge/travel_guides/retrieval.yaml": dump_yaml(knowledge_config),
        "test/basic_travel_guide.test.yaml": dump_yaml({
            "id": "basic_travel_guide",
            "name": "Itinerary contains a day plan",
            "input": "Plan a two day trip to Kyoto",
            "expect_contains": "Day",
        }),
    })
    # Remove the generic minimal Ability files; the demo has its own.
    for key in list(demo):
        if key.startswith("abilities/general"):
            demo.pop(key, None)
    demo["test/basic.test.yaml"] = dump_yaml({
        "id": "basic",
        "name": "Basic travel smoke test",
        "input": "Plan a trip to Kyoto",
        "expect_contains": "trip",
    })
    return demo


# ---------------------------------------------------------------------------
# Atomic creation
# ---------------------------------------------------------------------------

def _write_tree_atomic(root: Path, files: dict[str, str], directories: tuple[str, ...] = ()) -> None:
    root.mkdir(parents=True, exist_ok=True)
    tx = FileTransaction(root)
    for rel, content in files.items():
        tx.write_text(root / rel, content)
    for rel in directories:
        tx.mkdir(root / rel)
    tx.commit()


def create_minimal_project(root: Path, *, name: Optional[str] = None) -> Path:
    root = Path(root).expanduser().resolve()
    detection = detect_project(root)
    if detection.kind == "existing":
        raise CommandError(ErrorCode.ALREADY_EXISTS, f"a TrisMind project already exists at {root}")
    if detection.kind == "project_like":
        raise CommandError(
            ErrorCode.PRECONDITION,
            "this looks like a TrisMind project, but trismind/config.yaml is missing",
            details=[f"directory: {root}"],
            remediation=[
                "restore trismind/config.yaml",
                "or move the project out of the way before initializing a new one",
            ],
        )
    if detection.kind == "nonempty":
        raise CommandError(
            ErrorCode.PRECONDITION,
            "the current directory is not empty and has no trismind/config.yaml",
            remediation=["use an empty directory", "or cd into an existing TrisMind project"],
        )
    if detection.kind == "missing":
        root.mkdir(parents=True, exist_ok=False)
    _write_tree_atomic(
        root,
        minimal_project_files(name or project_name(root)),
        ("skills", "tools/local", "tools/mcp", "knowledge", "workspace"),
    )
    return root


def create_demo_project(root: Path) -> Path:
    root = Path(root).expanduser().resolve()
    detection = detect_project(root)
    if detection.kind == "missing":
        root.mkdir(parents=True, exist_ok=False)
        detection = detect_project(root)
    if detection.kind != "empty":
        raise CommandError(
            ErrorCode.PRECONDITION,
            "trismind demo requires a completely empty current directory",
            details=[f"directory: {root}", f"entries: {detection.entry_count}"],
        )
    _write_tree_atomic(
        root,
        demo_project_files(),
        (
            "tools/mcp",
            "workspace",
            "skills/plan_itinerary/scripts",
            "skills/plan_itinerary/references",
            "skills/plan_itinerary/assets",
        ),
    )
    return root


def copy_project_tree(source: Path, target: Path) -> None:
    """Copy a demo tree with the same atomic guarantees."""
    if not source.is_dir():
        raise CommandError(ErrorCode.NOT_FOUND, f"demo source not found: {source}")
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".trismind-demo-", dir=str(target)))
    try:
        staged = staging / "tree"
        shutil.copytree(source, staged, dirs_exist_ok=False)
        tx = FileTransaction(target, staging_parent=target)
        for item in sorted(staged.iterdir()):
            relative = item.relative_to(staged)
            destination = target / relative
            if item.is_dir():
                tx.copy_tree(item, destination)
            else:
                tx.write_bytes(destination, item.read_bytes())
        tx.commit()
    finally:
        shutil.rmtree(staging, ignore_errors=True)
