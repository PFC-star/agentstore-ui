"""Runtime hardening for the public DevKit demo.

This file is loaded automatically because ``PYTHONPATH`` points at this
directory. It runs before ``devkit.app`` imports the prefix handlers, so the
``!bash`` escape cannot reach the host shell. Editors are also pointed at
``/usr/bin/true`` so the ``ide`` command cannot launch a terminal editor.
"""

import os

demo_home = os.environ.get("DEVKIT_DEMO_HOME")
if demo_home:
    os.environ["HOME"] = demo_home

os.environ["EDITOR"] = "/usr/bin/true"
os.environ["VISUAL"] = "/usr/bin/true"

try:
    import devkit.input.prefixes as px
except Exception:
    px = None

if px is not None:
    def _disabled_bash(*args, **kwargs):
        return 1, "", "bash 前缀在公网演示中已禁用。"

    px.run_bash = _disabled_bash
