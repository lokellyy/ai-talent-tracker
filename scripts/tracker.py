#!/usr/bin/env python3
"""Thin wrapper so `python scripts/tracker.py` keeps working.

The real code lives in the `tracker/` package. You can also run `python -m tracker`.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tracker.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
