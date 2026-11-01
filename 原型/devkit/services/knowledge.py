"""Knowledge base resource service.

A Knowledge base is a directory under ``knowledge/<name>/`` plus an entry in
``knowledge/retrieval.yaml``.  Files may be Markdown or YAML; adding a
directory source preserves its internal structure.

Mutations are staged and applied through a single
:class:`~devkit.core.txn.FileTransaction`.  Source files are read and checked
(project-relative path, supported suffix, UTF-8) before the transaction is
built, so a rejected add leaves zero changes behind.
"""

from __future__ import annotations

import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..core.layout import ProjectLayout
from ..core.paths import display_path, is_relative_to, require_inside
from ..core.result import CommandError, ErrorCode
from ..core.txn import FileTransaction
from ..core.validation import (
    SUPPORTED_KNOWLEDGE_SUFFIXES,
    ValidationReport,
    validate_knowledge,
)
from ..core.yamlio import dump_yaml, load_yaml
from .base import ProjectService, ensure_absent, require_id

MARKDOWN_SUFFIXES = {".md", ".markdown"}
YAML_SUFFIXES = {".yaml", ".yml"}
_TOKEN_PATTERN = re.compile(r"[a-z0-9_]+|[぀-ヿ㐀-䶿一-鿿]")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_hidden(relative: Path) -> bool:
    return any(part.startswith(".") for part in relative.parts)


def _knowledge_files(directory: Path) -> list[Path]:
    """Return sorted, non-hidden regular files below a Knowledge directory."""
    if not directory.is_dir():
        return []
    return sorted(
        path for path in directory.rglob("*")
        if path.is_file() and not path.is_symlink()
        and not _is_hidden(path.relative_to(directory))
    )


def _format_name(files: list[Path]) -> str:
    suffixes = {path.suffix.lower() for path in files}
    markdown = bool(suffixes & MARKDOWN_SUFFIXES)
    structured = bool(suffixes & YAML_SUFFIXES)
    if markdown and structured:
        return "mixed"
    if markdown:
        return "markdown"
    if structured:
        return "yaml"
    return "mixed"


def _formats(files: list[Path]) -> list[str]:
    suffixes = {path.suffix.lower() for path in files}
    formats: list[str] = []
    if suffixes & MARKDOWN_SUFFIXES:
        formats.append("markdown")
    if suffixes & YAML_SUFFIXES:
        formats.append("yaml")
    return formats


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise CommandError(ErrorCode.INVALID_VALUE,
                           f"knowledge file must be UTF-8: {path}")
    except OSError as exc:
        raise CommandError(ErrorCode.IO_ERROR, f"cannot read {path}: {exc}")


def _try_read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _item_ref(item: Any) -> str | None:
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        value = item.get("ref") or item.get("id") or item.get("name")
        return str(value) if value else None
    return None


def _remove_refs(tx: FileTransaction, layout: ProjectLayout, name: str) -> list[str]:
    """Queue removal of ``knowledge: [name]`` from every Node."""
    touched: list[str] = []
    for ability in layout.abilities():
        for node in layout.nodes(ability.id):
            raw = node.data.get("knowledge") or []
            if not isinstance(raw, list):
                continue
            filtered = [item for item in raw if _item_ref(item) != name]
            if len(filtered) == len(raw):
                continue
            node.data["knowledge"] = filtered
            tx.write_text(node.path, dump_yaml(node.data))
            touched.append(display_path(node.path, layout.root))
    return sorted(touched)


def _resolve_source(layout: ProjectLayout, source_path: str) -> tuple[Path, bool]:
    """Resolve a Knowledge source and report whether it is external.

    Relative paths must stay inside the project and are copied on add.
    Absolute paths are allowed; when they point outside the project they are
    registered in place and never copied (the source may be a large shared
    directory).
    """
    candidate = Path(source_path).expanduser()
    if candidate.is_absolute():
        resolved = candidate.resolve()
        external = not is_relative_to(resolved, layout.root.resolve())
        return resolved, external
    if ".." in candidate.parts:
        raise CommandError(ErrorCode.INVALID_PATH,
                           f"Knowledge source must not contain '..': {source_path}",
                           remediation=["use an absolute path for sources outside the project"])
    return require_inside(layout.root / candidate, layout.root,
                          label="Knowledge source"), False


