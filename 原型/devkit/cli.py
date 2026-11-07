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


def _version_status(current: str, latest: str | None) -> str:
    """Right-hand column for ``--version``: newest release, or a reason it is unknown."""
    if latest is None:
        return "not checked"
    if not latest or latest == current:
        return "up to date"
    return f"{latest} available"


def _print_version() -> int:
    current = VERSION
    latest = _latest_version()
    devkit = f"{current:<8}{_version_status(current, latest)}"
    print(f"TrisMind DevKit   {devkit}")
    print(f"Agent Core        {AGENT_CORE_VERSION}")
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
            print("  run without --no-init to create a project here.", file=sys.stderr)
            return 2
        template = _choose_template()
        if template is None:
            return 0
        try:
            if template == "travel":
                create_demo_project(cwd)
            else:
                create_minimal_project(cwd)
        except Exception as exc:
            print(f"trismind: cannot create the project: {exc}", file=sys.stderr)
            return 1
        label = "Travel agent" if template == "travel" else "Empty project"
        print(f"successfully created {label}")
        print(f"path  {cwd}")
        return _launch()
    if detection.kind == "missing":
        print(f"trismind: directory does not exist: {cwd}", file=sys.stderr)
        return 2
    if detection.kind == "project_like":
        print(
            f"{cwd} 不是 TrisMind 项目：缺少 trismind/config.yaml。", file=sys.stderr)
        print("未创建或修改任何文件。", file=sys.stderr)
        print("请恢复 trismind/config.yaml，或进入正确的项目目录后重试。", file=sys.stderr)
        return 2
    print(f"{cwd} 不是空目录，也不是 TrisMind 项目。", file=sys.stderr)
    print("未创建或修改任何文件。", file=sys.stderr)
    print("请换到空目录创建项目，或进入包含 trismind/config.yaml 的已有项目。",
          file=sys.stderr)
    return 2


TEMPLATES = [
    ("empty", "Empty project", "最简、可运行的项目"),
    ("travel", "Travel agent", "包含完整资源的旅游攻略示例"),
]


def _box_row(text: str, inner: int) -> str:
    """Pad by *display* width so CJK descriptions keep the border straight."""
    from .style import visible_width

    return "│" + text + " " * max(0, inner - visible_width(text)) + "│"


def _template_lines(index: int, width: int = 57) -> list[str]:
    inner = width - 2
    rows = [
        "┌ Create TrisMind project " + "─" * max(0, inner - 25) + "┐",
        _box_row("", inner),
    ]
    for position, (_, label, description) in enumerate(TEMPLATES):
        marker = "●" if position == index else "○"
        rows.append(_box_row(f"  {marker} {label}", inner))
        rows.append(_box_row(f"    {description}", inner))
        rows.append(_box_row("", inner))
    rows.append(_box_row("  Enter create · Esc cancel", inner))
    rows.append("└" + "─" * inner + "┘")
    return rows


def _choose_template() -> str | None:
    """Ask which template to create in an empty directory.

    Returns ``"empty"``, ``"travel"``, or ``None`` when the user cancels.  On a
    non-interactive stdin the default (Empty project) is used without asking.
    """
    try:
        interactive = sys.stdin.isatty() and sys.stdout.isatty()
    except Exception:
        interactive = False
    if not interactive:
        return "empty"

    import termios
    import tty

    index = 0
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        while True:
            rows = _template_lines(index)
            sys.stdout.write("\n".join(rows) + "\n")
            sys.stdout.flush()
            key = sys.stdin.read(1)
            if key == "\x1b":
                # Escape alone cancels; an escape sequence is an arrow key.
                import select

                if select.select([sys.stdin], [], [], 0.02)[0]:
                    rest = sys.stdin.read(2)
                    if rest == "[A":
                        index = (index - 1) % len(TEMPLATES)
                    elif rest == "[B":
                        index = (index + 1) % len(TEMPLATES)
                else:
                    return None
            elif key in ("\n", "\r"):
                return TEMPLATES[index][0]
            elif key in ("k", "K"):
                index = (index - 1) % len(TEMPLATES)
            elif key in ("j", "J"):
                index = (index + 1) % len(TEMPLATES)
            # Clear the previous box before drawing the next frame.
            sys.stdout.write(f"\033[{len(rows)}A\033[J")
            sys.stdout.flush()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)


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


def _versions(devkit: str, core: str) -> str:
    return f"TrisMind DevKit {devkit} · Agent Core {core}"


def _upgrade() -> int:
    current = VERSION
    core = AGENT_CORE_VERSION
    print(f"current  {_versions(current, core)}")
    if os.environ.get("TRISMIND_UPGRADE_SIMULATE") == "latest":
        print(f"latest   {_versions(current, core)}")
        print("already up to date")
        return 0
    if os.environ.get("TRISMIND_UPGRADE_SIMULATE") == "fail":
        print(f"latest   {_versions(current, core)}")
        print("upgrading...")
        print("error    download failed (simulated)", file=sys.stderr)
        print("the current installation is unchanged", file=sys.stderr)
        return 1
    latest = _latest_version()
    if latest is None:
        print("latest   checking failed")
        print("error    cannot reach update server")
        return 1
    print(f"latest   {_versions(latest, core)}")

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
        print(f"error    {exc}", file=sys.stderr)
        print("the current installation is unchanged", file=sys.stderr)
        return 1
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip().splitlines()[-1:]
        print("error    " + (" ".join(detail) or f"exit {completed.returncode}"),
              file=sys.stderr)
        print("the current installation is unchanged", file=sys.stderr)
        return 1
    print(f"done     TrisMind DevKit {current} → {latest}")
    print(f"         Agent Core      {core} → {core}")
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
