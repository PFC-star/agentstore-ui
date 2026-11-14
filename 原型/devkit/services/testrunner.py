"""Deterministic prototype test runner.

The documentation defines test cases as YAML and says a run reports the case
id, status and duration, with expected-vs-actual differences on failure.  The
prototype has no model runtime, so it uses a deterministic adapter that is
explicitly labelled; the runner contract is nevertheless real and pluggable.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from ..core.layout import ProjectLayout
from ..core.result import CommandError, ErrorCode
from ..core.text import slugify
from ..core.txn import FileTransaction
from ..core.validation import validate_test
from ..core.yamlio import dump_yaml, load_yaml


class PrototypeRuntime:
    """Deterministic stand-in for the Agent runtime."""

    name = "prototype"

    def respond(self, layout: ProjectLayout, case: dict[str, Any]) -> str:
        prompt = case.get("input", "")
        abilities = [a.id for a in layout.abilities()]
        snippets: list[str] = []
        for name in layout.knowledge_names():
            directory = layout.knowledge_base_dir(name)
            for file_path in sorted(directory.rglob("*.md"))[:2]:
                try:
                    first = file_path.read_text(encoding="utf-8").splitlines()[:2]
                except OSError:
                    continue
                snippets.extend(line for line in first if line.strip() and not line.startswith("#"))
        lines = [
            f"Prototype response for: {prompt}",
            f"Ability: {abilities[0] if abilities else '(none)'}",
            "Day 1",
        ]
        if snippets:
            lines.append("Knowledge: " + " / ".join(snippets[:2]))
        return "\n".join(lines)


@dataclass
class CaseResult:
    id: str
    name: str
    status: str            # successful | error
    duration_ms: int
    expected: list[str]
    actual: str
    diff: list[str]


def list_cases(layout: ProjectLayout) -> list[dict[str, Any]]:
    rows = []
    for case_id in layout.test_case_ids():
        data, error = layout.load_test_case(case_id)
        result = _latest_result(layout, case_id)
        rows.append({
            "id": case_id,
            "name": data.get("name") or case_id,
            "path": str(layout.test_case_path(case_id).relative_to(layout.root)),
            "last_result": result.get("status", "(none)") if result else "(none)",
            "error": error,
        })
    return rows


CASE_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def create_case(layout: ProjectLayout, name: str) -> dict[str, Any]:
    case_id = name.strip()
    if not case_id:
        raise CommandError(ErrorCode.INVALID_VALUE, "test case name must not be empty")
    if not CASE_NAME_RE.match(case_id):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"invalid test case name: {case_id}",
            remediation=["use lowercase letters, digits and underscores, starting with a letter"],
        )
    path = layout.test_case_path(case_id)
    if path.exists():
        raise CommandError(ErrorCode.ALREADY_EXISTS, f"test case already exists: {case_id}")
    data = {
        "id": case_id,
        "name": name,
        "input": "hello",
        "expect_contains": "hello",
    }
    tx = FileTransaction(layout.root)
    tx.write_text(path, dump_yaml(data))
    tx.commit()
    return {"id": case_id, "name": name, "path": str(path.relative_to(layout.root))}


def delete_case(layout: ProjectLayout, case_id: str) -> dict[str, Any]:
    path = layout.test_case_path(case_id)
    if not path.is_file():
        raise CommandError(ErrorCode.NOT_FOUND, f"test case not found: {case_id}")
    tx = FileTransaction(layout.root)
    tx.delete(path)
    history_path = _history_path(layout, case_id)
    if history_path.is_file():
        tx.delete(history_path)
    tx.commit()
    return {"id": case_id, "path": str(path.relative_to(layout.root))}


def run_cases(layout: ProjectLayout, case_id: str = "",
              runtime: Optional[PrototypeRuntime] = None) -> dict[str, Any]:
    runtime = runtime or PrototypeRuntime()
    ids = layout.test_case_ids()
    if case_id:
        if case_id not in ids:
            raise CommandError(
                ErrorCode.NOT_FOUND,
                f"test case not found: {case_id}",
                remediation=[f"available: {', '.join(ids) if ids else '(none)'}"],
            )
        ids = [case_id]
    if not ids:
        raise CommandError(
            ErrorCode.PRECONDITION,
            "no test cases",
            remediation=["run `new <name>` in Test ▸"],
        )
    results: list[CaseResult] = []
    for cid in ids:
        data, error = layout.load_test_case(cid)
        checks = _checks(data)
        expected = [f"{kind}:{value}" for kind, value in checks]
        started = time.perf_counter()
        if error:
            results.append(CaseResult(cid, cid, "error", 0, expected, "", [error]))
            continue
        if not checks:
            results.append(CaseResult(
                cid, str(data.get("name") or cid), "error", 0, expected, "",
                ["test case declares no supported assertion"],
            ))
            continue
        actual = runtime.respond(layout, data)
        failures = _failures(checks, actual)
        duration = max(1, int((time.perf_counter() - started) * 1000))
        diff: list[str] = []
        for kind, value in failures:
            quoted = f"\"{value}\""
            if kind == "equals":
                diff.append(f"expected  output equals {quoted}")
                diff.append(f"actual    output does not equal {quoted}")
            elif kind == "not_contains":
                diff.append(f"expected  output does not contain {quoted}")
                diff.append(f"actual    output contains {quoted}")
            else:
                diff.append(f"expected  output contains {quoted}")
                diff.append(f"actual    output does not contain {quoted}")
        results.append(CaseResult(
            cid, str(data.get("name") or cid),
            "error" if failures else "successful", duration, expected, actual, diff,
        ))
    ok = all(item.status == "successful" for item in results)
    _save_result(layout, case_id or "", ok, results)
    _append_history(layout, results)
    return {
        "cases": [r.__dict__ for r in results],
        "summary": {
            "cases": len(results),
            "successful": sum(1 for r in results if r.status == "successful"),
            "error": sum(1 for r in results if r.status == "error"),
            "status": "successful" if ok else "error",
        },
        "runtime": runtime.name,
        "prototype": True,
    }


def _checks(data: dict[str, Any]) -> list[tuple[str, str]]:
    """Extract supported assertions from the documented test shapes."""
    checks: list[tuple[str, str]] = []

    def add(kind: str, value: Any) -> None:
        if isinstance(value, str):
            checks.append((kind, value))
        elif isinstance(value, list):
            checks.extend((kind, str(item)) for item in value)
        elif isinstance(value, dict):
            for nested_kind in ("contains", "equals", "not_contains"):
                if nested_kind in value:
                    add({"contains": "contains", "equals": "equals",
                         "not_contains": "not_contains"}[nested_kind], value[nested_kind])

    for key in ("expect_contains", "expect"):
        if key in data:
            add("contains", data[key])
    if "assert" in data:
        add("contains", data["assert"])
    return checks


def _failures(checks: list[tuple[str, str]], actual: str) -> list[tuple[str, str]]:
    failures = []
    for kind, value in checks:
        if kind == "equals":
            if actual.strip() != value.strip():
                failures.append((kind, value))
        elif kind == "not_contains":
            if value in actual:
                failures.append((kind, value))
        elif value not in actual:
            failures.append((kind, value))
    return failures


def _result_path(layout: ProjectLayout, case_id: str) -> Path:
    name = case_id or "all"
    return layout.root / ".trismind" / "test-results" / f"{name}.json"


def _save_result(layout: ProjectLayout, case_id: str, ok: bool, results: list[CaseResult]) -> None:
    import json
    import time as _time

    path = _result_path(layout, case_id)
    payload = {
        "status": "successful" if ok else "error",
        "when": _time.strftime("%Y-%m-%d %H:%M:%S"),
        "cases": [r.__dict__ for r in results],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _history_path(layout: ProjectLayout, case_id: str) -> Path:
    return layout.root / ".trismind" / "test-results" / f"{case_id}.history.jsonl"


def _append_history(layout: ProjectLayout, results: list[CaseResult]) -> None:
    """Append one record per case to its local run history."""
    import json

    stamp = time.strftime("%Y-%m-%d %H:%M")
    for item in results:
        path = _history_path(layout, item.id)
        entry = {
            "time": stamp,
            "result": item.status,
            "duration_ms": item.duration_ms,
            "diff": item.diff,
        }
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError:
            # History is a convenience; losing it must not fail the run.
            pass


def history(layout: ProjectLayout, case_id: str) -> list[dict[str, Any]]:
    """Return run records for one case, newest first."""
    import json

    path = _history_path(layout, case_id)
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if isinstance(entry, dict):
                rows.append(entry)
    except OSError:
        return []
    return list(reversed(rows))


def _latest_result(layout: ProjectLayout, case_id: str) -> dict[str, Any]:
    import json

    path = _result_path(layout, case_id)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    for case in data.get("cases", []):
        if case.get("id") == case_id:
            return case
    return data


def validate_cases(layout: ProjectLayout, case_id: str = ""):
    from ..core.validation import ValidationReport

    report = ValidationReport("test")
    ids = [case_id] if case_id else layout.test_case_ids()
    for cid in ids:
        report.extend(validate_test(layout, cid))
    return report


def rename_case(layout: ProjectLayout, case_id: str, new_id: str) -> dict[str, Any]:
    """Rename a test case file, its id and its local run history."""
    source = layout.test_case_path(case_id)
    if not source.is_file():
        raise CommandError(ErrorCode.NOT_FOUND, f"test case not found: {case_id}")
    if not CASE_NAME_RE.match(new_id or ""):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"invalid test case name: {new_id}",
            remediation=["use lowercase letters, digits and underscores, starting with a letter"],
        )
    target = layout.test_case_path(new_id)
    if target.exists():
        raise CommandError(ErrorCode.ALREADY_EXISTS, f"test case already exists: {new_id}")
    data = load_yaml(source, default={}) or {}
    if isinstance(data, dict):
        data["id"] = new_id
    tx = FileTransaction(layout.root)
    tx.write_text(target, dump_yaml(data if isinstance(data, dict) else {}))
    tx.delete(source)
    old_history = _history_path(layout, case_id)
    if old_history.is_file():
        tx.write_text(_history_path(layout, new_id), old_history.read_text(encoding="utf-8"))
        tx.delete(old_history)
    tx.commit()
    return {"id": new_id, "previous": case_id,
            "path": str(target.relative_to(layout.root))}
