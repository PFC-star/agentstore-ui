"""Submission service: version -> validate -> package -> preflight -> upload."""

from __future__ import annotations

import json
import os
import secrets
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from ..core.layout import ProjectLayout
from ..core.result import CommandError, ErrorCode
from ..core.txn import FileTransaction
from ..core.validation import validate_project
from ..core.yamlio import dump_yaml, load_yaml
from .build import BuildArtifacts, preflight, prepare_build


def version_tuple(value: str) -> tuple[int, int, int]:
    parts = value.strip().split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        raise CommandError(ErrorCode.INVALID_VALUE, f"invalid version: {value!r}",
                           remediation=["use x.y.z, for example 0.2.0"])
    return tuple(int(part) for part in parts)  # type: ignore[return-value]


def format_version(parts: tuple[int, int, int]) -> str:
    return ".".join(str(part) for part in parts)


def bump_version(current: str, level: str = "patch") -> str:
    major, minor, patch = version_tuple(current)
    if level == "major":
        return format_version((major + 1, 0, 0))
    if level == "minor":
        return format_version((major, minor + 1, 0))
    if level == "patch":
        return format_version((major, minor, patch + 1))
    raise CommandError(ErrorCode.INVALID_VALUE, f"invalid bump level: {level}")


@dataclass
class SubmissionRecord:
    id: str
    project: str
    version: str
    note: str
    status: str
    package: str
    review_url: str
    created: str


class StoreClient:
    """Prototype store client.

    The transport is simulated, but acceptance/rejection are distinct, failure
    can be injected, and no local state is committed before acceptance.
    """

    def __init__(self, base_url: str = "https://store.trismind.local"):
        self.base_url = base_url

    def submit(self, manifest: dict[str, Any], package: bytes,
               note: str) -> dict[str, Any]:
        mode = os.environ.get("TRISMIND_STORE_SIMULATE", "accept").lower()
        if mode in ("fail", "error"):
            raise CommandError(
                ErrorCode.REMOTE_ERROR,
                "store upload failed (simulated)",
                remediation=["retry `submit`"],
            )
        if mode == "timeout":
            raise CommandError(
                ErrorCode.REMOTE_ERROR,
                "store request timed out (simulated)",
                remediation=["check the network and retry `submit`"],
            )
        if mode in ("reject", "denied"):
            raise CommandError(
                ErrorCode.REMOTE_ERROR,
                "store rejected the submission (simulated)",
                remediation=["review the preflight report and retry"],
            )
        submission_id = f"sub_{secrets.token_hex(4)}"
        project = manifest.get("project", {}).get("name", "project")
        return {
            "id": submission_id,
            "status": "pending_review",
            "review_url": f"{self.base_url}/projects/{project}/submissions/{submission_id}",
            "accepted": True,
            "prototype": True,
        }


