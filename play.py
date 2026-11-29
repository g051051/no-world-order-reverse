#!/usr/bin/env python3
"""Start the local No World Order player."""
import sys
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit("No World Order Player requires Python 3.10 or newer.")

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
from browse_samples import main

if __name__ == "__main__":
    main()
