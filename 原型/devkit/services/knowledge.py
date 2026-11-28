"""Knowledge base resource service.

A Knowledge base is a directory under ``knowledge/<name>/`` containing its
own ``retrieval.yaml``. Files may be Markdown or YAML, and every configured
source is referenced in place rather than copied into the Knowledge directory.

Mutations are staged and applied through a single
:class:`~devkit.core.txn.FileTransaction`.  Source files are read and checked
(project-relative path, supported suffix, UTF-8) before the transaction is
built, so a rejected add leaves zero changes behind.
"""

from __future__ import annotations

import re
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


def _format_name(source: Path | None) -> str:
    """Knowledge sources are either a single file or a directory."""
    if source is None:
        return "-"
    return "dir" if source.is_dir() else "file"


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


def _resolve_source(layout: ProjectLayout, source_path: str) -> Path:
    """Resolve a Knowledge source path.

    Knowledge is always referenced in place, so both relative paths (inside the
    project) and absolute paths (anywhere on disk) are accepted as-is.
    """
    candidate = Path(source_path).expanduser()
    if candidate.is_absolute():
        return candidate.resolve()
    if ".." in candidate.parts:
        raise CommandError(ErrorCode.INVALID_PATH,
                           f"Knowledge source must not contain '..': {source_path}",
                           remediation=["use an absolute path for sources outside the project"])
    return require_inside(layout.root / candidate, layout.root,
                          label="Knowledge source")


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


DEFAULT_RETRIEVAL = {
    "top_k": 10,
    "score_threshold": 0.75,
    "retrieval_mode": "hybrid",
    "max_chunks": 5,
}


def _retrieval_entry(layout: ProjectLayout, name: str) -> dict[str, Any]:
    return _load_retrieval(layout.knowledge_retrieval(name))


def _source_for_entry(layout: ProjectLayout, name: str) -> Path | None:
    entry = _retrieval_entry(layout, name)
    sources = entry.get("sources")
    first = sources[0] if isinstance(sources, list) and sources else {}
    raw = first.get("path") if isinstance(first, dict) else None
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


def list_knowledge(layout: ProjectLayout) -> list[dict[str, Any]]:
    """List Knowledge bases sorted by name (read-only)."""
    service = ProjectService(layout.root)
    records: list[dict[str, Any]] = []
    for name in layout.knowledge_names():
        config = _retrieval_entry(layout, name)
        source = _source_for_entry(layout, name)
        files = _files_for_config(layout, config)
        modified = ""
        size_bytes = 0
        if files:
            try:
                stamp = max(path.stat().st_mtime for path in files)
                modified = datetime.fromtimestamp(
                    stamp, tz=timezone.utc
                ).strftime("%Y-%m-%d %H:%M")
                size_bytes = sum(path.stat().st_size for path in files)
            except OSError:
                modified = ""
        records.append({
            "name": name,
            "path": display_path(source, layout.root) if source is not None else "-",
            "file_count": len(files),
            "size_bytes": size_bytes,
            "format": ", ".join(_config_formats(config)) or "-",
            "mode": (config.get("retrieval") or {}).get("retrieval_mode", "-"),
            "top_k": (config.get("retrieval") or {}).get("top_k", "-"),
            "config": display_path(layout.knowledge_retrieval(name), layout.root),
            "modified": modified,
            "used_by": service.refs_to("knowledge", name),
        })
    return records