def submit(layout: ProjectLayout, *, bump: str = "patch", version: str = "",
           note: str = "", logged_in: bool = False, online: bool = True,
           store: Optional[StoreClient] = None) -> dict[str, Any]:
    if not logged_in:
        raise CommandError(ErrorCode.AUTH_REQUIRED, "submit requires login",
                           remediation=["run `login`"])
    if not online:
        raise CommandError(ErrorCode.OFFLINE, "submit requires network access",
                           remediation=["check your connection and retry"])
    if version and bump:
        raise CommandError(ErrorCode.INVALID_INPUT,
                           "--bump and --version are mutually exclusive")

    config = load_yaml(layout.config_path, default={}) or {}
    if not isinstance(config, dict):
        config = {}
    metadata = config.get("metadata") if isinstance(config.get("metadata"), dict) else {}
    current = str(metadata.get("version") or "0.1.0")
    new_version = version or bump_version(current, bump or "patch")
    version_tuple(new_version)
    note = note or "Update"

    report = validate_project(layout)
    if not report.ok:
        raise CommandError(
            ErrorCode.VALIDATION_FAILED,
            "validation failed; submission aborted",
            details=[issue.as_line() for issue in report.issues],
        )

    artifacts = prepare_build(layout)
    try:
        blockers = preflight(layout, artifacts.package_bytes, new_version)
        if blockers:
            raise CommandError(
                ErrorCode.PRECONDITION,
                "preflight failed; submission aborted",
                details=blockers,
            )
        # The manifest and package must agree on the new version before upload.
        config.setdefault("metadata", {})["version"] = new_version
        artifacts.manifest.setdefault("project", {})["version"] = new_version
        artifacts.version = new_version
        artifacts.final_manifest = layout.builds_dir / "manifest.yaml"
        artifacts.final_package = layout.builds_dir / f"{artifacts.slug}-{new_version}.zip"
        artifacts.package_bytes, artifacts.manifest_text = _rebuild_package(
            artifacts, dump_yaml(config)
        )
        client = store or StoreClient()
        remote = client.submit(artifacts.manifest, artifacts.package_bytes, note)
        if not remote.get("accepted"):
            raise CommandError(ErrorCode.REMOTE_ERROR,
                               "store did not accept the submission")
        # Commit Config, manifest, package and the local submission record in a
        # single transaction after remote acceptance.
        record = SubmissionRecord(
            id=remote["id"],
            project=artifacts.project,
            version=new_version,
            note=note,
            status=remote.get("status", "pending_review"),
            package=str(artifacts.final_package),
            review_url=remote.get("review_url", ""),
            created=time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        record_path = layout.submissions_dir / f"{record.id}.json"
        artifacts.final_manifest.parent.mkdir(parents=True, exist_ok=True)
        tx = FileTransaction(layout.root)
        tx.write_bytes(artifacts.final_package, artifacts.package_bytes)
        tx.write_text(layout.config_path, dump_yaml(config))
        tx.write_text(artifacts.final_manifest, artifacts.manifest_text)
        tx.write_text(record_path, json.dumps(record.__dict__, indent=2, ensure_ascii=False))
        try:
            tx.commit()
        except Exception as exc:
            raise CommandError(
                ErrorCode.IO_ERROR,
                "the store accepted the submission but the local commit failed",
                details=[f"submission: {record.id}", f"version: {new_version}", str(exc)],
                remediation=["fix the local filesystem and retry `submit`"],
            )
        if artifacts.staging_dir is not None:
            shutil.rmtree(artifacts.staging_dir, ignore_errors=True)
        return {
            "project": record.project,
            "version": new_version,
            "submission": record.id,
            "status": record.status,
            "manifest": str(artifacts.final_manifest),
            "package": record.package,
            "review_url": record.review_url,
            "note": note,
            "preflight": "successful",
            "prototype": remote.get("prototype", True),
        }
    except BaseException:
        if artifacts.staging_dir is not None:
            shutil.rmtree(artifacts.staging_dir, ignore_errors=True)
        raise


def _rebuild_package(artifacts: BuildArtifacts, config_text: str) -> tuple[bytes, str]:
    """Rewrite the archived Config and manifest so both carry the new version."""
    import hashlib
    import io
    import zipfile

    config_bytes = config_text.encode("utf-8")
    for entry in artifacts.manifest.get("files", []):
        if entry.get("path") == "trismind/config.yaml":
            entry["sha256"] = hashlib.sha256(config_bytes).hexdigest()
            entry["size"] = len(config_bytes)
            break
    manifest_text = dump_yaml(artifacts.manifest)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.yaml", manifest_text)
        with zipfile.ZipFile(io.BytesIO(artifacts.package_bytes)) as original:
            for name in original.namelist():
                if name == "manifest.yaml":
                    continue
                if name == "trismind/config.yaml":
                    archive.writestr(name, config_bytes)
                else:
                    archive.writestr(name, original.read(name))
    return buffer.getvalue(), manifest_text