def _files_for_source(source: Path) -> list[Path]:
    if source.is_file():
        if source.suffix.lower() in SUPPORTED_KNOWLEDGE_SUFFIXES:
            return [source]
        return []
    if source.is_dir():
        root = source.resolve()
        return [
            path for path in sorted(source.rglob("*"))
            if path.is_file() and not path.is_symlink()
            and is_relative_to(path.resolve(), root)
            and path.suffix.lower() in SUPPORTED_KNOWLEDGE_SUFFIXES
            and not _is_hidden(path.relative_to(source))
        ]
    return []


def _retrieval_entry(layout: ProjectLayout, name: str) -> dict[str, Any]:
    data = _load_retrieval(layout.retrieval_path)
    entry = data.get(name)
    return entry if isinstance(entry, dict) else {}


def _source_for_entry(layout: ProjectLayout, name: str) -> Path | None:
    entry = _retrieval_entry(layout, name)
    raw = entry.get("path")
    if not raw:
        return None
    path = Path(str(raw)).expanduser()
    if not path.is_absolute():
        path = layout.root / path
    return path.resolve()


def _load_retrieval(path: Path) -> dict[str, Any]:
    data = load_yaml(path, default={})
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise CommandError(ErrorCode.PARSE_ERROR,
                           f"retrieval config must be a mapping: {path}")
    return data


def _dir_payload(source: Path) -> dict[str, str]:
    """Read supported, non-hidden files while preserving relative structure."""
    payload: dict[str, str] = {}
    source_root = source.resolve()
    for path in sorted(source.rglob("*")):
        # Never follow a symlink out of the source tree; build/submit apply the
        # same rule to packaged files.
        if path.is_symlink() or not path.is_file():
            continue
        if not is_relative_to(path.resolve(), source_root):
            continue
        relative = path.relative_to(source)
        if _is_hidden(relative):
            continue
        if path.suffix.lower() not in SUPPORTED_KNOWLEDGE_SUFFIXES:
            continue
        payload[relative.as_posix()] = _read_text(path)
    return payload


def _stage_payload(root: Path, payload: dict[str, str], *,
                   prefix: str) -> Path:
    staging = Path(tempfile.mkdtemp(prefix=prefix, dir=str(root)))
    try:
        for relative, content in payload.items():
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return staging


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def list_knowledge(layout: ProjectLayout) -> list[dict[str, Any]]:
    """List Knowledge bases sorted by name (read-only)."""
    service = ProjectService(layout.root)
    records: list[dict[str, Any]] = []
    for name in layout.knowledge_names():
        entry = _retrieval_entry(layout, name)
        external = bool(entry.get("external"))
        directory = layout.knowledge_base_dir(name)
        source = _source_for_entry(layout, name) if external else directory
        files = _knowledge_files(source) if source is not None else []
        modified = ""
        if files:
            try:
                stamp = max(path.stat().st_mtime for path in files)
                modified = datetime.fromtimestamp(
                    stamp, tz=timezone.utc
                ).isoformat(timespec="seconds")
            except OSError:
                modified = ""
        records.append({
            "name": name,
            "path": str(source) if external and source is not None else display_path(directory, layout.root),
            "external": external,
            "file_count": len(files),
            "format": _format_name(files),
            "modified": modified,
            "used_by": service.refs_to("knowledge", name),
        })
    return records


