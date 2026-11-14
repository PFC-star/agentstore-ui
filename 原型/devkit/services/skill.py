"""Skill resource service.

Skills are project-level, reusable procedures stored at
``skills/<name>/SKILL.md`` with four optional resource directories.  This
module implements the read-only listing, atomic creation, validation and
reference-repairing deletion described by the resource command spec.

Every mutation is staged in a temporary directory and applied with a single
:class:`~devkit.core.txn.FileTransaction`, so a failure leaves the project
exactly as it was.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any

import yaml

from ..core.layout import ProjectLayout
from ..core.paths import display_path
from ..core.result import CommandError, ErrorCode
from ..core.txn import FileTransaction
from ..core.validation import ValidationReport, validate_skill
from ..core.yamlio import dump_yaml
from .base import ProjectService, ensure_absent, require_skill_name

RESOURCE_DIRS = ("scripts", "templates", "references", "assets")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Return ``(frontmatter_mapping, body)`` from a SKILL.md document.

    Malformed or missing frontmatter yields an empty mapping; listing never
    fails because of a bad file (validation is the command that reports it).
    """
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for index in range(1, len(lines)):
        if lines[index].strip() in ("---", "..."):
            raw = "\n".join(lines[1:index])
            body = "\n".join(lines[index + 1:])
            try:
                meta = yaml.safe_load(raw)
            except yaml.YAMLError:
                return {}, body
            return (meta if isinstance(meta, dict) else {}), body
    return {}, text


def _count_resource_files(directory: Path) -> int:
    """Count real files below a resource directory (hidden files excluded)."""
    if not directory.is_dir():
        return 0
    count = 0
    for path in directory.rglob("*"):
        if not path.is_file() or path.name == ".gitkeep":
            continue
        if any(part.startswith(".") for part in path.relative_to(directory).parts):
            continue
        count += 1
    return count


def _skill_record(layout: ProjectLayout, name: str) -> dict[str, Any]:
    directory = layout.skill_dir(name)
    meta: dict[str, Any] = {}
    try:
        text = layout.skill_md(name).read_text(encoding="utf-8")
        meta, _ = _split_frontmatter(text)
    except (OSError, UnicodeDecodeError):
        meta = {}
    return {
        "name": name,
        "description": str(meta.get("description") or ""),
        "path": display_path(directory, layout.root),
        "counts": {key: _count_resource_files(directory / key) for key in RESOURCE_DIRS},
        "used_by": ProjectService(layout.root).refs_to("skills", name),
    }


def _skill_markdown(name: str, description: str) -> str:
    pretty = name.replace("_", " ").replace("-", " ").title()
    frontmatter = dump_yaml({"name": name, "description": description})
    return (
        f"---\n{frontmatter}---\n\n"
        f"# {pretty}\n\n"
        f"{description}\n\n"
        "## Instructions\n\n"
        "Describe the reusable process this Skill provides, step by step.\n"
    )


def _stage_files(root: Path, files: dict[str, str], *, prefix: str) -> Path:
    """Write ``files`` into a fresh temporary directory below ``root``."""
    staging = Path(tempfile.mkdtemp(prefix=prefix, dir=str(root)))
    try:
        for relative, content in files.items():
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return staging


def _item_ref(item: Any) -> str | None:
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        value = item.get("ref") or item.get("id") or item.get("name")
        return str(value) if value else None
    return None


def _remove_refs(tx: FileTransaction, layout: ProjectLayout, name: str) -> list[str]:
    """Queue removal of ``skills: [name]`` from every Node; return touched files."""
    touched: list[str] = []
    for ability in layout.abilities():
        for node in layout.nodes(ability.id):
            raw = node.data.get("skills") or []
            if not isinstance(raw, list):
                continue
            filtered = [item for item in raw if _item_ref(item) != name]
            if len(filtered) == len(raw):
                continue
            node.data["skills"] = filtered
            tx.write_text(node.path, dump_yaml(node.data))
            touched.append(display_path(node.path, layout.root))
    return sorted(touched)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def list_skills(layout: ProjectLayout) -> list[dict[str, Any]]:
    """List Skills sorted by name with counts and Node owners."""
    return [_skill_record(layout, name) for name in layout.skill_names()]


def create_skill(layout: ProjectLayout, name: str,
                 description: str = "") -> dict[str, Any]:
    """Create ``skills/<name>/`` atomically and return its list record.

    ``name`` must match ``[a-z0-9][a-z0-9_-]*``.  An existing Skill is never
    overwritten.  Empty ``scripts/``, ``templates/``, ``references/`` and
    ``assets/`` directories are created with ``.gitkeep`` placeholders.
    """
    require_skill_name(name)
    directory = layout.skill_dir(name)
    ensure_absent(directory, message=f"Skill already exists: {name}")

    pretty = name.replace("_", " ").replace("-", " ").title()
    desc = description.strip() or f"{pretty} skill."
    files: dict[str, str] = {"SKILL.md": _skill_markdown(name, desc)}
    for resource in RESOURCE_DIRS:
        files[f"{resource}/.gitkeep"] = ""

    staging = _stage_files(layout.root, files, prefix=".devkit-skill-stage-")
    try:
        tx = FileTransaction(layout.root)
        tx.copy_tree(staging, directory)
        tx.commit()
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return _skill_record(layout, name)


def validate_skills(layout: ProjectLayout, name: str = "") -> ValidationReport:
    """Validate one Skill by name, or every Skill when ``name`` is empty."""
    if name:
        report = ValidationReport(f"skill.{name}")
        if name not in layout.skill_names():
            report.add("unresolved_reference", layout.skills_dir / name,
                       f"skill does not exist: {name}", resource=name)
            return report
        return validate_skill(layout, name)
    report = ValidationReport("skill")
    for skill_name in layout.skill_names():
        report.extend(validate_skill(layout, skill_name))
    return report


def delete_skill(layout: ProjectLayout, name: str) -> dict[str, Any]:
    """Delete a Skill and every Node reference in one transaction.

    Returns ``{"name", "owners", "touched_files"}``.  Nothing is written if
    any reference update or the directory removal fails.
    """
    if name not in layout.skill_names():
        raise CommandError(ErrorCode.NOT_FOUND, f"Skill not found: {name}")

    owners = ProjectService(layout.root).refs_to("skills", name)
    tx = FileTransaction(layout.root)
    touched = _remove_refs(tx, layout, name)
    tx.delete(layout.skill_dir(name), tree=True)
    tx.commit()
    return {"name": name, "owners": owners, "touched_files": touched}


def rename_skill(layout: ProjectLayout, name: str, new_name: str) -> dict[str, Any]:
    from .base import rename_project_resource
    return rename_project_resource(layout, "skill", name, new_name)
