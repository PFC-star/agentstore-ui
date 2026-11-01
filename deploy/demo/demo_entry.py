#!/usr/bin/env python3
"""Public DevKit demo entry.

The public terminal runs the prototype in a disposable workspace. Shell escapes
and external editors are disabled so a demo visitor cannot reach the host shell.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROTOTYPE = ROOT / "原型"

demo_home = Path(os.environ.get("DEVKIT_DEMO_HOME", Path.home() / ".agentstore-demo" / "home"))
demo_workspace = Path(os.environ.get("DEVKIT_DEMO_WORKSPACE", Path.home() / ".agentstore-demo" / "workspace"))

demo_home.mkdir(parents=True, exist_ok=True)
demo_workspace.mkdir(parents=True, exist_ok=True)

# Keep ~/.devkit_v04_state.json and host history out of the public demo.
os.environ["HOME"] = str(demo_home)
os.environ["EDITOR"] = "/usr/bin/true"
os.environ["VISUAL"] = "/usr/bin/true"

os.chdir(demo_workspace)
sys.path.insert(0, str(PROTOTYPE))

import devkit.input.prefixes as px  # noqa: E402


def _disabled_bash(*args, **kwargs):
    return 1, "", "bash 前缀在公网演示中已禁用。"


px.run_bash = _disabled_bash

from devkit.app import main  # noqa: E402

if __name__ == "__main__":
    main()