def add_knowledge(layout: ProjectLayout, name: str,
                  source_path: str) -> dict[str, Any]:
    """Add a Knowledge base from a project-relative or absolute source.

    * Relative sources must stay inside the project and are copied into
      ``knowledge/<name>/`` (directory sources keep their internal structure).
    * Absolute sources outside the project are registered in place; their files
      are not copied, so large shared directories are not duplicated.
    """
    require_id(name, kind="Knowledge")
    source, external = _resolve_source(layout, source_path)
    destination = layout.knowledge_base_dir(name)
    ensure_absent(destination, message=f"Knowledge base already exists: {name}")

    if not source.exists():
        raise CommandError(ErrorCode.NOT_FOUND,
                           f"Knowledge source not found: {source_path}")
    if not (source.is_file() or source.is_dir()):
        raise CommandError(ErrorCode.INVALID_INPUT,
                           f"knowledge source must be a file or directory: {source_path}")

    files = _files_for_source(source)
    if not files:
        if source.is_file():
            raise CommandError(
                ErrorCode.UNSUPPORTED,
                f"unsupported knowledge format: {source.suffix or source.name}",
                remediation=["use Markdown (.md, .markdown) or YAML (.yaml, .yml)"],
            )
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"no supported knowledge files found in: {source_path}",
            remediation=["add at least one .md, .markdown, .yaml or .yml file"],
        )
    relative_files = [path.relative_to(source) if source.is_dir() else Path(path.name)
                      for path in files]
    formats = _formats(relative_files)
    retrieval_path = layout.retrieval_path
    retrieval = _load_retrieval(retrieval_path)

    if external:
        retrieval[name] = {
            "path": str(source),
            "external": True,
            "formats": formats,
        }
        pointer = (
            "# External knowledge source\n\n"
            f"- path: `{source}`\n"
            f"- files: {len(files)}\n"
            "- mode: referenced in place (not copied)\n"
        )
        tx = FileTransaction(layout.root)
        tx.write_text(destination / "SOURCE.md", pointer)
        tx.write_text(retrieval_path, dump_yaml(retrieval))
        tx.commit()
        return {
            "name": name,
            "copied": 0,
            "external": True,
            "files": len(files),
            "destination": str(source),
            "retrieval": display_path(retrieval_path, layout.root),
        }

    payload: dict[str, str] = {}
    if source.is_file():
        payload[source.name] = _read_text(source)
    else:
        payload = _dir_payload(source)
    retrieval[name] = {
        "path": f"knowledge/{name}",
        "external": False,
        "formats": formats,
    }
    staging = _stage_payload(layout.root, payload,
                             prefix=".devkit-knowledge-stage-")
    try:
        tx = FileTransaction(layout.root)
        tx.copy_tree(staging, destination)
        tx.write_text(retrieval_path, dump_yaml(retrieval))
        tx.commit()
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    return {
        "name": name,
        "copied": len(payload),
        "external": False,
        "files": len(payload),
        "destination": display_path(destination, layout.root),
        "retrieval": display_path(retrieval_path, layout.root),
    }


def validate_knowledge_bases(layout: ProjectLayout,
                             name: str = "") -> ValidationReport:
    """Validate one Knowledge base by name, or all of them."""
    if name:
        report = ValidationReport(f"knowledge.{name}")
        if name not in layout.knowledge_names():
            report.add("unresolved_reference", layout.knowledge_dir / name,
                       f"knowledge base does not exist: {name}", resource=name)
            return report
        return validate_knowledge(layout, name)
    report = ValidationReport("knowledge")
    for knowledge_name in layout.knowledge_names():
        report.extend(validate_knowledge(layout, knowledge_name))
    return report


def _query_tokens(query: str) -> list[str]:
    """Split a query into deterministic Latin/CJK keyword tokens."""
    tokens: list[str] = []
    seen: set[str] = set()
    for token in _TOKEN_PATTERN.findall(query.lower()):
        if token and token not in seen:
            seen.add(token)
            tokens.append(token)
    return tokens


def _paragraph_chunks(text: str) -> list[tuple[int, int, str]]:
    """Split text into ``(start_line, end_line, chunk)`` paragraphs."""
    lines = text.splitlines()
    paragraphs: list[tuple[int, int, list[str]]] = []
    start: int | None = None
    buffer: list[str] = []
    for number, line in enumerate(lines, start=1):
        if line.strip():
            if start is None:
                start = number
            buffer.append(line)
        elif start is not None:
            paragraphs.append((start, number - 1, buffer))
            start = None
            buffer = []
    if start is not None:
        paragraphs.append((start, len(lines), buffer))

    chunks: list[tuple[int, int, str]] = []
    for start, end, block in paragraphs:
        if end - start + 1 <= 20:
            chunks.append((start, end, "\n".join(block)))
            continue
        # Bound very long paragraphs so line ranges stay useful.
        offset = 0
        while offset < len(block):
            window = block[offset:offset + 12]
            chunks.append((start + offset, start + offset + len(window) - 1,
                           "\n".join(window)))
            if offset + 12 >= len(block):
                break
            offset += 10
    return chunks


def _score(chunk: str, tokens: list[str]) -> float:
    lowered = chunk.lower()
    matched = 0
    occurrences = 0
    for token in tokens:
        count = lowered.count(token)
        if count:
            matched += 1
            occurrences += count
    if not matched:
        return 0.0
    coverage = matched / len(tokens)
    density = min(occurrences, 5) / 5
    return round(0.7 * coverage + 0.3 * density, 4)


