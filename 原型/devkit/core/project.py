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
    "knowledge", "prompts", "test", "workflows", "metadata.yaml",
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
    return slugify(Path(root).name) or "trismind-project"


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
            "description": f"{name} is a TrisMind project.",
            "version": "0.1.0",
        },
        "runtime": {
            "default_ability": ability_id,
            "default_model": "normal",
        },
        "variables": {},
    }
    policy = {
        "permissions": {
            "tools": {"local": "ask", "mcp": "ask"},
            "network": {"enabled": False},
            "filesystem": {"project_write": "ask", "workspace": "allow"},
        }
    }
    ability = {
        "id": ability_id,
        "name": "General",
        "description": "Default Ability. It contains a minimal respond Node.",
        "entry": node_id,
        "nodes": [
            {"id": node_id, "name": "Respond", "description": "Answer the user's request."}
        ],
    }
    node = {
        "id": node_id,
        "name": "Respond",
        "description": "Answer the user's request using the project prompt.",
        "prompt": "prompt.md",
        "skills": [],
        "tools": [],
        "knowledge": [],
    }
    return {
        "trismind/config.yaml": dump_yaml(config),
        "trismind/policy.yaml": dump_yaml(policy),
        "abilities/general/ability.yaml": dump_yaml(ability),
        "abilities/general/ability.md": (
            "# General\n\n"
            "The Manager Agent selects this Ability, then the entry Node "
            "`respond` produces the answer.\n"
        ),
        "abilities/general/nodes/respond/node.yaml": dump_yaml(node),
        "abilities/general/nodes/respond/prompt.md": (
            "# Respond\n\n"
            "You are a helpful TrisMind agent. Answer the user's request clearly "
            "and concisely. Ask for clarification when required information is missing.\n"
        ),
        "abilities/general/nodes/respond/description.md": (
            "# Respond\n\nProduces the final answer for a request.\n"
        ),
        "prompts/system.md": (
            "# Manager Agent\n\n"
            "You coordinate the available Abilities. Select the most suitable "
            "Ability for the user's request and let its Nodes execute.\n"
        ),
        "test/basic.test.yaml": dump_yaml({
            "id": "basic",
            "name": "Basic smoke test",
            "input": "hello",
            "expect_contains": "hello",
        }),
        "skills/.gitkeep": "",
        "tools/local/.gitkeep": "",
        "tools/mcp/.gitkeep": "",
        "knowledge/.gitkeep": "",
        "workspace/.gitkeep": "",
    }


