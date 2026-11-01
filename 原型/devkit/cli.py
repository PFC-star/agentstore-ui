"""Console entry point for the installed ``trismind`` command.

Startup follows docs/cli/4-2-shell-commands.md:

* ``trismind/config.yaml`` exists -> open the project;
* the current directory is completely empty -> atomically generate the minimal
  runnable project, then open it;
* anything else -> explain the problem, write nothing, exit non-zero.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from . import VERSION
from .core.project import (
    MARKER_REL, create_demo_project, create_minimal_project, detect_project,
)

DEMO_NAME = "travel-guide-agent"
AGENT_CORE_VERSION = VERSION
PYPI_JSON = "https://pypi.org/pypi/trismind-devkit/json"


def bundled_demo() -> Path | None:
    here = Path(__file__).resolve()
    candidates = [
        here.parent / "demo_projects" / DEMO_NAME,
        here.parents[1] / "demo_projects" / DEMO_NAME,
    ]
    for candidate in candidates:
        if (candidate / MARKER_REL).is_file():
            return candidate
    return None


def prepare_demo(target: str | Path | None = None) -> Path:
    """Create the canonical demo in ``target`` (current directory by default).

    Kept as a public helper for tests and packaging scripts.
    """
    target_path = Path(target).expanduser().resolve() if target else Path.cwd().resolve()
    create_demo_project(target_path)
    return target_path


def _print_version() -> int:
    print(f"TrisMind DevKit {VERSION}")
    print(f"Agent Core {AGENT_CORE_VERSION}")
    return 0


def _launch() -> int:
    from .app import main as run_app

    run_app()
    return 0


def _resolve_startup(*, allow_init: bool = True) -> int:
    cwd = Path.cwd().resolve()
    detection = detect_project(cwd)
    if detection.kind == "existing":
        return _launch()
    if detection.kind == "empty":
        if not allow_init:
            print(f"trismind: no project in {cwd} (--no-init)", file=sys.stderr)
            print("  run without --no-init to create a minimal project here.", file=sys.stderr)
            return 2
        try:
            create_minimal_project(cwd)
        except Exception as exc:
            print(f"trismind: cannot create the minimal project: {exc}", file=sys.stderr)
            return 1
        print(f"Created a minimal TrisMind project in {cwd}")
        print(f"  marker: {cwd / MARKER_REL}")
        return _launch()
    if detection.kind == "missing":
        print(f"trismind: directory does not exist: {cwd}", file=sys.stderr)
        return 2
    if detection.kind == "project_like":
        print(
            f"trismind: {cwd} looks like a TrisMind project, but trismind/config.yaml is missing.",
            file=sys.stderr,
        )
        print("  Nothing was created or modified.", file=sys.stderr)
        print("  restore trismind/config.yaml, or cd into the correct project directory.",
              file=sys.stderr)
        return 2
    print(
        f"trismind: {cwd} is not empty and has no trismind/config.yaml.",
        file=sys.stderr,
    )
    print("  Nothing was created or modified.", file=sys.stderr)
    print("  use an empty directory, or cd into an existing TrisMind project.", file=sys.stderr)
    return 2


def _latest_version(timeout: float = 5.0) -> str | None:
    try:
        with urllib.request.urlopen(PYPI_JSON, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return str(payload.get("info", {}).get("version") or "")
    except Exception:
        return None


def _installer_command() -> list[str]:
    explicit = os.environ.get("TRISMIND_INSTALLER", "").strip().lower()
    if explicit == "uv" and shutil.which("uv"):
        return ["uv", "tool", "upgrade", "trismind-devkit"]
    if explicit == "pipx" and shutil.which("pipx"):
        return ["pipx", "upgrade", "trismind-devkit"]
    if explicit in ("pip", "venv"):
        return [sys.executable, "-m", "pip", "install", "--upgrade", "trismind-devkit"]

    def installed_by(command: list[str]) -> bool:
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=15)
            return "trismind-devkit" in (result.stdout + result.stderr).lower()
        except Exception:
            return False

    if shutil.which("pipx") and installed_by(["pipx", "list", "--short"]):
        return ["pipx", "upgrade", "trismind-devkit"]
    if shutil.which("uv") and installed_by(["uv", "tool", "list"]):
        return ["uv", "tool", "upgrade", "trismind-devkit"]
    # install.sh installs into its own venv; sys.executable is that venv.
    return [sys.executable, "-m", "pip", "install", "--upgrade", "trismind-devkit"]


def _upgrade() -> int:
    current = VERSION
    print(f"current  {current}")
    if os.environ.get("TRISMIND_UPGRADE_SIMULATE") == "latest":
        print("latest   " + current)
        print("already up to date")
        return 0
    if os.environ.get("TRISMIND_UPGRADE_SIMULATE") == "fail":
        print(f"latest   {current}")
        print("upgrading...")
        print("upgrade failed: download failed (simulated)", file=sys.stderr)
        print("the current installation is unchanged", file=sys.stderr)
        return 1
    latest = _latest_version()
    if latest is None:
        print("check failed: cannot read the package index", file=sys.stderr)
        print("the current installation is unchanged", file=sys.stderr)
        return 1
    print(f"latest   {latest}")

    def version_tuple(value: str) -> tuple[int, ...]:
        try:
            return tuple(int(part) for part in value.split("."))
        except ValueError:
            return ()

    if not latest or version_tuple(latest) <= version_tuple(current):
        print("already up to date")
        return 0
    print("upgrading...")
    if os.environ.get("TRISMIND_UPGRADE_SIMULATE") == "fail":
        print("upgrade failed: download failed (simulated)", file=sys.stderr)
        print("the current installation is unchanged", file=sys.stderr)
        return 1
    command = _installer_command()
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=600)
    except Exception as exc:
        print(f"upgrade failed: {exc}", file=sys.stderr)
        print("the current installation is unchanged", file=sys.stderr)
        return 1
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip().splitlines()[-1:]
        print("upgrade failed: " + (" ".join(detail) or f"exit {completed.returncode}"),
              file=sys.stderr)
        print("the current installation is unchanged", file=sys.stderr)
        return 1
    print(f"done {current} → {latest}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv in (["--version"], ["-V"]):
        return _print_version()

    parser = argparse.ArgumentParser(
        prog="trismind",
        description=(
            "TrisMind DevKit terminal app. The project directory may be passed "
            "explicitly (for example `trismind .`); it defaults to the current directory."
        ),
        add_help=True,
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=None,
        help="project directory, `demo`, or `upgrade` (default: current directory)",
    )
    parser.add_argument(
        "extra",
        nargs="?",
        default=None,
        help=argparse.SUPPRESS,
    )
    parser.add_argument("--no-init", action="store_true",
                        help="do not create a minimal project; fail if the target is not a project")
    parser.add_argument("--setup-only", action="store_true",
                        help="with `demo`: create the demo but do not launch the TUI")
    parser.add_argument("--version", action="store_true", help="print versions and exit")

    args = parser.parse_args(argv)
    if args.version:
        return _print_version()

    if args.target == "upgrade":
        return _upgrade()

    if args.target == "demo":
        try:
            demo_target = args.extra if args.extra else None
            target = prepare_demo(demo_target)
        except Exception as exc:
            print(f"trismind demo: {exc}", file=sys.stderr)
            return 1
        if args.setup_only:
            print(target)
            return 0
        print(f"Opening {target}")
        return _launch()

    if args.setup_only:
        print("trismind: --setup-only is only valid with `trismind demo`", file=sys.stderr)
        return 2

    project = Path(args.target or ".").expanduser()
    try:
        project = project.resolve()
    except OSError as exc:
        print(f"trismind: cannot resolve project directory: {exc}", file=sys.stderr)
        return 2
    if not project.exists():
        print(f"trismind: directory does not exist: {project}", file=sys.stderr)
        return 2
    if not project.is_dir():
        print(f"trismind: not a directory: {project}", file=sys.stderr)
        return 2
    try:
        os.chdir(project)
    except OSError as exc:
        print(f"trismind: cannot enter {project}: {exc}", file=sys.stderr)
        return 2
    return _resolve_startup(allow_init=not args.no_init)


if __name__ == "__main__":
    raise SystemExit(main())