def add_knowledge(layout: ProjectLayout, name: str,
                  source_path: str) -> dict[str, Any]:
    """Register a Knowledge base that points at an existing source.

    The source is never copied: ``retrieval.yaml`` records its path and the
    files are read from there at query time.
    """
    require_id(name, kind="Knowledge")
    if name in layout.knowledge_names():
        raise CommandError(ErrorCode.ALREADY_EXISTS,
                           f"Knowledge base already exists: {name}")
    source = _resolve_source(layout, source_path)

    if not source.exists():
        raise CommandError(ErrorCode.NOT_FOUND,
                           f"Knowledge source not found: {source_path}")
    if not (source.is_file() or source.is_dir()):
        raise CommandError(ErrorCode.INVALID_INPUT,
                           f"knowledge source must be a file or directory: {source_path}")

    files = _files_for_source(source)
    if not files and source.is_file():
        raise CommandError(
            ErrorCode.UNSUPPORTED,
            f"unsupported knowledge format: {source.suffix or source.name}",
            remediation=["use Markdown (.md, .markdown) or YAML (.yaml, .yml)"],
        )
    # Directories are registered even when they contain no recognised file yet:
    # the source is referenced in place and may gain files later.

    detected_formats = _formats(files)
    if source.is_dir() and not detected_formats:
        detected_formats = ["markdown", "yaml"]
    sources = [{
        "path": display_path(source, layout.root),
        "type": "directory" if source.is_dir() else "file",
        "format": format_name,
    } for format_name in detected_formats]
    retrieval_path = layout.knowledge_retrieval(name)
    retrieval = {
        "name": name,
        "sources": sources,
        "retrieval": dict(DEFAULT_RETRIEVAL),
    }
    tx = FileTransaction(layout.root)
    tx.write_text(retrieval_path, dump_yaml(retrieval))
    tx.commit()
    return {
        "name": name,
        "files": len(files),
        "size_bytes": sum(path.stat().st_size for path in files),
        "destination": display_path(source, layout.root),
        "retrieval": display_path(retrieval_path, layout.root),
        "formats": detected_formats,
        "retrieval_config": dict(DEFAULT_RETRIEVAL),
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

    config = _retrieval_entry(layout, name)
    retrieval = config.get("retrieval") if isinstance(config.get("retrieval"), dict) else {}
    configured_limit = int(retrieval.get("max_chunks", DEFAULT_RETRIEVAL["max_chunks"]))
    top_k = int(retrieval.get("top_k", DEFAULT_RETRIEVAL["top_k"]))
    score_threshold = float(retrieval.get(
        "score_threshold", DEFAULT_RETRIEVAL["score_threshold"]))
    limit = min(limit, configured_limit, top_k)
    texts: list[tuple[Path, str]] = []
    for path in _files_for_config(layout, config):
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
                "file": display_path(path, layout.root),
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
        relative = display_path(path, layout.root)
        for start, end, chunk in _paragraph_chunks(text):
            score = _score(chunk, tokens)
            if score < score_threshold:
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
    retrieval_path = layout.knowledge_retrieval(name)

    tx = FileTransaction(layout.root)
    touched = _remove_refs(tx, layout, name)
    tx.delete(layout.knowledge_base_dir(name), tree=True)
    # The source is registered in place: deleting a Knowledge base must never
    # remove files from it.
    tx.commit()
    return {
        "name": name,
        "owners": owners,
        "touched_files": touched,
        "retrieval": display_path(retrieval_path, layout.root),
    }


def rename_knowledge(layout: ProjectLayout, name: str, new_name: str) -> dict[str, Any]:
    """Rename a Knowledge base key and update every Node reference."""
    from .base import require_id

    require_id(new_name, kind="Knowledge")
    if name not in layout.knowledge_names():
        raise CommandError(ErrorCode.NOT_FOUND, f"Knowledge base not found: {name}")
    if new_name in layout.knowledge_names():
        raise CommandError(ErrorCode.ALREADY_EXISTS,
                           f"Knowledge base already exists: {new_name}")
    retrieval_path = layout.knowledge_retrieval(name)
    retrieval = _load_retrieval(retrieval_path)
    retrieval["name"] = new_name
    tx = FileTransaction(layout.root)
    tx.write_text(layout.knowledge_retrieval(new_name), dump_yaml(retrieval))
    tx.delete(layout.knowledge_base_dir(name), tree=True)
    touched: list[str] = []
    for ability in layout.abilities():
        for node in layout.nodes(ability.id):
            raw = node.data.get("knowledge") or []
            if not isinstance(raw, list):
                continue
            changed = False
            values = []
            for item in raw:
                if _item_ref(item) == name:
                    if isinstance(item, str):
                        values.append(new_name)
                    elif isinstance(item, dict):
                        values.append({**item,
                                       ("ref" if item.get("ref") else "name"): new_name})
                    changed = True
                else:
                    values.append(item)
            if changed:
                node.data["knowledge"] = values
                tx.write_text(node.path, dump_yaml(node.data))
                touched.append(display_path(node.path, layout.root))
    tx.commit()
    return {"name": new_name, "previous": name, "details": sorted(touched)}


def _config_formats(config: dict[str, Any]) -> list[str]:
    sources = config.get("sources")
    if not isinstance(sources, list):
        return []
    return sorted({
        str(source.get("format")) for source in sources
        if isinstance(source, dict) and source.get("format")
    })


def _files_for_config(layout: ProjectLayout, config: dict[str, Any]) -> list[Path]:
    suffixes = {
        "markdown": MARKDOWN_SUFFIXES,
        "yaml": YAML_SUFFIXES,
    }
    found: dict[Path, None] = {}
    sources = config.get("sources")
    if not isinstance(sources, list):
        return []
    for item in sources:
        if not isinstance(item, dict) or not item.get("path"):
            continue
        source = Path(str(item["path"])).expanduser()
        if not source.is_absolute():
            source = layout.root / source
        allowed = suffixes.get(str(item.get("format")), set())
        for path in _files_for_source(source.resolve()):
            if path.suffix.lower() in allowed:
                found[path] = None
    return sorted(found)
