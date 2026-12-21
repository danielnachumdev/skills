#!/usr/bin/env python3
"""Run the pr-screenshots CLI from a capa-installed skill directory."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pr_screenshots.cli import main

if __name__ == "__main__":
    main()
