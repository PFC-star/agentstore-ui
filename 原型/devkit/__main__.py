"""Allow ``python -m devkit`` to start the TrisMind TUI."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
