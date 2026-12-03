#!/usr/bin/env python3
"""Compatibility wrapper for the Locus CLI (formerly palace.py)."""
from pathlib import Path
import sys

ROOT = str(Path(__file__).resolve().parent)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import locus  # noqa: E402

main = locus.main

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"未完成：{exc}")