def _excerpt(text: str, width: int = 240) -> str:
    flattened = " ".join(text.split())
    if len(flattened) <= width:
        return flattened
    return flattened[: width - 1].rstrip() + "…"


def _first_block(text: str) -> tuple[int, int, str]:
    """Return the first contiguous block of up to three non-empty lines."""
    lines = text.splitlines()
    start: int | None = None
    collected: list[str] = []
    for number, line in enumerate(lines, start=1):
        if line.strip():
            if start is None:
                start = number
            collected.append(line.strip())
            if len(collected) >= 3:
                return start, number, _excerpt("\n".join(collected))
        elif start is not None:
            return start, number - 1, _excerpt("\n".join(collected))
    if start is not None:
        return start, len(lines), _excerpt("\n".join(collected))
    return 0, 0, ""


def preview_knowledge(layout: ProjectLayout, name: str, query: str = "",
                      limit: int = 5) -> list[dict[str, Any]]:
    """Preview deterministic keyword matches inside a Knowledge base.

    Results contain ``file`` (project-relative), 1-based ``start_line`` and
    ``end_line``, a relevance ``score`` and an ``excerpt``.  Without a query,
    the first representative block of up to ``limit`` files is returned.
    Files are never modified.
    """
    if name not in layout.knowledge_names():
        raise CommandError(ErrorCode.NOT_FOUND,
                           f"Knowledge base not found: {name}")
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        raise CommandError(ErrorCode.INVALID_VALUE, "limit must be an integer")
    if limit <= 0:
        return []

    entry = _retrieval_entry(layout, name)
    external = bool(entry.get("external"))
    directory = layout.knowledge_base_dir(name)
    source = _source_for_entry(layout, name) if external else directory
    texts: list[tuple[Path, str]] = []
    for path in _knowledge_files(source) if source is not None else []:
        if path.suffix.lower() not in SUPPORTED_KNOWLEDGE_SUFFIXES:
            continue
        text = _try_read_text(path)
        if text:
            texts.append((path, text))

    if not query.strip():
        results: list[dict[str, Any]] = []
        for path, text in texts:
            start, end, excerpt = _first_block(text)
            if not excerpt:
                continue
            results.append({
                "file": str(path) if external else display_path(path, layout.root),
                "start_line": start,
                "end_line": end,
                "score": 0.0,
                "excerpt": excerpt,
            })
            if len(results) >= limit:
                break
        return results

    tokens = _query_tokens(query)
    if not tokens:
        return preview_knowledge(layout, name, "", limit)

    results = []
    for path, text in texts:
        relative = str(path) if external else display_path(path, layout.root)
        for start, end, chunk in _paragraph_chunks(text):
            score = _score(chunk, tokens)
            if score <= 0:
                continue
            results.append({
                "file": relative,
                "start_line": start,
                "end_line": end,
                "score": score,
                "excerpt": _excerpt(chunk),
            })
    results.sort(key=lambda item: (-item["score"], item["file"],
                                   item["start_line"]))
    return results[:limit]


def delete_knowledge(layout: ProjectLayout, name: str) -> dict[str, Any]:
    """Delete a Knowledge base, its retrieval entry and every Node reference.

    Returns ``{"name", "owners", "touched_files", "retrieval"}``.  All writes
    happen in one transaction; any failure restores the previous tree.
    """
    if name not in layout.knowledge_names():
        raise CommandError(ErrorCode.NOT_FOUND,
                           f"Knowledge base not found: {name}")

    owners = ProjectService(layout.root).refs_to("knowledge", name)
    retrieval_path = layout.retrieval_path
    retrieval = _load_retrieval(retrieval_path)
    has_entry = name in retrieval
    if has_entry:
        retrieval.pop(name)

    tx = FileTransaction(layout.root)
    touched = _remove_refs(tx, layout, name)
    if has_entry:
        tx.write_text(retrieval_path, dump_yaml(retrieval))
    tx.delete(layout.knowledge_base_dir(name), tree=True)
    tx.commit()
    return {
        "name": name,
        "owners": owners,
        "touched_files": touched,
        "retrieval": display_path(retrieval_path, layout.root),
    }
