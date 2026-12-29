#!/usr/bin/env python3
"""Pre-commit hook: when schemas/planar.yaml (or the renderer) changes,
regenerate docs/planar-design-principles.md and stage it, so the document
never needs editing by hand (Jeff, 2026-12-29).

tests/test_planar_principles.py also fails if the document is out of date,
which catches a commit made on a machine without the hook installed.

Not intended to be run directly; use `python render_planar_principles.py --write`.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> None:
    result = subprocess.run([sys.executable, "render_planar_principles.py", "--write"], cwd=ROOT)
    if result.returncode != 0:
        print("ERROR: could not regenerate docs/planar-design-principles.md; aborting commit.")
        sys.exit(1)
    subprocess.run(["git", "add", "docs/planar-design-principles.md"], cwd=ROOT)


if __name__ == "__main__":
    main()
