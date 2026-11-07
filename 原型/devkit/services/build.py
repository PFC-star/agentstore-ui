"""Build service: validate -> manifest -> package, with last-good semantics."""

from __future__ import annotations

import hashlib
import json
import re
import os
import shutil
import tempfile
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from ..core.layout import ProjectLayout
from ..core.result import CommandError, ErrorCode
from ..core.txn import FileTransaction, atomic_write
from ..core.validation import validate_project
from ..core.yamlio import dump_yaml, load_yaml

EXCLUDED_DIRS = {".git", ".trismind", "__pycache__", ".venv", "venv", "dist", "workspace", "node_modules"}
EXCLUDED_NAMES = {".DS_Store"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}


@dataclass
class BuildArtifacts:
    project: str
    slug: str
    version: str
    manifest: dict[str, Any]
    counts: dict[str, int]
    manifest_text: str
    package_bytes: bytes
    final_manifest: Path
    final_package: Path
    root: Path
    staging_dir: Optional[Path] = None


def _collect(project_root: Path) -> list[Path]:
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(project_root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in EXCLUDED_DIRS and not d.startswith(".")
            and not os.path.islink(os.path.join(dirpath, d))
        )
        for filename in sorted(filenames):
            if filename in EXCLUDED_NAMES or filename.startswith("."):
                continue
            path = Path(dirpath) / filename
            if path.suffix in EXCLUDED_SUFFIXES or path.is_symlink():
                continue
            files.append(path)
    return files


def _resource_counts(layout: ProjectLayout) -> dict[str, int]:
    abilities = layout.ability_ids()
    nodes = sum(len(layout.node_ids(a)) for a in abilities)
    return {
        "abilities": len(abilities),
        "nodes": nodes,
        "skills": len(layout.skill_names()),
        "tools": len(layout.tool_names()),
        "mcp": len(layout.mcp_names()),
        "knowledge": len(layout.knowledge_names()),
        "prompts": 1 if layout.prompt_path.is_file() else 0,
        "tests": len(layout.test_case_ids()),
    }


def prepare_build(layout: ProjectLayout) -> BuildArtifacts:
    report = validate_project(layout)
    if not report.ok:
        raise CommandError(
            ErrorCode.VALIDATION_FAILED,
            "validation failed; build aborted",
            details=[issue.as_line() for issue in report.issues],
        )
    config = load_yaml(layout.config_path, default={}) or {}
    metadata = config.get("metadata") if isinstance(config, dict) else {}
    name = str((metadata or {}).get("name") or layout.root.name)
    safe_name = re.sub(r"[^\w.-]+", "-", name, flags=re.UNICODE).strip(".-") or "project"
    version = str((metadata or {}).get("version") or "0.1.0")
    description = str((metadata or {}).get("description") or "")
    counts = _resource_counts(layout)

    file_entries = []
    payloads: dict[str, bytes] = {}
    for path in _collect(layout.root):
        data = path.read_bytes()
        relative = str(path.relative_to(layout.root))
        payloads[relative] = data
        file_entries.append({
            "path": relative,
            "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        })
    manifest = {
        "project": {
            "name": name,
            "version": version,
            "description": description,
        },
        "resources": counts,
        "files": file_entries,
        "build_time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "format": 1,
    }
    manifest_text = dump_yaml(manifest)

    staging = Path(tempfile.mkdtemp(prefix=".build-", dir=str(layout.builds_dir)
                                     if layout.builds_dir.exists() else str(layout.root)))
    try:
        package_path = staging / f"{safe_name}-{version}.zip"
        with zipfile.ZipFile(package_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.yaml", manifest_text)
            for relative, data in sorted(payloads.items()):
                archive.writestr(relative, data)
        package_bytes = package_path.read_bytes()
        manifest_bytes = manifest_text.encode("utf-8")
        final_manifest = layout.builds_dir / "manifest.yaml"
        final_package = layout.builds_dir / f"{safe_name}-{version}.zip"
        # Verify the package can be read back before touching the last good build.
        verify = staging / "verify"
        verify.mkdir()
        with zipfile.ZipFile(package_path) as archive:
            archive.extractall(verify)
        if (verify / "manifest.yaml").read_text(encoding="utf-8") != manifest_text:
            raise CommandError(ErrorCode.IO_ERROR, "generated package failed verification")
        return BuildArtifacts(
            project=name,
            slug=safe_name,
            version=version,
            manifest=manifest,
            counts=counts,
            manifest_text=manifest_text,
            package_bytes=package_bytes,
            final_manifest=final_manifest,
            final_package=final_package,
            root=layout.root,
            staging_dir=staging,
        )
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def promote_build(artifacts: BuildArtifacts) -> dict[str, Any]:
    """Replace the same-version artifacts only after a full successful build."""
    final_dir = artifacts.final_manifest.parent
    final_dir.mkdir(parents=True, exist_ok=True)
    tx = FileTransaction(artifacts.root)
    # Write the package first and the manifest last: a crash between the two
    # leaves the previous manifest rather than a manifest pointing at a
    # half-replaced package.
    tx.write_bytes(artifacts.final_package, artifacts.package_bytes)
    tx.write_text(artifacts.final_manifest, artifacts.manifest_text)
    tx.commit()
    if artifacts.staging_dir is not None:
        shutil.rmtree(artifacts.staging_dir, ignore_errors=True)
    return {
        "manifest": str(artifacts.final_manifest),
        "package": str(artifacts.final_package),
        "package_size": len(artifacts.package_bytes),
        "version": artifacts.version,
    }


def build(layout: ProjectLayout) -> dict[str, Any]:
    artifacts = prepare_build(layout)
    try:
        result = promote_build(artifacts)
    finally:
        if artifacts.staging_dir is not None:
            shutil.rmtree(artifacts.staging_dir, ignore_errors=True)
    result.update({
        "validation": "successful",
        "counts": artifacts.counts,
        "status": "successful",
        "project": artifacts.project,
    })
    return result


def preflight(layout: ProjectLayout, package_bytes: bytes, version: str) -> list[str]:
    """Return blocking preflight problems for a submission."""
    blockers: list[str] = []
    config = load_yaml(layout.config_path, default={}) or {}
    metadata = config.get("metadata") if isinstance(config, dict) else {}
    current = str((metadata or {}).get("version") or "0.1.0")
    try:
        from .submit import version_tuple

        if version_tuple(version) <= version_tuple(current):
            blockers.append(f"version {version} is not greater than current version {current}")
    except Exception:
        blockers.append(f"invalid version format: {version}")
    if not str((metadata or {}).get("name") or "").strip():
        blockers.append("metadata.name is required")
    if not str((metadata or {}).get("description") or "").strip():
        blockers.append("metadata.description is required for a store listing")
    policy = load_yaml(layout.policy_path, default={}) or {}
    permissions = policy.get("permissions") if isinstance(policy, dict) else None
    if not isinstance(permissions, dict) or not permissions:
        blockers.append("policy.permissions is empty")
    # Secret scan: tokens must not be embedded in packaged source.
    secret_markers = (b"BEGIN PRIVATE KEY", b"sk-live-", b"AKIA")
    if any(marker in package_bytes for marker in secret_markers):
        blockers.append("package appears to contain a secret or credential file")
    if b"/Users/" in package_bytes or b"/home/" in package_bytes:
        blockers.append("package contains an absolute external-project path")
    return blockers
