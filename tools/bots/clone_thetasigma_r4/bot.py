#!/usr/bin/env python3
"""Clone of Round 4 opponent 'thetasigma_r4' (see ../clones/clone.py)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "clones"))
from clone import run  # noqa: E402

if __name__ == "__main__":
    run("thetasigma_r4")