def demo_project_files(name: str = "Travel Guide") -> dict[str, str]:
    """The runnable travel-planning demo required by chapter 4.2."""
    files = minimal_project_files(slugify(name) or "travel-guide-agent")
    ability_id = "guide_planning"
    ability = {
        "id": ability_id,
        "name": "Travel Guide Planning",
        "description": "Collect the trip brief and generate a day-by-day itinerary.",
        "entry": "collect_info",
        "nodes": [
            {"id": "collect_info", "name": "Collect information",
             "description": "Ask for destination, dates, budget and preferences."},
            {"id": "generate_itinerary", "name": "Generate itinerary",
             "description": "Produce a day-by-day itinerary with sources and budget."},
        ],
    }
    collect = {
        "id": "collect_info",
        "name": "Collect information",
        "description": "Ask the user for the information required to plan the trip.",
        "prompt": "prompt.md",
        "requirements": "requirements.md",
        "skills": [],
        "tools": ["weather_query"],
        "knowledge": ["travel_guides"],
    }
    generate = {
        "id": "generate_itinerary",
        "name": "Generate itinerary",
        "description": "Generate a day-by-day itinerary that satisfies the DoD.",
        "prompt": "prompt.md",
        "dod": "dod.md",
        "skills": ["plan_itinerary"],
        "tools": ["weather_query"],
        "knowledge": ["travel_guides"],
    }
    knowledge_entry = {
        "travel_guides": {
            "path": "knowledge/travel_guides",
            "formats": ["markdown", "yaml"],
        }
    }
    demo = dict(files)
    demo.update({
        "trismind/config.yaml": dump_yaml({
            "metadata": {
                "name": "travel-guide-agent",
                "description": "A travel planning agent demo.",
                "version": "0.1.0",
            },
            "runtime": {"default_ability": ability_id, "default_model": "normal"},
            "variables": {"default_currency": "CNY"},
        }),
        f"abilities/{ability_id}/ability.yaml": dump_yaml(ability),
        f"abilities/{ability_id}/ability.md": (
            "# Travel Guide Planning\n\n"
            "1. `collect_info` gathers destination, dates, budget and preferences.\n"
            "2. `generate_itinerary` produces a day-by-day plan and checks the DoD.\n"
        ),
        f"abilities/{ability_id}/nodes/collect_info/node.yaml": dump_yaml(collect),
        f"abilities/{ability_id}/nodes/collect_info/prompt.md": (
            "# Collect information\n\n"
            "Ask concise questions for: destination, travel dates, party size, "
            "budget and interests. Do not invent missing facts.\n"
        ),
        f"abilities/{ability_id}/nodes/collect_info/description.md": (
            "# Collect information\n\nCollects the trip brief.\n"
        ),
        f"abilities/{ability_id}/nodes/collect_info/requirements.md": (
            "# Required information\n\n- destination\n- travel dates\n- party size\n- budget\n"
        ),
        f"abilities/{ability_id}/nodes/generate_itinerary/node.yaml": dump_yaml(generate),
        f"abilities/{ability_id}/nodes/generate_itinerary/prompt.md": (
            "# Generate itinerary\n\n"
            "Produce a day-by-day itinerary. Use the travel guides and the weather "
            "tool. Every factual claim must name its source.\n"
        ),
        f"abilities/{ability_id}/nodes/generate_itinerary/description.md": (
            "# Generate itinerary\n\nBuilds the final itinerary.\n"
        ),
        f"abilities/{ability_id}/nodes/generate_itinerary/dod.md": (
            "# Definition of done\n\n"
            "- Every day has morning/afternoon/evening activities.\n"
            "- Budget total is within the stated budget.\n"
            "- At least one source is cited for each destination fact.\n"
        ),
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
        "skills/plan_itinerary/scripts/.gitkeep": "",
        "skills/plan_itinerary/templates/itinerary.md": (
            "# {{destination}} itinerary\n\n"
            "## Day {{day}}\n\n- Morning:\n- Afternoon:\n- Evening:\n"
        ),
        "skills/plan_itinerary/references/.gitkeep": "",
        "skills/plan_itinerary/assets/.gitkeep": "",
        "tools/local/weather_query/tool.py": (
            '"""Prototype weather tool."""\n\n'
            "from typing import Any\n\n\n"
            "def weather_query(city: str, date: str) -> dict[str, Any]:\n"
            '    """Return a deterministic prototype forecast."""\n'
            "    return {\n"
            '        "city": city,\n'
            '        "date": date,\n'
            '        "summary": "Sunny",\n'
            '        "temperature_c": 22,\n'
            '        "source": "prototype",\n'
            "    }\n"
        ),
        "tools/local/weather_query/README.md": (
            "# weather_query\n\n"
            "Prototype-only weather lookup. Returns deterministic sample data.\n"
        ),
        "prompts/system.md": (
            "# Manager Agent\n\n"
            "You manage the travel planning Ability. Pick the workflow that fits "
            "the request and never fabricate destination facts.\n"
        ),
        "knowledge/travel_guides/kyoto.md": (
            "# Kyoto\n\n"
            "- Fushimi Inari is best visited early morning.\n"
            "- Arashiyama is reachable by the JR Sagano line.\n"
        ),
        "knowledge/travel_guides/tokyo.md": (
            "# Tokyo\n\n"
            "- Shinjuku Gyoen is closed on Mondays.\n"
            "- The Yamanote line loops through major districts.\n"
        ),
        "knowledge/retrieval.yaml": dump_yaml(knowledge_entry),
        "test/basic_travel_guide.test.yaml": dump_yaml({
            "id": "basic_travel_guide",
            "name": "Itinerary contains a day plan",
            "input": "Plan a two day trip to Kyoto",
            "expect_contains": "Day",
        }),
        "workspace/.gitkeep": "",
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

def _write_tree_atomic(root: Path, files: dict[str, str]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    tx = FileTransaction(root)
    for rel, content in files.items():
        tx.write_text(root / rel, content)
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
    _write_tree_atomic(root, minimal_project_files(name or project_name(root)))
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
    _write_tree_atomic(root, demo_project_files())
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
